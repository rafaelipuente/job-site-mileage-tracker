"""Embed API routes for SDK integration."""

from datetime import datetime, timezone, date, timedelta
from decimal import Decimal
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, HTTPException, status, Header, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.embed_auth import (
    EmbedContext, EmbedTokenData,
    verify_secret_key, create_embed_token,
)
from app.models import (
    ExternalUser, Workday, Stop, Leg, SavedLocation,
    PositionPoint, PassedAddress, SavedLocationSource, SpeedSource,
)
from app.schemas import (
    EmbedSessionCreate, EmbedSessionResponse,
    StopCreate, StopResponse, WorkdayResponse,
    PositionBatchCreate, PassedAddressResponse,
    MessageResponse,
)
from app.services.geocoder import reverse_geocode
from app.services.routing import get_driving_distance
from app.services.speed import (
    SpeedContext, calculate_speed, speed_mps_to_mph,
    haversine_distance_m, is_within_radius, speed_mph_to_mps,
)
from app.services.dwell import (
    check_existing_location_nearby, get_next_location_seq,
    process_dwell_detection, DEDUPE_RADIUS_M, DEDUPE_WINDOW_MINUTES,
)

router = APIRouter(prefix="/embed", tags=["embed"])


# ============== Session Creation (Server-to-Server) ==============

@router.post("/sessions", response_model=EmbedSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_embed_session(
    session_data: EmbedSessionCreate,
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
    db: Session = Depends(get_db),
):
    """
    Create an embed session token for an external user.
    
    Called from the company's backend with a secret key (sk_*).
    Returns a short-lived embed token for the client SDK.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
        )
    
    secret_key = authorization[7:]
    
    if secret_key.startswith("pk_"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Publishable key cannot be used for session creation. Use a secret key (sk_*).",
        )
    
    result = verify_secret_key(db, secret_key)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked secret key",
        )
    
    api_key, org = result
    
    external_user = (
        db.query(ExternalUser)
        .filter(
            ExternalUser.org_id == org.id,
            ExternalUser.external_user_id == session_data.external_user_id,
        )
        .first()
    )
    
    if external_user:
        external_user.display_name = session_data.display_name
    else:
        external_user = ExternalUser(
            org_id=org.id,
            external_user_id=session_data.external_user_id,
            display_name=session_data.display_name,
        )
        db.add(external_user)
        db.flush()
    
    db.commit()
    db.refresh(external_user)
    
    embed_token, expires_at = create_embed_token(
        org_id=org.id,
        external_user_id=external_user.id,
        external_user_ext_id=session_data.external_user_id,
    )
    
    return EmbedSessionResponse(
        embed_token=embed_token,
        expires_at=expires_at,
        external_user_id=session_data.external_user_id,
    )


# ============== Helper Functions ==============

def get_or_create_workday(db: Session, external_user_id: uuid.UUID, local_date: date) -> Workday:
    """Get existing workday or create a new one for the given date."""
    workday = (
        db.query(Workday)
        .filter(Workday.external_user_id == external_user_id, Workday.date == local_date)
        .first()
    )

    if not workday:
        workday = Workday(
            external_user_id=external_user_id,
            date=local_date,
            started_at=datetime.now(timezone.utc),
        )
        db.add(workday)
        db.flush()

    return workday


def get_active_stop(db: Session, workday_id: uuid.UUID) -> Stop | None:
    """Get the currently active (open) stop for a workday."""
    return (
        db.query(Stop)
        .filter(Stop.workday_id == workday_id, Stop.left_at.is_(None))
        .first()
    )


def get_last_closed_stop(db: Session, workday_id: uuid.UUID) -> Stop | None:
    """Get the most recent closed stop for a workday."""
    return (
        db.query(Stop)
        .filter(Stop.workday_id == workday_id, Stop.left_at.isnot(None))
        .order_by(Stop.seq.desc())
        .first()
    )


def get_next_stop_seq(db: Session, workday_id: uuid.UUID) -> int:
    """Get the next sequence number for a stop."""
    last_stop = (
        db.query(Stop)
        .filter(Stop.workday_id == workday_id)
        .order_by(Stop.seq.desc())
        .first()
    )
    return (last_stop.seq + 1) if last_stop else 1


def get_org_settings(db: Session, org_id: uuid.UUID) -> dict:
    """Get organization settings for dwell and speed."""
    from app.models import Organization
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if org:
        return {
            "dwell_minutes": org.dwell_minutes,
            "max_save_speed_mph": org.max_save_speed_mph,
            "apply_speed_filter_to_drove_via": org.apply_speed_filter_to_drove_via,
        }
    return {
        "dwell_minutes": 10,
        "max_save_speed_mph": 25,
        "apply_speed_filter_to_drove_via": True,
    }


# ============== Stops API ==============

@router.post("/stops/start", response_model=StopResponse, status_code=status.HTTP_201_CREATED)
async def embed_start_stop(
    stop_data: StopCreate,
    embed_ctx: EmbedContext,
    db: Annotated[Session, Depends(get_db)],
):
    """Start a new stop (check-in at a job site)."""
    token_data, external_user = embed_ctx
    
    today = date.today()
    workday = get_or_create_workday(db, external_user.id, today)
    
    active = get_active_stop(db, workday.id)
    if active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A stop is already active. Please end it before starting a new one.",
        )
    
    address = await reverse_geocode(stop_data.lat, stop_data.lng)
    
    seq = get_next_stop_seq(db, workday.id)
    
    saved_location = SavedLocation(
        workday_id=workday.id,
        seq=get_next_location_seq(db, workday.id),
        arrived_at=datetime.now(timezone.utc),
        last_seen_at=datetime.now(timezone.utc),
        lat=stop_data.lat,
        lng=stop_data.lng,
        accuracy_m=stop_data.accuracy_m,
        address=address,
        source=SavedLocationSource.stop_start,
    )
    db.add(saved_location)
    db.flush()
    
    stop = Stop(
        workday_id=workday.id,
        saved_location_id=saved_location.id,
        seq=seq,
        arrived_at=datetime.now(timezone.utc),
        lat=stop_data.lat,
        lng=stop_data.lng,
        accuracy_m=stop_data.accuracy_m,
        address=address,
    )
    db.add(stop)
    db.flush()
    
    previous_stop = get_last_closed_stop(db, workday.id)
    if previous_stop:
        miles, method = await get_driving_distance(
            previous_stop.lat, previous_stop.lng, stop.lat, stop.lng
        )
        leg = Leg(
            workday_id=workday.id,
            from_stop_id=previous_stop.id,
            to_stop_id=stop.id,
            from_location_id=previous_stop.saved_location_id,
            to_location_id=saved_location.id,
            miles=miles,
            method=method,
        )
        db.add(leg)
    
    db.commit()
    db.refresh(stop)
    
    return stop


@router.post("/stops/{stop_id}/stop", response_model=StopResponse)
async def embed_stop_stop(
    stop_id: uuid.UUID,
    embed_ctx: EmbedContext,
    db: Annotated[Session, Depends(get_db)],
):
    """End a stop (check-out from a job site)."""
    token_data, external_user = embed_ctx
    
    stop = (
        db.query(Stop)
        .join(Workday)
        .filter(Stop.id == stop_id, Workday.external_user_id == external_user.id)
        .first()
    )
    
    if not stop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stop not found",
        )
    
    if stop.left_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Stop has already been ended",
        )
    
    now = datetime.now(timezone.utc)
    stop.left_at = now
    
    if stop.saved_location:
        stop.saved_location.left_at = now
        stop.saved_location.last_seen_at = now
    
    db.commit()
    db.refresh(stop)
    
    return stop


# ============== Days API ==============

@router.get("/days/today", response_model=WorkdayResponse | None)
async def embed_get_today(
    embed_ctx: EmbedContext,
    db: Annotated[Session, Depends(get_db)],
):
    """Get today's workday with stops, legs, and totals."""
    token_data, external_user = embed_ctx
    
    today = date.today()
    
    workday = (
        db.query(Workday)
        .filter(Workday.external_user_id == external_user.id, Workday.date == today)
        .first()
    )
    
    if not workday:
        return None
    
    return _build_workday_response(workday)


def _build_workday_response(workday: Workday) -> WorkdayResponse:
    """Build a WorkdayResponse from a Workday model."""
    from app.schemas import StopResponse, LegResponse
    
    total_on_site_minutes = 0
    for stop in workday.stops:
        if stop.left_at:
            duration = (stop.left_at - stop.arrived_at).total_seconds() / 60
            total_on_site_minutes += int(duration)
    
    total_miles = Decimal("0.00")
    for leg in workday.legs:
        total_miles += leg.miles
    
    active_stop = None
    for stop in workday.stops:
        if stop.left_at is None:
            active_stop = StopResponse.model_validate(stop)
            break
    
    return WorkdayResponse(
        id=workday.id,
        date=workday.date,
        started_at=workday.started_at,
        ended_at=workday.ended_at,
        stops=[StopResponse.model_validate(s) for s in workday.stops],
        legs=[
            LegResponse(
                id=l.id,
                from_stop_id=l.from_stop_id,
                to_stop_id=l.to_stop_id,
                miles=l.miles,
                method=l.method.value,
            )
            for l in workday.legs
        ],
        total_on_site_minutes=total_on_site_minutes,
        total_miles=total_miles,
        active_stop=active_stop,
    )


# ============== Locations API ==============

class SaveLocationRequest(StopCreate):
    """Request to manually save a location."""
    device_speed_mps: float | None = None


class SaveLocationResponse(MessageResponse):
    """Response from saving a location."""
    location_id: uuid.UUID | None = None
    address: str | None = None
    already_saved: bool = False


@router.post("/locations/save", response_model=SaveLocationResponse, status_code=status.HTTP_201_CREATED)
async def embed_save_location(
    request: SaveLocationRequest,
    embed_ctx: EmbedContext,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Manually save the current location.
    
    Deduplicates: if a location exists within 100m in the last 10 minutes,
    updates last_seen instead of creating a new one.
    
    Speed filter: rejects if moving >= max_save_speed_mph.
    """
    token_data, external_user = embed_ctx
    
    settings = get_org_settings(db, token_data.org_id)
    max_speed_mps = speed_mph_to_mps(settings["max_save_speed_mph"])
    
    if request.device_speed_mps is not None and request.device_speed_mps >= max_speed_mps:
        current_mph = speed_mps_to_mph(request.device_speed_mps)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "moving_too_fast",
                "message": f"You're moving at ~{current_mph:.0f} mph. Save when you've stopped.",
                "current_mph": round(current_mph, 1),
                "threshold_mph": settings["max_save_speed_mph"],
            },
        )
    
    today = date.today()
    workday = get_or_create_workday(db, external_user.id, today)
    
    now = datetime.now(timezone.utc)
    existing = check_existing_location_nearby(
        db, workday.id, request.lat, request.lng, now
    )
    
    if existing:
        existing.last_seen_at = now
        db.commit()
        return SaveLocationResponse(
            message="Already saved",
            location_id=existing.id,
            address=existing.address,
            already_saved=True,
        )
    
    address = await reverse_geocode(request.lat, request.lng)
    
    location = SavedLocation(
        workday_id=workday.id,
        seq=get_next_location_seq(db, workday.id),
        arrived_at=now,
        last_seen_at=now,
        lat=request.lat,
        lng=request.lng,
        accuracy_m=request.accuracy_m,
        address=address,
        source=SavedLocationSource.manual,
    )
    db.add(location)
    db.commit()
    db.refresh(location)
    
    return SaveLocationResponse(
        message=f"Saved: {address}",
        location_id=location.id,
        address=address,
        already_saved=False,
    )


# ============== Position Points API ==============

class PositionPointInput(StopCreate):
    """A single position point from the client."""
    client_point_id: str
    recorded_at: datetime
    device_speed_mps: float | None = None


class PositionBatchInput(PositionBatchCreate):
    """Batch of position points."""
    points: list[PositionPointInput]


class PositionBatchResponse(MessageResponse):
    """Response from uploading position points."""
    accepted: int
    duplicates: int
    auto_saved_locations: list[dict] = []


@router.post("/positions/batch", response_model=PositionBatchResponse)
async def embed_upload_positions(
    batch: PositionBatchInput,
    embed_ctx: EmbedContext,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Upload a batch of position points for dwell detection and drove-via tracking.
    
    Idempotent by client_point_id - duplicates are ignored.
    Points can arrive late/out-of-order; recorded_at is used for ordering.
    """
    token_data, external_user = embed_ctx
    
    today = date.today()
    workday = get_or_create_workday(db, external_user.id, today)
    
    settings = get_org_settings(db, token_data.org_id)
    max_speed_mps = speed_mph_to_mps(settings["max_save_speed_mph"])
    
    sorted_points = sorted(batch.points, key=lambda p: p.recorded_at)
    
    accepted = 0
    duplicates = 0
    
    prev_point: PositionPoint | None = (
        db.query(PositionPoint)
        .filter(PositionPoint.workday_id == workday.id)
        .order_by(PositionPoint.recorded_at.desc())
        .first()
    )
    
    speed_ctx = SpeedContext(settings["max_save_speed_mph"])
    
    for point_data in sorted_points:
        if point_data.accuracy_m > 50:
            continue
        
        existing = (
            db.query(PositionPoint)
            .filter(
                PositionPoint.workday_id == workday.id,
                PositionPoint.client_point_id == point_data.client_point_id,
            )
            .first()
        )
        
        if existing:
            duplicates += 1
            continue
        
        speed_mps, speed_source = calculate_speed(
            point_data.lat, point_data.lng, point_data.recorded_at, point_data.accuracy_m,
            point_data.device_speed_mps,
            prev_point.lat if prev_point else None,
            prev_point.lng if prev_point else None,
            prev_point.recorded_at if prev_point else None,
            prev_point.accuracy_m if prev_point else None,
        )
        
        is_slow = speed_ctx.add_speed_sample(speed_mps)
        
        position = PositionPoint(
            workday_id=workday.id,
            client_point_id=point_data.client_point_id,
            recorded_at=point_data.recorded_at,
            lat=point_data.lat,
            lng=point_data.lng,
            accuracy_m=point_data.accuracy_m,
            device_speed_mps=point_data.device_speed_mps,
            speed_mps=speed_mps,
            speed_source=speed_source,
            is_slow=is_slow,
            processed=False,
        )
        db.add(position)
        accepted += 1
        
        prev_point = position
    
    db.flush()
    
    new_locations = process_dwell_detection(
        db, workday, settings["dwell_minutes"], max_speed_mps
    )
    
    db.commit()
    
    auto_saved = [
        {
            "id": str(loc.id),
            "address": loc.address,
            "arrived_at": loc.arrived_at.isoformat(),
        }
        for loc in new_locations
    ]
    
    return PositionBatchResponse(
        message=f"Processed {accepted} points",
        accepted=accepted,
        duplicates=duplicates,
        auto_saved_locations=auto_saved,
    )


# ============== Saved Locations List ==============

class SavedLocationResponse(MessageResponse):
    """A saved location in the list."""
    id: uuid.UUID
    seq: int
    arrived_at: datetime
    last_seen_at: datetime
    left_at: datetime | None
    lat: float
    lng: float
    address: str
    source: str
    duration_minutes: int | None


class WorkdayLocationsResponse(MessageResponse):
    """Response with saved locations and legs for a workday."""
    workday_id: uuid.UUID
    date: str
    locations: list[SavedLocationResponse]
    legs: list[dict]
    total_on_site_minutes: int
    total_miles: str


@router.get("/days/today/locations", response_model=WorkdayLocationsResponse | None)
async def embed_get_today_locations(
    embed_ctx: EmbedContext,
    db: Annotated[Session, Depends(get_db)],
):
    """Get today's saved locations with legs and drove-via details."""
    token_data, external_user = embed_ctx
    
    today = date.today()
    
    workday = (
        db.query(Workday)
        .filter(Workday.external_user_id == external_user.id, Workday.date == today)
        .first()
    )
    
    if not workday:
        return None
    
    locations = []
    now = datetime.now(timezone.utc)
    
    for loc in workday.saved_locations:
        duration = None
        if loc.left_at:
            duration = int((loc.left_at - loc.arrived_at).total_seconds() / 60)
        elif loc.source == SavedLocationSource.stop_start:
            duration = int((now - loc.arrived_at).total_seconds() / 60)
        
        locations.append(SavedLocationResponse(
            message="",
            id=loc.id,
            seq=loc.seq,
            arrived_at=loc.arrived_at,
            last_seen_at=loc.last_seen_at,
            left_at=loc.left_at,
            lat=loc.lat,
            lng=loc.lng,
            address=loc.address,
            source=loc.source.value,
            duration_minutes=duration,
        ))
    
    legs_data = []
    for leg in workday.legs:
        passed = (
            db.query(PassedAddress)
            .filter(PassedAddress.leg_id == leg.id)
            .order_by(PassedAddress.seq)
            .all()
        )
        
        legs_data.append({
            "id": str(leg.id),
            "from_location_id": str(leg.from_location_id) if leg.from_location_id else None,
            "to_location_id": str(leg.to_location_id) if leg.to_location_id else None,
            "miles": str(leg.miles),
            "method": leg.method.value,
            "passed_addresses": [
                {
                    "address": pa.address,
                    "street": pa.street,
                }
                for pa in passed
            ],
        })
    
    total_on_site = sum(
        loc.duration_minutes or 0
        for loc in locations
        if loc.source != "manual" or loc.left_at
    )
    
    total_miles = sum(Decimal(l["miles"]) for l in legs_data)
    
    return WorkdayLocationsResponse(
        message="",
        workday_id=workday.id,
        date=workday.date.isoformat(),
        locations=locations,
        legs=legs_data,
        total_on_site_minutes=total_on_site,
        total_miles=str(total_miles),
    )

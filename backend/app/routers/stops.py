from datetime import datetime, timezone, date, timedelta
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import CurrentUser
from app.database import get_db
from app.models import Workday, Stop, Leg, SavedLocation, SavedLocationSource
from app.schemas import StopCreate, StopResponse
from app.services.geocoder import reverse_geocode
from app.services.routing import get_driving_distance
from app.services.speed import SpeedContext, speed_mps_to_mph, is_within_radius

router = APIRouter(prefix="/stops", tags=["stops"])


def get_or_create_workday(db: Session, user_id: uuid.UUID, local_date: date) -> Workday:
    """Get existing workday or create a new one for the given date."""
    workday = (
        db.query(Workday)
        .filter(Workday.user_id == user_id, Workday.date == local_date)
        .first()
    )

    if not workday:
        workday = Workday(
            user_id=user_id,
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


def resolve_client_time(value: datetime | None) -> datetime:
    """Use the phone's timestamp when a drive is uploaded later.

    Returned value is naive UTC so Postgres does not shift it into the
    server's local timezone.
    """
    now = datetime.now(timezone.utc)
    if value is None:
        resolved = now
    elif value.tzinfo is None:
        resolved = value.replace(tzinfo=timezone.utc)
    else:
        resolved = value.astimezone(timezone.utc)
    if resolved > now + timedelta(minutes=5):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Timestamp is in the future",
        )
    if resolved < now - timedelta(days=14):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Timestamp is too old",
        )
    return resolved.replace(tzinfo=None)


def get_next_seq(db: Session, workday_id: uuid.UUID) -> int:
    """Get the next sequence number for a stop."""
    last_stop = (
        db.query(Stop)
        .filter(Stop.workday_id == workday_id)
        .order_by(Stop.seq.desc())
        .first()
    )
    return (last_stop.seq + 1) if last_stop else 1


@router.post("/start", response_model=StopResponse, status_code=status.HTTP_201_CREATED)
async def start_stop(
    stop_data: StopCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    arrived = resolve_client_time(stop_data.arrived_at)
    if stop_data.local_date is not None:
        work_date = stop_data.local_date
    elif stop_data.arrived_at is None:
        work_date = date.today()
    else:
        work_date = arrived.date()
    workday = get_or_create_workday(db, current_user.id, work_date)

    active = get_active_stop(db, workday.id)
    if active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A stop is already active. Please end it before starting a new one.",
        )

    address = await reverse_geocode(stop_data.lat, stop_data.lng)

    seq = get_next_seq(db, workday.id)

    stop = Stop(
        workday_id=workday.id,
        seq=seq,
        arrived_at=arrived,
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
            miles=miles,
            method=method,
        )
        db.add(leg)

    db.commit()
    db.refresh(stop)

    return stop


@router.post("/{stop_id}/stop", response_model=StopResponse)
async def stop_stop(
    stop_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    left_at: datetime | None = None,
):
    stop = (
        db.query(Stop)
        .join(Workday)
        .filter(Stop.id == stop_id, Workday.user_id == current_user.id)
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

    finished_at = resolve_client_time(left_at)
    arrived_utc = (
        stop.arrived_at.replace(tzinfo=None)
        if stop.arrived_at.tzinfo is None
        else stop.arrived_at.astimezone(timezone.utc).replace(tzinfo=None)
    )
    if finished_at < arrived_utc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Leave time is before arrival",
        )
    stop.left_at = finished_at
    db.commit()
    db.refresh(stop)

    return stop


# ============== Save Location ==============

class SaveLocationRequest(BaseModel):
    lat: float
    lng: float
    accuracy_m: float
    speed_mps: float | None = None


class SavedLocationResponse(BaseModel):
    id: uuid.UUID
    seq: int
    lat: float
    lng: float
    address: str
    source: str
    arrived_at: datetime
    left_at: datetime | None
    last_seen_at: datetime | None

    class Config:
        from_attributes = True


class SaveLocationResponseWrapper(BaseModel):
    message: str
    location: SavedLocationResponse


DEDUPE_RADIUS_M = 100.0
DEDUPE_WINDOW_MINUTES = 10
DEFAULT_MAX_SPEED_MPH = 25.0


def check_existing_location_nearby(
    db: Session,
    workday_id: uuid.UUID,
    lat: float,
    lng: float,
    now: datetime,
) -> SavedLocation | None:
    """Check if there's an existing saved location within dedupe radius/window."""
    from datetime import timedelta
    window_start = now - timedelta(minutes=DEDUPE_WINDOW_MINUTES)
    
    recent_locations = (
        db.query(SavedLocation)
        .filter(
            SavedLocation.workday_id == workday_id,
            SavedLocation.arrived_at >= window_start,
        )
        .all()
    )
    
    for loc in recent_locations:
        if is_within_radius(lat, lng, loc.lat, loc.lng, DEDUPE_RADIUS_M):
            return loc
    return None


def get_next_location_seq(db: Session, workday_id: uuid.UUID) -> int:
    """Get the next sequence number for a saved location."""
    last = (
        db.query(SavedLocation.seq)
        .filter(SavedLocation.workday_id == workday_id)
        .order_by(SavedLocation.seq.desc())
        .first()
    )
    return (last[0] + 1) if last else 1


@router.post("/save-location", response_model=SaveLocationResponseWrapper, status_code=status.HTTP_201_CREATED)
async def save_location(
    request: SaveLocationRequest,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Manually save the current location.
    
    Returns 422 if moving too fast (speed filter).
    Returns 409 if duplicate location within 100m/10min.
    """
    today = date.today()
    workday = (
        db.query(Workday)
        .filter(Workday.user_id == current_user.id, Workday.date == today)
        .first()
    )
    
    if not workday:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active workday. Start tracking first.",
        )
    
    now = datetime.now(timezone.utc)
    
    # Speed filter
    max_speed_mph = current_user.max_save_speed_mph or DEFAULT_MAX_SPEED_MPH
    if request.speed_mps is not None:
        speed_mph = speed_mps_to_mph(request.speed_mps)
        if speed_mph is not None and speed_mph >= max_speed_mph:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "code": "moving_too_fast",
                    "message": f"Cannot save location while moving at {speed_mph:.0f} mph. Slow down below {max_speed_mph:.0f} mph.",
                    "speed_mph": round(speed_mph, 1),
                    "threshold_mph": max_speed_mph,
                },
            )
    
    # Dedupe check
    existing = check_existing_location_nearby(db, workday.id, request.lat, request.lng, now)
    if existing:
        existing.last_seen_at = now
        db.commit()
        db.refresh(existing)
        return SaveLocationResponseWrapper(
            message="Location already saved nearby",
            location=SavedLocationResponse(
                id=existing.id,
                seq=existing.seq,
                lat=existing.lat,
                lng=existing.lng,
                address=existing.address,
                source=existing.source.value,
                arrived_at=existing.arrived_at,
                left_at=existing.left_at,
                last_seen_at=existing.last_seen_at,
            ),
        )
    
    # Geocode
    address = await reverse_geocode(request.lat, request.lng)
    
    # Create saved location
    location = SavedLocation(
        workday_id=workday.id,
        seq=get_next_location_seq(db, workday.id),
        lat=request.lat,
        lng=request.lng,
        accuracy_m=request.accuracy_m,
        address=address,
        arrived_at=now,
        last_seen_at=now,
        source=SavedLocationSource.manual,
    )
    db.add(location)
    db.commit()
    db.refresh(location)
    
    return SaveLocationResponseWrapper(
        message="Location saved",
        location=SavedLocationResponse(
            id=location.id,
            seq=location.seq,
            lat=location.lat,
            lng=location.lng,
            address=location.address,
            source=location.source.value,
            arrived_at=location.arrived_at,
            left_at=location.left_at,
            last_seen_at=location.last_seen_at,
        ),
    )

from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import CurrentUser
from app.database import get_db
from app.models import Workday, PassedAddress
from app.schemas import (
    WorkdayResponse, StopResponse, 
    WorkdayWithSavedLocationsResponse, SavedLocationSchema,
    LegWithDroveViaSchema, DroveViaSchema,
)

router = APIRouter(prefix="/days", tags=["days"])


@router.get("/today", response_model=WorkdayWithSavedLocationsResponse | None)
async def get_today(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    today = date.today()

    workday = (
        db.query(Workday)
        .filter(Workday.user_id == current_user.id, Workday.date == today)
        .first()
    )

    if not workday:
        return None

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

    # Build legs with drove-via addresses
    legs_with_drove_via = []
    for leg in workday.legs:
        passed_addresses = (
            db.query(PassedAddress)
            .filter(PassedAddress.leg_id == leg.id)
            .order_by(PassedAddress.recorded_at)
            .all()
        )
        drove_via = [
            DroveViaSchema(
                address=pa.address,
                lat=pa.lat,
                lng=pa.lng,
                recorded_at=pa.recorded_at,
            )
            for pa in passed_addresses
        ]
        legs_with_drove_via.append(LegWithDroveViaSchema(
            id=leg.id,
            from_stop_id=leg.from_stop_id,
            to_stop_id=leg.to_stop_id,
            miles=leg.miles,
            method=leg.method.value,
            drove_via=drove_via,
        ))

    # Build saved locations list
    saved_locations = [
        SavedLocationSchema(
            id=loc.id,
            seq=loc.seq,
            lat=loc.lat,
            lng=loc.lng,
            address=loc.address,
            source=loc.source.value,
            arrived_at=loc.arrived_at,
            left_at=loc.left_at,
            last_seen_at=loc.last_seen_at,
        )
        for loc in workday.saved_locations
    ]

    return WorkdayWithSavedLocationsResponse(
        id=workday.id,
        date=workday.date,
        started_at=workday.started_at,
        ended_at=workday.ended_at,
        stops=[StopResponse.model_validate(s) for s in workday.stops],
        legs=legs_with_drove_via,
        saved_locations=saved_locations,
        total_on_site_minutes=total_on_site_minutes,
        total_miles=total_miles,
        active_stop=active_stop,
    )

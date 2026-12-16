import math
from decimal import Decimal
import httpx

from app.models import LegMethod


EARTH_RADIUS_MILES = 3958.8


def haversine_miles(lat1: float, lng1: float, lat2: float, lng2: float) -> Decimal:
    """Calculate the great circle distance in miles between two points."""
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)

    a = math.sin(dlat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlng / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))

    return Decimal(str(round(EARTH_RADIUS_MILES * c, 2)))


async def get_driving_distance(
    from_lat: float, from_lng: float, to_lat: float, to_lng: float
) -> tuple[Decimal, LegMethod]:
    """
    Get driving distance between two points.
    Tries OSRM first, falls back to haversine * 1.2 on failure.
    Returns (miles, method used).
    """
    osrm_miles = await _osrm_distance(from_lat, from_lng, to_lat, to_lng)
    if osrm_miles is not None:
        return osrm_miles, LegMethod.routing

    haversine = haversine_miles(from_lat, from_lng, to_lat, to_lng)
    adjusted = Decimal(str(round(float(haversine) * 1.2, 2)))
    return adjusted, LegMethod.haversine


async def _osrm_distance(
    from_lat: float, from_lng: float, to_lat: float, to_lng: float
) -> Decimal | None:
    """Query OSRM for driving distance."""
    url = f"http://router.project-osrm.org/route/v1/driving/{from_lng},{from_lat};{to_lng},{to_lat}"
    params = {"overview": "false"}

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url, params=params)
            if response.status_code == 200:
                data = response.json()
                if data.get("code") == "Ok" and data.get("routes"):
                    meters = data["routes"][0].get("distance", 0)
                    miles = meters / 1609.34
                    return Decimal(str(round(miles, 2)))
    except Exception:
        pass

    return None

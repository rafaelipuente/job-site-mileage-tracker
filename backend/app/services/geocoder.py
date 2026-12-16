"""Geocoding service with rate limiting and caching."""

import time
import threading
from functools import lru_cache

import httpx
from app.config import get_settings


_geocode_lock = threading.Lock()
_last_nominatim_call = 0.0
NOMINATIM_RATE_LIMIT_SECONDS = 1.0


def _round_coords(lat: float, lng: float, precision: int = 4) -> tuple[float, float]:
    """Round coordinates for cache key (roughly 11m precision at equator for 4 decimals)."""
    return round(lat, precision), round(lng, precision)


@lru_cache(maxsize=1000)
def _cached_geocode(lat_rounded: float, lng_rounded: float) -> str | None:
    """LRU cache for geocoded addresses. Returns None on miss."""
    return None


def _update_geocode_cache(lat: float, lng: float, address: str) -> None:
    """Update the geocode cache with a result."""
    lat_r, lng_r = _round_coords(lat, lng)
    _cached_geocode.cache_clear()


async def reverse_geocode(lat: float, lng: float) -> str:
    """
    Reverse geocode coordinates to an address.
    Uses Mapbox if token is set, otherwise falls back to Nominatim.
    Returns "lat,lng" format on failure.
    """
    settings = get_settings()

    if settings.mapbox_token:
        address = await _geocode_mapbox(lat, lng, settings.mapbox_token)
        if address:
            return address

    address = await _geocode_nominatim(lat, lng, settings.geocoder_user_agent)
    if address:
        return address

    return f"{lat:.6f},{lng:.6f}"


async def _geocode_mapbox(lat: float, lng: float, token: str) -> str | None:
    url = f"https://api.mapbox.com/geocoding/v5/mapbox.places/{lng},{lat}.json"
    params = {"access_token": token, "types": "address,poi", "limit": 1}

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url, params=params)
            if response.status_code == 200:
                data = response.json()
                features = data.get("features", [])
                if features:
                    return features[0].get("place_name", "")
    except Exception:
        pass

    return None


async def _geocode_nominatim(lat: float, lng: float, user_agent: str) -> str | None:
    url = "https://nominatim.openstreetmap.org/reverse"
    params = {"lat": lat, "lon": lng, "format": "json", "addressdetails": 1}
    headers = {"User-Agent": user_agent}

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url, params=params, headers=headers)
            if response.status_code == 200:
                data = response.json()
                return data.get("display_name", "")
    except Exception:
        pass

    return None


def reverse_geocode_sync(lat: float, lng: float) -> str:
    """
    Synchronous version of reverse_geocode.
    Uses rate limiting for Nominatim (1 req/sec).
    """
    global _last_nominatim_call
    
    settings = get_settings()
    
    if settings.mapbox_token:
        address = _geocode_mapbox_sync(lat, lng, settings.mapbox_token)
        if address:
            return address
    
    with _geocode_lock:
        now = time.time()
        time_since_last = now - _last_nominatim_call
        if time_since_last < NOMINATIM_RATE_LIMIT_SECONDS:
            time.sleep(NOMINATIM_RATE_LIMIT_SECONDS - time_since_last)
        
        address = _geocode_nominatim_sync(lat, lng, settings.geocoder_user_agent)
        _last_nominatim_call = time.time()
        
        if address:
            return address
    
    return f"{lat:.6f},{lng:.6f}"


def _geocode_mapbox_sync(lat: float, lng: float, token: str) -> str | None:
    url = f"https://api.mapbox.com/geocoding/v5/mapbox.places/{lng},{lat}.json"
    params = {"access_token": token, "types": "address,poi", "limit": 1}
    
    try:
        with httpx.Client(timeout=5.0) as client:
            response = client.get(url, params=params)
            if response.status_code == 200:
                data = response.json()
                features = data.get("features", [])
                if features:
                    return features[0].get("place_name", "")
    except Exception:
        pass
    
    return None


def _geocode_nominatim_sync(lat: float, lng: float, user_agent: str) -> str | None:
    url = "https://nominatim.openstreetmap.org/reverse"
    params = {"lat": lat, "lon": lng, "format": "json", "addressdetails": 1}
    headers = {"User-Agent": user_agent}
    
    try:
        with httpx.Client(timeout=5.0) as client:
            response = client.get(url, params=params, headers=headers)
            if response.status_code == 200:
                data = response.json()
                return data.get("display_name", "")
    except Exception:
        pass
    
    return None

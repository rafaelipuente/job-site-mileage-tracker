"""Speed calculation and filtering utilities."""

import math
from datetime import datetime, timedelta
from typing import NamedTuple
from statistics import median

from app.models import SpeedSource


# Constants
MPS_TO_MPH = 2.23694
MPH_TO_MPS = 0.44704
EARTH_RADIUS_M = 6371000
MIN_TIME_DELTA_SECONDS = 3
MAX_ACCURACY_M = 50
ROLLING_WINDOW_SIZE = 3
HYSTERESIS_SAMPLES = 2


class SpeedResult(NamedTuple):
    speed_mps: float | None
    speed_source: SpeedSource
    is_slow: bool | None


class SpeedContext:
    """
    Maintains state for speed calculation with rolling median and hysteresis.
    """
    
    def __init__(self, max_speed_mph: float = 25.0):
        self.max_speed_mps = max_speed_mph * MPH_TO_MPS
        self.recent_speeds: list[float] = []
        self.consecutive_slow_count = 0
        self.is_moving = False
    
    def get_smoothed_speed(self) -> float | None:
        """Get rolling median of recent speeds."""
        if not self.recent_speeds:
            return None
        return median(self.recent_speeds[-ROLLING_WINDOW_SIZE:])
    
    def add_speed_sample(self, speed_mps: float | None) -> bool | None:
        """
        Add a speed sample and return whether currently considered slow.
        
        Returns:
            True = slow (can save), False = moving (can't save), None = unknown
        """
        if speed_mps is None:
            return None
        
        self.recent_speeds.append(speed_mps)
        if len(self.recent_speeds) > ROLLING_WINDOW_SIZE:
            self.recent_speeds = self.recent_speeds[-ROLLING_WINDOW_SIZE:]
        
        smoothed = self.get_smoothed_speed()
        if smoothed is None:
            return None
        
        if self.is_moving:
            if smoothed < self.max_speed_mps:
                self.consecutive_slow_count += 1
                if self.consecutive_slow_count >= HYSTERESIS_SAMPLES:
                    self.is_moving = False
                    self.consecutive_slow_count = 0
            else:
                self.consecutive_slow_count = 0
        else:
            if smoothed >= self.max_speed_mps:
                self.is_moving = True
                self.consecutive_slow_count = 0
        
        return not self.is_moving


def haversine_distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in meters between two points."""
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlng / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    
    return EARTH_RADIUS_M * c


def compute_speed_from_fixes(
    lat1: float, lng1: float, time1: datetime, accuracy1: float,
    lat2: float, lng2: float, time2: datetime, accuracy2: float,
) -> float | None:
    """
    Compute speed from two consecutive GPS fixes.
    
    Returns speed in m/s, or None if the fixes are too close in time
    or accuracy is too poor.
    """
    if accuracy1 > MAX_ACCURACY_M or accuracy2 > MAX_ACCURACY_M:
        return None
    
    time_delta = abs((time2 - time1).total_seconds())
    if time_delta < MIN_TIME_DELTA_SECONDS:
        return None
    
    distance = haversine_distance_m(lat1, lng1, lat2, lng2)
    return distance / time_delta


def calculate_speed(
    lat: float,
    lng: float,
    recorded_at: datetime,
    accuracy_m: float,
    device_speed_mps: float | None,
    prev_lat: float | None,
    prev_lng: float | None,
    prev_recorded_at: datetime | None,
    prev_accuracy_m: float | None,
) -> tuple[float | None, SpeedSource]:
    """
    Calculate speed for a position point.
    
    Prefers device-reported speed when available and accurate,
    falls back to computing from consecutive fixes.
    
    Returns (speed_mps, speed_source).
    """
    if (
        device_speed_mps is not None 
        and device_speed_mps >= 0 
        and accuracy_m <= MAX_ACCURACY_M
    ):
        return device_speed_mps, SpeedSource.device
    
    if (
        prev_lat is not None 
        and prev_lng is not None 
        and prev_recorded_at is not None
        and prev_accuracy_m is not None
    ):
        computed = compute_speed_from_fixes(
            prev_lat, prev_lng, prev_recorded_at, prev_accuracy_m,
            lat, lng, recorded_at, accuracy_m,
        )
        if computed is not None:
            return computed, SpeedSource.computed
    
    return None, SpeedSource.unknown


def speed_mps_to_mph(speed_mps: float | None) -> float | None:
    """Convert m/s to mph."""
    if speed_mps is None:
        return None
    return speed_mps * MPS_TO_MPH


def speed_mph_to_mps(speed_mph: float) -> float:
    """Convert mph to m/s."""
    return speed_mph * MPH_TO_MPS


def is_within_radius(
    lat1: float, lng1: float,
    lat2: float, lng2: float,
    radius_m: float,
) -> bool:
    """Check if two points are within a given radius."""
    return haversine_distance_m(lat1, lng1, lat2, lng2) <= radius_m

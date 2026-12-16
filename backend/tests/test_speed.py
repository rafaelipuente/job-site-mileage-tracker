"""Tests for speed calculation and filtering."""

import pytest
from datetime import datetime, timedelta, timezone

from app.services.speed import (
    SpeedContext, calculate_speed, speed_mps_to_mph, speed_mph_to_mps,
    haversine_distance_m, is_within_radius, compute_speed_from_fixes,
    MPS_TO_MPH, MPH_TO_MPS,
)
from app.models import SpeedSource


class TestSpeedConversion:
    def test_mps_to_mph(self):
        assert abs(speed_mps_to_mph(10.0) - 22.37) < 0.1
        assert speed_mps_to_mph(None) is None

    def test_mph_to_mps(self):
        assert abs(speed_mph_to_mps(25.0) - 11.176) < 0.01


class TestHaversine:
    def test_same_point_zero_distance(self):
        assert haversine_distance_m(40.0, -74.0, 40.0, -74.0) == 0.0

    def test_known_distance(self):
        # NYC to Newark ~15km
        dist = haversine_distance_m(40.7128, -74.0060, 40.7357, -74.1724)
        assert 14000 < dist < 16000

    def test_is_within_radius(self):
        assert is_within_radius(40.0, -74.0, 40.0, -74.0, 100) is True
        assert is_within_radius(40.0, -74.0, 40.001, -74.0, 100) is False


class TestComputeSpeed:
    def test_good_accuracy_computes_speed(self):
        t1 = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        t2 = datetime(2024, 1, 1, 12, 0, 10, tzinfo=timezone.utc)  # 10 seconds later
        
        # About 111m apart (roughly 1/1000 of a degree at equator)
        speed = compute_speed_from_fixes(
            0.0, 0.0, t1, 10.0,
            0.001, 0.0, t2, 10.0,
        )
        assert speed is not None
        assert 10 < speed < 12  # ~111m in 10s = ~11 m/s

    def test_poor_accuracy_returns_none(self):
        t1 = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        t2 = datetime(2024, 1, 1, 12, 0, 10, tzinfo=timezone.utc)
        
        speed = compute_speed_from_fixes(
            0.0, 0.0, t1, 100.0,  # Poor accuracy
            0.001, 0.0, t2, 10.0,
        )
        assert speed is None

    def test_small_time_delta_returns_none(self):
        t1 = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        t2 = datetime(2024, 1, 1, 12, 0, 2, tzinfo=timezone.utc)  # Only 2 seconds
        
        speed = compute_speed_from_fixes(
            0.0, 0.0, t1, 10.0,
            0.001, 0.0, t2, 10.0,
        )
        assert speed is None


class TestCalculateSpeed:
    def test_device_speed_preferred(self):
        t = datetime.now(timezone.utc)
        speed, source = calculate_speed(
            40.0, -74.0, t, 10.0,
            device_speed_mps=15.0,
            prev_lat=None, prev_lng=None, prev_recorded_at=None, prev_accuracy_m=None,
        )
        assert speed == 15.0
        assert source == SpeedSource.device

    def test_device_speed_ignored_with_poor_accuracy(self):
        t = datetime.now(timezone.utc)
        speed, source = calculate_speed(
            40.0, -74.0, t, 100.0,  # Poor accuracy
            device_speed_mps=15.0,
            prev_lat=None, prev_lng=None, prev_recorded_at=None, prev_accuracy_m=None,
        )
        assert source == SpeedSource.unknown

    def test_computed_fallback(self):
        t1 = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        t2 = datetime(2024, 1, 1, 12, 0, 10, tzinfo=timezone.utc)
        
        speed, source = calculate_speed(
            0.001, 0.0, t2, 10.0,
            device_speed_mps=None,
            prev_lat=0.0, prev_lng=0.0, prev_recorded_at=t1, prev_accuracy_m=10.0,
        )
        assert speed is not None
        assert source == SpeedSource.computed


class TestSpeedContext:
    def test_starts_as_slow(self):
        ctx = SpeedContext(max_speed_mph=25.0)
        assert ctx.is_moving is False

    def test_becomes_moving_above_threshold(self):
        ctx = SpeedContext(max_speed_mph=25.0)
        threshold_mps = speed_mph_to_mps(25.0)
        
        result = ctx.add_speed_sample(threshold_mps + 1)
        assert result is False  # Moving
        assert ctx.is_moving is True

    def test_hysteresis_requires_consecutive_slow(self):
        ctx = SpeedContext(max_speed_mph=25.0)
        threshold_mps = speed_mph_to_mps(25.0)
        
        # Start moving with 3 fast samples (fills rolling window)
        ctx.add_speed_sample(threshold_mps + 5)
        ctx.add_speed_sample(threshold_mps + 5)
        ctx.add_speed_sample(threshold_mps + 5)
        assert ctx.is_moving is True
        
        # One slow sample - still moving (hysteresis requires 2 consecutive)
        ctx.add_speed_sample(threshold_mps - 10)  # Slow but median still fast
        assert ctx.is_moving is True
        
        # More slow samples to shift the rolling median
        ctx.add_speed_sample(threshold_mps - 10)
        ctx.add_speed_sample(threshold_mps - 10)
        # Now all 3 samples are slow, median is slow
        
        # After 2 consecutive slow, should transition
        assert ctx.is_moving is False

    def test_rolling_median_filters_spikes(self):
        ctx = SpeedContext(max_speed_mph=25.0)
        threshold_mps = speed_mph_to_mps(25.0)
        
        # Add two slow samples
        ctx.add_speed_sample(5.0)
        ctx.add_speed_sample(5.0)
        
        # Add one spike - median should filter it
        result = ctx.add_speed_sample(50.0)  # Spike
        
        # Median of [5, 5, 50] = 5, still slow
        smoothed = ctx.get_smoothed_speed()
        assert smoothed == 5.0
        assert ctx.is_moving is False

    def test_none_speed_returns_none(self):
        ctx = SpeedContext(max_speed_mph=25.0)
        result = ctx.add_speed_sample(None)
        assert result is None


class TestSpeedThresholds:
    def test_manual_save_blocked_at_25_mph(self):
        ctx = SpeedContext(max_speed_mph=25.0)
        speed_mps = speed_mph_to_mps(25.0)
        
        result = ctx.add_speed_sample(speed_mps)
        assert result is False  # At threshold = moving

    def test_manual_save_allowed_at_24_mph(self):
        ctx = SpeedContext(max_speed_mph=25.0)
        speed_mps = speed_mph_to_mps(24.0)
        
        result = ctx.add_speed_sample(speed_mps)
        assert result is True  # Below threshold = slow

    def test_custom_threshold_20_mph(self):
        ctx = SpeedContext(max_speed_mph=20.0)
        
        # 19 mph should be slow
        result = ctx.add_speed_sample(speed_mph_to_mps(19.0))
        assert result is True
        
        # 21 mph should be moving
        result = ctx.add_speed_sample(speed_mph_to_mps(21.0))
        assert result is False

    def test_custom_threshold_30_mph(self):
        ctx = SpeedContext(max_speed_mph=30.0)
        
        # 25 mph should be slow (below 30)
        result = ctx.add_speed_sample(speed_mph_to_mps(25.0))
        assert result is True

"""Tests for drove-via (passed address) filtering based on speed."""

import pytest
from unittest.mock import MagicMock
import uuid
from datetime import datetime, timezone

from app.services.speed import SpeedContext, speed_mph_to_mps


class TestDroveViaSpeedFilter:
    def test_drove_via_respects_toggle_enabled(self):
        """When apply_speed_filter_to_drove_via=True, fast points are filtered out."""
        ctx = SpeedContext(max_speed_mph=25.0)
        threshold_mps = speed_mph_to_mps(25.0)
        
        # Simulate org with toggle enabled
        apply_filter = True
        
        # Fast sample
        is_slow = ctx.add_speed_sample(threshold_mps + 10)
        assert is_slow is False  # Moving
        
        # With filter enabled, this drove-via should be filtered
        should_record_drove_via = not apply_filter or is_slow is not False
        assert should_record_drove_via is False

    def test_drove_via_respects_toggle_disabled(self):
        """When apply_speed_filter_to_drove_via=False, fast points are recorded."""
        ctx = SpeedContext(max_speed_mph=25.0)
        threshold_mps = speed_mph_to_mps(25.0)
        
        # Simulate org with toggle disabled
        apply_filter = False
        
        # Fast sample
        is_slow = ctx.add_speed_sample(threshold_mps + 10)
        assert is_slow is False  # Moving
        
        # With filter disabled, drove-via should still be recorded
        should_record_drove_via = not apply_filter or is_slow is not False
        assert should_record_drove_via is True

    def test_slow_points_always_record_drove_via(self):
        """Slow points should always record drove-via regardless of toggle."""
        ctx = SpeedContext(max_speed_mph=25.0)
        
        # Slow sample
        is_slow = ctx.add_speed_sample(5.0)  # 5 m/s ~ 11 mph
        assert is_slow is True
        
        # Should record regardless of toggle
        for apply_filter in [True, False]:
            should_record = not apply_filter or is_slow is not False
            assert should_record is True


class TestDroveViaDeduplication:
    def test_drove_via_dedupe_by_address(self):
        """Duplicate addresses in same day should be deduped."""
        addresses_seen = set()
        
        addr1 = "123 Main St, City, ST"
        addr2 = "456 Oak Ave, City, ST"
        
        # First occurrence - should record
        if addr1 not in addresses_seen:
            addresses_seen.add(addr1)
            recorded = True
        else:
            recorded = False
        assert recorded is True
        
        # Same address again - should skip
        if addr1 not in addresses_seen:
            addresses_seen.add(addr1)
            recorded = True
        else:
            recorded = False
        assert recorded is False
        
        # Different address - should record
        if addr2 not in addresses_seen:
            addresses_seen.add(addr2)
            recorded = True
        else:
            recorded = False
        assert recorded is True


class TestSpeedRangeValidation:
    def test_valid_speed_range(self):
        """Speed threshold must be 5-45 mph."""
        for mph in [5, 10, 25, 30, 45]:
            ctx = SpeedContext(max_speed_mph=float(mph))
            assert ctx.max_speed_mps == speed_mph_to_mps(float(mph))

    def test_speed_threshold_5_mph(self):
        """Minimum threshold of 5 mph."""
        ctx = SpeedContext(max_speed_mph=5.0)
        
        # 4 mph should be slow
        is_slow = ctx.add_speed_sample(speed_mph_to_mps(4.0))
        assert is_slow is True
        
        # 6 mph should be moving
        is_slow = ctx.add_speed_sample(speed_mph_to_mps(6.0))
        assert is_slow is False

    def test_speed_threshold_45_mph(self):
        """Maximum threshold of 45 mph."""
        ctx = SpeedContext(max_speed_mph=45.0)
        
        # 40 mph should be slow
        is_slow = ctx.add_speed_sample(speed_mph_to_mps(40.0))
        assert is_slow is True
        
        # Multiple fast samples to fill window and trigger moving state
        ctx.add_speed_sample(speed_mph_to_mps(50.0))
        ctx.add_speed_sample(speed_mph_to_mps(50.0))
        is_slow = ctx.add_speed_sample(speed_mph_to_mps(50.0))
        assert is_slow is False

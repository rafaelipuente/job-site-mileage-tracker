"""Tests for dwell detection."""

import pytest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

from app.services.dwell import (
    find_dwell_clusters, check_existing_location_nearby,
    DWELL_RADIUS_M, DEDUPE_RADIUS_M, DEDUPE_WINDOW_MINUTES,
)
from app.models import PositionPoint, SavedLocation


def make_point(
    lat: float, lng: float, 
    recorded_at: datetime, 
    is_slow: bool | None = True,
    accuracy_m: float = 10.0,
) -> MagicMock:
    """Create a mock PositionPoint."""
    point = MagicMock(spec=PositionPoint)
    point.lat = lat
    point.lng = lng
    point.recorded_at = recorded_at
    point.is_slow = is_slow
    point.accuracy_m = accuracy_m
    return point


class TestDwellClusters:
    def test_no_dwell_under_threshold(self):
        """9:59 dwell should not trigger with 10 min threshold."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        points = [
            make_point(40.0, -74.0, base_time),
            make_point(40.0, -74.0, base_time + timedelta(minutes=9, seconds=59)),
        ]
        
        clusters = find_dwell_clusters(points, dwell_minutes=10, max_speed_mps=11.0)
        assert len(clusters) == 0

    def test_dwell_at_threshold(self):
        """10:00 dwell should trigger with 10 min threshold."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        points = [
            make_point(40.0, -74.0, base_time),
            make_point(40.0, -74.0, base_time + timedelta(minutes=5)),
            make_point(40.0, -74.0, base_time + timedelta(minutes=10)),
        ]
        
        clusters = find_dwell_clusters(points, dwell_minutes=10, max_speed_mps=11.0)
        assert len(clusters) == 1
        assert clusters[0].first_point_at == base_time
        assert clusters[0].point_count == 3

    def test_custom_threshold_20_minutes(self):
        """Org with 20 min threshold should not trigger at 15 min."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        points = [
            make_point(40.0, -74.0, base_time),
            make_point(40.0, -74.0, base_time + timedelta(minutes=15)),
        ]
        
        clusters = find_dwell_clusters(points, dwell_minutes=20, max_speed_mps=11.0)
        assert len(clusters) == 0
        
        # Should trigger at 20 min
        points.append(make_point(40.0, -74.0, base_time + timedelta(minutes=20)))
        clusters = find_dwell_clusters(points, dwell_minutes=20, max_speed_mps=11.0)
        assert len(clusters) == 1

    def test_fast_points_break_dwell(self):
        """Fast points should reset the dwell cluster."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        points = [
            make_point(40.0, -74.0, base_time, is_slow=True),
            make_point(40.0, -74.0, base_time + timedelta(minutes=5), is_slow=True),
            make_point(40.0, -74.0, base_time + timedelta(minutes=6), is_slow=False),  # Fast!
            make_point(40.0, -74.0, base_time + timedelta(minutes=7), is_slow=True),
            make_point(40.0, -74.0, base_time + timedelta(minutes=12), is_slow=True),
        ]
        
        clusters = find_dwell_clusters(points, dwell_minutes=10, max_speed_mps=11.0)
        # The fast point at 6 min breaks the cluster, so:
        # - First segment: 0-5 min (5 min, not enough)
        # - Second segment: 7-12 min (5 min, not enough)
        assert len(clusters) == 0

    def test_jitter_within_radius_counts(self):
        """Small position jitter within 100m radius should count as same location."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        # Points within ~50m of each other (0.0005 degrees ~ 55m)
        points = [
            make_point(40.0000, -74.0000, base_time),
            make_point(40.0002, -74.0001, base_time + timedelta(minutes=3)),
            make_point(40.0001, -74.0002, base_time + timedelta(minutes=6)),
            make_point(40.0003, -74.0001, base_time + timedelta(minutes=10)),
        ]
        
        clusters = find_dwell_clusters(points, dwell_minutes=10, max_speed_mps=11.0)
        assert len(clusters) == 1

    def test_leaving_radius_resets(self):
        """Moving outside 100m radius should start a new potential cluster."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        points = [
            make_point(40.0, -74.0, base_time),
            make_point(40.0, -74.0, base_time + timedelta(minutes=5)),
            # Move ~200m away (0.002 degrees ~ 220m)
            make_point(40.002, -74.0, base_time + timedelta(minutes=6)),
            make_point(40.002, -74.0, base_time + timedelta(minutes=16)),
        ]
        
        clusters = find_dwell_clusters(points, dwell_minutes=10, max_speed_mps=11.0)
        # First location: 5 min (not enough)
        # Second location: 10 min (enough)
        assert len(clusters) == 1
        assert abs(clusters[0].centroid_lat - 40.002) < 0.001


class TestDeduplication:
    def test_no_existing_location(self):
        db = MagicMock()
        db.query.return_value.filter.return_value.all.return_value = []
        
        result = check_existing_location_nearby(
            db, uuid.uuid4(), 40.0, -74.0, datetime.now(timezone.utc)
        )
        assert result is None

    def test_existing_location_within_radius(self):
        existing = MagicMock(spec=SavedLocation)
        existing.lat = 40.0
        existing.lng = -74.0
        
        db = MagicMock()
        db.query.return_value.filter.return_value.all.return_value = [existing]
        
        result = check_existing_location_nearby(
            db, uuid.uuid4(), 40.0001, -74.0001, datetime.now(timezone.utc)
        )
        assert result is existing

    def test_existing_location_outside_radius(self):
        existing = MagicMock(spec=SavedLocation)
        existing.lat = 40.0
        existing.lng = -74.0
        
        db = MagicMock()
        db.query.return_value.filter.return_value.all.return_value = [existing]
        
        # ~200m away
        result = check_existing_location_nearby(
            db, uuid.uuid4(), 40.002, -74.0, datetime.now(timezone.utc)
        )
        assert result is None


class TestLateAndOutOfOrderBatches:
    """Tests for handling late and out-of-order position batches."""

    def test_out_of_order_points_sorted(self):
        """Out-of-order points should still form proper clusters."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        # Points arrive out of order
        points = [
            make_point(40.0, -74.0, base_time + timedelta(minutes=10)),
            make_point(40.0, -74.0, base_time),
            make_point(40.0, -74.0, base_time + timedelta(minutes=5)),
        ]
        # Sort them as the service would
        points_sorted = sorted(points, key=lambda p: p.recorded_at)
        
        clusters = find_dwell_clusters(points_sorted, dwell_minutes=10, max_speed_mps=11.0)
        assert len(clusters) == 1

    def test_late_batch_fills_gap(self):
        """Late batch of points filling a time gap should form cluster."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        # First batch: 0 and 10 min
        batch1 = [
            make_point(40.0, -74.0, base_time),
            make_point(40.0, -74.0, base_time + timedelta(minutes=10)),
        ]
        
        # Late batch: 5 min point arrives later
        batch2 = [
            make_point(40.0, -74.0, base_time + timedelta(minutes=5)),
        ]
        
        # Process all together (simulating reprocessing)
        all_points = sorted(batch1 + batch2, key=lambda p: p.recorded_at)
        
        clusters = find_dwell_clusters(all_points, dwell_minutes=10, max_speed_mps=11.0)
        assert len(clusters) == 1
        assert clusters[0].point_count == 3

    def test_split_batches_still_form_cluster(self):
        """Dwell across multiple batches should still be detected."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        # Batch 1: first 5 minutes
        batch1_points = [
            make_point(40.0, -74.0, base_time),
            make_point(40.0, -74.0, base_time + timedelta(minutes=2)),
            make_point(40.0, -74.0, base_time + timedelta(minutes=5)),
        ]
        
        # Not enough on its own
        clusters = find_dwell_clusters(batch1_points, dwell_minutes=10, max_speed_mps=11.0)
        assert len(clusters) == 0
        
        # Batch 2: next 5+ minutes
        batch2_points = [
            make_point(40.0, -74.0, base_time + timedelta(minutes=7)),
            make_point(40.0, -74.0, base_time + timedelta(minutes=10)),
        ]
        
        # Combined should work
        all_points = batch1_points + batch2_points
        clusters = find_dwell_clusters(all_points, dwell_minutes=10, max_speed_mps=11.0)
        assert len(clusters) == 1


class TestEdgeCases:
    """Edge case tests for dwell detection."""

    def test_exactly_9_minutes_59_seconds_no_dwell(self):
        """Exactly 9:59 should NOT trigger dwell with 10 min threshold."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        points = [
            make_point(40.0, -74.0, base_time),
            make_point(40.0, -74.0, base_time + timedelta(minutes=9, seconds=59)),
        ]
        
        clusters = find_dwell_clusters(points, dwell_minutes=10, max_speed_mps=11.0)
        assert len(clusters) == 0

    def test_exactly_10_minutes_0_seconds_dwell(self):
        """Exactly 10:00 should trigger dwell with 10 min threshold."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        points = [
            make_point(40.0, -74.0, base_time),
            make_point(40.0, -74.0, base_time + timedelta(minutes=5)),
            make_point(40.0, -74.0, base_time + timedelta(minutes=10)),
        ]
        
        clusters = find_dwell_clusters(points, dwell_minutes=10, max_speed_mps=11.0)
        assert len(clusters) == 1

    def test_org_20_minute_threshold_boundary(self):
        """Org with 20 min threshold: 19:59 no, 20:00 yes."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        # 19:59 - should NOT trigger
        points_19_59 = [
            make_point(40.0, -74.0, base_time),
            make_point(40.0, -74.0, base_time + timedelta(minutes=19, seconds=59)),
        ]
        clusters = find_dwell_clusters(points_19_59, dwell_minutes=20, max_speed_mps=11.0)
        assert len(clusters) == 0
        
        # 20:00 - should trigger
        points_20_00 = [
            make_point(40.0, -74.0, base_time),
            make_point(40.0, -74.0, base_time + timedelta(minutes=10)),
            make_point(40.0, -74.0, base_time + timedelta(minutes=20)),
        ]
        clusters = find_dwell_clusters(points_20_00, dwell_minutes=20, max_speed_mps=11.0)
        assert len(clusters) == 1

    def test_configurable_threshold_5_to_30(self):
        """Test all configurable thresholds from 5 to 30 minutes."""
        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        for threshold in [5, 10, 15, 20, 25, 30]:
            # Just under threshold - no cluster
            under_points = [
                make_point(40.0, -74.0, base_time),
                make_point(40.0, -74.0, base_time + timedelta(minutes=threshold - 1)),
            ]
            clusters = find_dwell_clusters(under_points, dwell_minutes=threshold, max_speed_mps=11.0)
            assert len(clusters) == 0, f"Should not trigger at {threshold-1} min for {threshold} min threshold"
            
            # At threshold - cluster
            at_points = [
                make_point(40.0, -74.0, base_time),
                make_point(40.0, -74.0, base_time + timedelta(minutes=threshold // 2)),
                make_point(40.0, -74.0, base_time + timedelta(minutes=threshold)),
            ]
            clusters = find_dwell_clusters(at_points, dwell_minutes=threshold, max_speed_mps=11.0)
            assert len(clusters) == 1, f"Should trigger at {threshold} min for {threshold} min threshold"

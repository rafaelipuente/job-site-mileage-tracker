"""Dwell detection for auto-saving locations."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import NamedTuple
from statistics import mean

from sqlalchemy.orm import Session

from app.models import (
    PositionPoint, SavedLocation, SavedLocationSource, Workday,
)
from app.services.speed import haversine_distance_m, is_within_radius


DWELL_RADIUS_M = 100
DEDUPE_RADIUS_M = 100
DEDUPE_WINDOW_MINUTES = 10


class DwellCluster(NamedTuple):
    """A cluster of points representing a potential dwell."""
    centroid_lat: float
    centroid_lng: float
    first_point_at: datetime
    last_point_at: datetime
    point_count: int
    avg_accuracy_m: float


def find_dwell_clusters(
    points: list[PositionPoint],
    dwell_minutes: int,
    max_speed_mps: float,
) -> list[DwellCluster]:
    """
    Find dwell clusters in a sequence of position points.
    
    A dwell cluster is formed when:
    - Points stay within DWELL_RADIUS_M of the cluster centroid
    - All points in the cluster have is_slow=True
    - The duration (first to last point) >= dwell_minutes
    
    Points with is_slow=False or None break/reset the cluster.
    
    Args:
        points: Position points ordered by recorded_at
        dwell_minutes: Minimum duration for a dwell
        max_speed_mps: Maximum speed threshold (for reference)
    
    Returns:
        List of detected dwell clusters
    """
    if not points:
        return []
    
    dwell_threshold = timedelta(minutes=dwell_minutes)
    clusters: list[DwellCluster] = []
    
    current_cluster_points: list[PositionPoint] = []
    
    for point in points:
        if point.is_slow is not True:
            if current_cluster_points:
                cluster = _try_form_cluster(current_cluster_points, dwell_threshold)
                if cluster:
                    clusters.append(cluster)
            current_cluster_points = []
            continue
        
        if not current_cluster_points:
            current_cluster_points = [point]
            continue
        
        centroid_lat, centroid_lng = _compute_centroid(current_cluster_points)
        
        if is_within_radius(centroid_lat, centroid_lng, point.lat, point.lng, DWELL_RADIUS_M):
            current_cluster_points.append(point)
        else:
            cluster = _try_form_cluster(current_cluster_points, dwell_threshold)
            if cluster:
                clusters.append(cluster)
            current_cluster_points = [point]
    
    if current_cluster_points:
        cluster = _try_form_cluster(current_cluster_points, dwell_threshold)
        if cluster:
            clusters.append(cluster)
    
    return clusters


def _compute_centroid(points: list[PositionPoint]) -> tuple[float, float]:
    """Compute the centroid of a list of points."""
    if not points:
        raise ValueError("Cannot compute centroid of empty list")
    
    lat = mean(p.lat for p in points)
    lng = mean(p.lng for p in points)
    return lat, lng


def _try_form_cluster(
    points: list[PositionPoint],
    dwell_threshold: timedelta,
) -> DwellCluster | None:
    """Try to form a dwell cluster from a list of points."""
    if len(points) < 2:
        return None
    
    first_at = points[0].recorded_at
    last_at = points[-1].recorded_at
    duration = last_at - first_at
    
    if duration < dwell_threshold:
        return None
    
    centroid_lat, centroid_lng = _compute_centroid(points)
    avg_accuracy = mean(p.accuracy_m for p in points)
    
    return DwellCluster(
        centroid_lat=centroid_lat,
        centroid_lng=centroid_lng,
        first_point_at=first_at,
        last_point_at=last_at,
        point_count=len(points),
        avg_accuracy_m=avg_accuracy,
    )


def check_existing_location_nearby(
    db: Session,
    workday_id: uuid.UUID,
    lat: float,
    lng: float,
    around_time: datetime,
) -> SavedLocation | None:
    """
    Check if there's an existing saved location within DEDUPE_RADIUS_M
    and DEDUPE_WINDOW_MINUTES of the given position.
    
    Returns the existing location if found, None otherwise.
    """
    window_start = around_time - timedelta(minutes=DEDUPE_WINDOW_MINUTES)
    window_end = around_time + timedelta(minutes=DEDUPE_WINDOW_MINUTES)
    
    candidates = (
        db.query(SavedLocation)
        .filter(
            SavedLocation.workday_id == workday_id,
            SavedLocation.arrived_at >= window_start,
            SavedLocation.arrived_at <= window_end,
        )
        .all()
    )
    
    for loc in candidates:
        if is_within_radius(loc.lat, loc.lng, lat, lng, DEDUPE_RADIUS_M):
            return loc
    
    return None


def get_next_location_seq(db: Session, workday_id: uuid.UUID) -> int:
    """Get the next sequence number for a saved location."""
    max_seq = (
        db.query(SavedLocation.seq)
        .filter(SavedLocation.workday_id == workday_id)
        .order_by(SavedLocation.seq.desc())
        .first()
    )
    return (max_seq[0] + 1) if max_seq else 1


def process_dwell_detection(
    db: Session,
    workday: Workday,
    dwell_minutes: int,
    max_speed_mps: float,
) -> list[SavedLocation]:
    """
    Process position points for a workday and create auto-dwell saved locations.
    
    Returns list of newly created saved locations.
    """
    from app.services.geocoder import reverse_geocode_sync
    
    points = (
        db.query(PositionPoint)
        .filter(
            PositionPoint.workday_id == workday.id,
            PositionPoint.processed == False,
        )
        .order_by(PositionPoint.recorded_at)
        .all()
    )
    
    if not points:
        return []
    
    clusters = find_dwell_clusters(points, dwell_minutes, max_speed_mps)
    
    new_locations: list[SavedLocation] = []
    
    for cluster in clusters:
        existing = check_existing_location_nearby(
            db,
            workday.id,
            cluster.centroid_lat,
            cluster.centroid_lng,
            cluster.first_point_at,
        )
        
        if existing:
            if cluster.last_point_at > existing.last_seen_at:
                existing.last_seen_at = cluster.last_point_at
            continue
        
        address = reverse_geocode_sync(cluster.centroid_lat, cluster.centroid_lng)
        
        location = SavedLocation(
            workday_id=workday.id,
            seq=get_next_location_seq(db, workday.id),
            arrived_at=cluster.first_point_at,
            last_seen_at=cluster.last_point_at,
            lat=cluster.centroid_lat,
            lng=cluster.centroid_lng,
            accuracy_m=cluster.avg_accuracy_m,
            address=address,
            source=SavedLocationSource.auto_dwell,
        )
        db.add(location)
        new_locations.append(location)
    
    for point in points:
        point.processed = True
    
    db.flush()
    return new_locations

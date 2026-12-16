"""Tests for save-location endpoint and speed filtering."""

import pytest
from unittest.mock import patch, AsyncMock


class TestSaveLocation:
    """Tests for POST /v1/stops/save-location"""

    def test_save_location_success(self, client, auth_headers, db, test_user):
        """Successful save location."""
        # Start a stop first to create a workday
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "123 Main St"
            client.post(
                "/v1/stops/start",
                json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10},
                headers=auth_headers,
            )

        # Save a location
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "456 Oak Ave"
            response = client.post(
                "/v1/stops/save-location",
                json={"lat": 40.72, "lng": -74.01, "accuracy_m": 15, "speed_mps": 5.0},
                headers=auth_headers,
            )

        assert response.status_code == 201
        data = response.json()
        assert data["message"] == "Location saved"
        assert data["location"]["address"] == "456 Oak Ave"
        assert data["location"]["source"] == "manual"

    def test_save_location_no_workday(self, client, auth_headers):
        """Save location fails without an active workday."""
        response = client.post(
            "/v1/stops/save-location",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10},
            headers=auth_headers,
        )
        assert response.status_code == 404
        assert "No active workday" in response.json()["detail"]

    def test_save_location_blocked_at_25_mph(self, client, auth_headers, db, test_user):
        """Save blocked at exactly 25 mph (threshold)."""
        # Start a workday
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "123 Main St"
            client.post(
                "/v1/stops/start",
                json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10},
                headers=auth_headers,
            )

        # 25 mph = 11.176 m/s
        response = client.post(
            "/v1/stops/save-location",
            json={"lat": 40.72, "lng": -74.01, "accuracy_m": 15, "speed_mps": 11.176},
            headers=auth_headers,
        )
        assert response.status_code == 422
        detail = response.json()["detail"]
        assert detail["code"] == "moving_too_fast"
        assert detail["speed_mph"] == 25.0
        assert detail["threshold_mph"] == 25.0

    def test_save_location_allowed_at_24_mph(self, client, auth_headers, db, test_user):
        """Save allowed at 24 mph (below threshold)."""
        # Start a workday
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "123 Main St"
            client.post(
                "/v1/stops/start",
                json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10},
                headers=auth_headers,
            )

        # 24 mph = 10.729 m/s
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "456 Oak Ave"
            response = client.post(
                "/v1/stops/save-location",
                json={"lat": 40.72, "lng": -74.01, "accuracy_m": 15, "speed_mps": 10.729},
                headers=auth_headers,
            )
        assert response.status_code == 201

    def test_save_location_dedupe_within_100m_10min(self, client, auth_headers, db, test_user):
        """Duplicate location within 100m/10min returns existing location."""
        # Start a workday
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "123 Main St"
            client.post(
                "/v1/stops/start",
                json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10},
                headers=auth_headers,
            )

        # Save first location
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "456 Oak Ave"
            response1 = client.post(
                "/v1/stops/save-location",
                json={"lat": 40.72, "lng": -74.01, "accuracy_m": 15, "speed_mps": 5.0},
                headers=auth_headers,
            )
        assert response1.status_code == 201
        first_id = response1.json()["location"]["id"]

        # Try to save very close location (~50m away)
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "456 Oak Ave"
            response2 = client.post(
                "/v1/stops/save-location",
                json={"lat": 40.7201, "lng": -74.0101, "accuracy_m": 15, "speed_mps": 5.0},
                headers=auth_headers,
            )
        assert response2.status_code == 201
        assert response2.json()["message"] == "Location already saved nearby"
        assert response2.json()["location"]["id"] == first_id

    def test_save_location_different_location_not_deduped(self, client, auth_headers, db, test_user):
        """Location >100m away is not deduped."""
        # Start a workday
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "123 Main St"
            client.post(
                "/v1/stops/start",
                json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10},
                headers=auth_headers,
            )

        # Save first location
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "456 Oak Ave"
            response1 = client.post(
                "/v1/stops/save-location",
                json={"lat": 40.72, "lng": -74.01, "accuracy_m": 15, "speed_mps": 5.0},
                headers=auth_headers,
            )
        first_id = response1.json()["location"]["id"]

        # Save location ~500m away
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "789 Pine St"
            response2 = client.post(
                "/v1/stops/save-location",
                json={"lat": 40.725, "lng": -74.015, "accuracy_m": 15, "speed_mps": 5.0},
                headers=auth_headers,
            )
        assert response2.status_code == 201
        assert response2.json()["message"] == "Location saved"
        assert response2.json()["location"]["id"] != first_id


class TestTodayWithSavedLocations:
    """Tests for saved locations in today's workday."""

    def test_today_includes_saved_locations(self, client, auth_headers, db, test_user):
        """Today's workday includes saved locations with source badges."""
        # Start a stop (creates workday and stop_start saved location)
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "123 Main St"
            client.post(
                "/v1/stops/start",
                json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10},
                headers=auth_headers,
            )

        # Save a manual location
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "456 Oak Ave"
            client.post(
                "/v1/stops/save-location",
                json={"lat": 40.72, "lng": -74.01, "accuracy_m": 15, "speed_mps": 5.0},
                headers=auth_headers,
            )

        # Get today
        response = client.get("/v1/days/today", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        
        assert "saved_locations" in data
        assert len(data["saved_locations"]) >= 1
        
        # Check manual location has correct source
        manual_locs = [loc for loc in data["saved_locations"] if loc["source"] == "manual"]
        assert len(manual_locs) == 1
        assert manual_locs[0]["address"] == "456 Oak Ave"

    def test_today_includes_drove_via(self, client, auth_headers, db, test_user):
        """Today's workday includes legs with drove_via arrays."""
        with patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "123 Main St"
            client.post(
                "/v1/stops/start",
                json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10},
                headers=auth_headers,
            )

        response = client.get("/v1/days/today", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        
        # Legs should have drove_via arrays (even if empty)
        for leg in data.get("legs", []):
            assert "drove_via" in leg
            assert isinstance(leg["drove_via"], list)

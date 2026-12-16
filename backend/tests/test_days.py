import pytest
from unittest.mock import patch, AsyncMock
from decimal import Decimal

from app.models import LegMethod


class TestGetToday:
    def test_get_today_no_workday(self, client, auth_headers):
        response = client.get("/v1/days/today", headers=auth_headers)
        assert response.status_code == 200
        assert response.json() is None

    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_get_today_with_stops(self, mock_geocode, client, auth_headers):
        mock_geocode.return_value = "123 Main St"

        start_response = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        assert start_response.status_code == 201

        response = client.get("/v1/days/today", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data is not None
        assert len(data["stops"]) == 1
        assert data["active_stop"] is not None
        assert data["active_stop"]["address"] == "123 Main St"

    @patch("app.routers.stops.get_driving_distance", new_callable=AsyncMock)
    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_get_today_totals(self, mock_geocode, mock_routing, client, auth_headers):
        mock_geocode.return_value = "Test Address"
        mock_routing.return_value = (Decimal("5.00"), LegMethod.routing)

        import time

        start1 = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        stop_id1 = start1.json()["id"]
        time.sleep(0.1)
        client.post(f"/v1/stops/{stop_id1}/stop", headers=auth_headers)

        start2 = client.post(
            "/v1/stops/start",
            json={"lat": 40.7580, "lng": -73.9855, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        stop_id2 = start2.json()["id"]
        time.sleep(0.1)
        client.post(f"/v1/stops/{stop_id2}/stop", headers=auth_headers)

        response = client.get("/v1/days/today", headers=auth_headers)
        data = response.json()
        assert len(data["stops"]) == 2
        assert len(data["legs"]) == 1
        assert Decimal(data["total_miles"]) == Decimal("5.00")
        assert data["active_stop"] is None

    def test_get_today_unauthenticated(self, client):
        response = client.get("/v1/days/today")
        assert response.status_code == 401


class TestOwnershipIsolation:
    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_user_cannot_see_others_workday(
        self, mock_geocode, client, auth_headers, auth_headers_b
    ):
        mock_geocode.return_value = "123 Main St"

        client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )

        response = client.get("/v1/days/today", headers=auth_headers_b)
        assert response.status_code == 200
        assert response.json() is None

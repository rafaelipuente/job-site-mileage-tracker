import pytest
from unittest.mock import patch, AsyncMock
from decimal import Decimal

from app.models import LegMethod


class TestStartStop:
    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_start_stop_success(self, mock_geocode, client, auth_headers):
        mock_geocode.return_value = "123 Main St, Test City"

        response = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["lat"] == 40.7128
        assert data["lng"] == -74.0060
        assert data["address"] == "123 Main St, Test City"
        assert data["seq"] == 1
        assert data["left_at"] is None

    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_start_stop_double_start_rejected(self, mock_geocode, client, auth_headers):
        mock_geocode.return_value = "123 Main St"

        response1 = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        assert response1.status_code == 201

        response2 = client.post(
            "/v1/stops/start",
            json={"lat": 40.7129, "lng": -74.0061, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        assert response2.status_code == 409
        assert "already active" in response2.json()["detail"]

    def test_start_stop_invalid_lat(self, client, auth_headers):
        response = client.post(
            "/v1/stops/start",
            json={"lat": 100.0, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        assert response.status_code == 422

    def test_start_stop_invalid_lng(self, client, auth_headers):
        response = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -200.0, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        assert response.status_code == 422

    def test_start_stop_unauthenticated(self, client):
        response = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
        )
        assert response.status_code == 401

    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_geocoder_failure_uses_coordinates(self, mock_geocode, client, auth_headers):
        mock_geocode.return_value = "40.712800,-74.006000"

        response = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        assert response.status_code == 201
        assert "40.712800" in response.json()["address"]


class TestStopStop:
    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_stop_stop_success(self, mock_geocode, client, auth_headers):
        mock_geocode.return_value = "123 Main St"

        start_response = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        assert start_response.status_code == 201
        stop_id = start_response.json()["id"]

        stop_response = client.post(f"/v1/stops/{stop_id}/stop", headers=auth_headers)
        assert stop_response.status_code == 200
        assert stop_response.json()["left_at"] is not None

    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_stop_already_stopped(self, mock_geocode, client, auth_headers):
        mock_geocode.return_value = "123 Main St"

        start_response = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        stop_id = start_response.json()["id"]

        client.post(f"/v1/stops/{stop_id}/stop", headers=auth_headers)

        second_stop = client.post(f"/v1/stops/{stop_id}/stop", headers=auth_headers)
        assert second_stop.status_code == 409
        assert "already been ended" in second_stop.json()["detail"]

    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_stop_keeps_client_leave_time(self, mock_geocode, client, auth_headers):
        mock_geocode.return_value = "123 Main St"
        from datetime import datetime, timedelta, timezone

        arrived = datetime.now(timezone.utc) - timedelta(hours=2)
        left = arrived + timedelta(minutes=40)
        start_response = client.post(
            "/v1/stops/start",
            json={
                "lat": 40.7128,
                "lng": -74.0060,
                "accuracy_m": 10.0,
                "arrived_at": arrived.isoformat(),
                "local_date": arrived.date().isoformat(),
            },
            headers=auth_headers,
        )
        assert start_response.status_code == 201
        stop_id = start_response.json()["id"]
        arrived_back = datetime.fromisoformat(start_response.json()["arrived_at"])
        if arrived_back.tzinfo is None:
            arrived_back = arrived_back.replace(tzinfo=timezone.utc)
        assert abs((arrived_back - arrived).total_seconds()) < 2

        stop_response = client.post(
            f"/v1/stops/{stop_id}/stop",
            params={"left_at": left.isoformat()},
            headers=auth_headers,
        )
        assert stop_response.status_code == 200
        left_back = datetime.fromisoformat(stop_response.json()["left_at"])
        if left_back.tzinfo is None:
            left_back = left_back.replace(tzinfo=timezone.utc)
        assert abs((left_back - left).total_seconds()) < 2

    def test_stop_not_found(self, client, auth_headers):
        import uuid
        response = client.post(f"/v1/stops/{uuid.uuid4()}/stop", headers=auth_headers)
        assert response.status_code == 404


class TestOwnershipIsolation:
    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_user_cannot_stop_others_stop(
        self, mock_geocode, client, auth_headers, auth_headers_b
    ):
        mock_geocode.return_value = "123 Main St"

        start_response = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        stop_id = start_response.json()["id"]

        stop_response = client.post(f"/v1/stops/{stop_id}/stop", headers=auth_headers_b)
        assert stop_response.status_code == 404


class TestLegCreation:
    @patch("app.routers.stops.get_driving_distance", new_callable=AsyncMock)
    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_leg_created_between_stops(
        self, mock_geocode, mock_routing, client, auth_headers
    ):
        mock_geocode.return_value = "Test Address"
        mock_routing.return_value = (Decimal("5.50"), LegMethod.routing)

        start1 = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        stop_id1 = start1.json()["id"]
        client.post(f"/v1/stops/{stop_id1}/stop", headers=auth_headers)

        start2 = client.post(
            "/v1/stops/start",
            json={"lat": 40.7580, "lng": -73.9855, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        assert start2.status_code == 201

        today = client.get("/v1/days/today", headers=auth_headers)
        assert today.status_code == 200
        data = today.json()
        assert len(data["legs"]) == 1
        assert Decimal(data["legs"][0]["miles"]) == Decimal("5.50")
        assert data["legs"][0]["method"] == "routing"

    @patch("app.routers.stops.get_driving_distance", new_callable=AsyncMock)
    @patch("app.routers.stops.reverse_geocode", new_callable=AsyncMock)
    def test_leg_haversine_fallback(
        self, mock_geocode, mock_routing, client, auth_headers
    ):
        mock_geocode.return_value = "Test Address"
        mock_routing.return_value = (Decimal("6.00"), LegMethod.haversine)

        start1 = client.post(
            "/v1/stops/start",
            json={"lat": 40.7128, "lng": -74.0060, "accuracy_m": 10.0},
            headers=auth_headers,
        )
        stop_id1 = start1.json()["id"]
        client.post(f"/v1/stops/{stop_id1}/stop", headers=auth_headers)

        client.post(
            "/v1/stops/start",
            json={"lat": 40.7580, "lng": -73.9855, "accuracy_m": 10.0},
            headers=auth_headers,
        )

        today = client.get("/v1/days/today", headers=auth_headers)
        data = today.json()
        assert data["legs"][0]["method"] == "haversine"

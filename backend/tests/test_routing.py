import pytest
from decimal import Decimal
from unittest.mock import patch, AsyncMock

from app.services.routing import haversine_miles, get_driving_distance
from app.models import LegMethod


class TestHaversine:
    def test_haversine_same_point(self):
        result = haversine_miles(40.7128, -74.0060, 40.7128, -74.0060)
        assert result == Decimal("0.00")

    def test_haversine_known_distance(self):
        result = haversine_miles(40.7128, -74.0060, 40.7580, -73.9855)
        assert Decimal("3.0") < result < Decimal("4.0")

    def test_haversine_long_distance(self):
        result = haversine_miles(40.7128, -74.0060, 34.0522, -118.2437)
        assert Decimal("2400") < result < Decimal("2500")


class TestGetDrivingDistance:
    @pytest.mark.asyncio
    @patch("app.services.routing._osrm_distance", new_callable=AsyncMock)
    async def test_uses_osrm_when_available(self, mock_osrm):
        mock_osrm.return_value = Decimal("5.50")

        miles, method = await get_driving_distance(40.7128, -74.0060, 40.7580, -73.9855)

        assert miles == Decimal("5.50")
        assert method == LegMethod.routing

    @pytest.mark.asyncio
    @patch("app.services.routing._osrm_distance", new_callable=AsyncMock)
    async def test_falls_back_to_haversine(self, mock_osrm):
        mock_osrm.return_value = None

        miles, method = await get_driving_distance(40.7128, -74.0060, 40.7580, -73.9855)

        assert method == LegMethod.haversine
        haversine = haversine_miles(40.7128, -74.0060, 40.7580, -73.9855)
        expected = Decimal(str(round(float(haversine) * 1.2, 2)))
        assert miles == expected

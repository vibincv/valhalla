"""Tests for gantry_detector service."""
import pytest
from unittest.mock import Mock
from shapely.geometry import LineString, Point
from src.services.gantry_detector import GantryDetector
from src.models import TollGantry


# ── Test Fixtures ─────────────────────────────────────────────────────────────


@pytest.fixture
def mock_db():
    """Mock database session."""
    return Mock()


@pytest.fixture
def detector(mock_db):
    """GantryDetector instance with mocked DB."""
    return GantryDetector(mock_db)


def make_gantry(zone_id: str, name: str, lat: float, lng: float) -> TollGantry:
    """Helper to create TollGantry test fixtures."""
    return TollGantry(
        zone_id=zone_id,
        gantry_name=name,
        latitude=lat,
        longitude=lng,
        is_active=True,
    )


# ── Tests ─────────────────────────────────────────────────────────────────────


class TestDecodePolyline:
    def test_basic_decode(self, detector):
        # Simple 2-point polyline (Singapore coordinates)
        encoded = "oqksFw`|cBgC?"
        result = detector.decode_polyline(encoded)

        assert isinstance(result, list)
        assert len(result) >= 1
        for coord in result:
            assert len(coord) == 2
            lat, lng = coord
            assert 1.0 < lat < 2.0  # Singapore latitude range
            assert 103.0 < lng < 105.0  # Singapore longitude range

    def test_invalid_polyline_raises(self, detector):
        with pytest.raises(ValueError, match="Failed to decode polyline"):
            detector.decode_polyline("invalid!!!")

    def test_empty_polyline(self, detector):
        result = detector.decode_polyline("")
        assert result == []


class TestCreateRouteLinestring:
    def test_basic_linestring(self, detector):
        coords = [(1.30, 103.80), (1.31, 103.81), (1.32, 103.82)]
        line = detector.create_route_linestring(coords)

        assert isinstance(line, LineString)
        assert len(line.coords) == 3

    def test_coordinate_swap_lat_lng_to_lng_lat(self, detector):
        # Input: (lat, lng) tuples
        coords = [(1.30, 103.80), (1.31, 103.81)]
        line = detector.create_route_linestring(coords)

        # Shapely uses (x, y) = (lng, lat) order
        assert line.coords[0] == (103.80, 1.30)
        assert line.coords[1] == (103.81, 1.31)

    def test_single_point_invalid(self, detector):
        # LineString requires at least 2 points
        coords = [(1.30, 103.80)]
        with pytest.raises(Exception):  # Shapely will raise ValueError
            detector.create_route_linestring(coords)


class TestIsGantryOnRoute:
    def test_gantry_on_route(self, detector):
        # Create route from (1.30, 103.80) to (1.31, 103.81)
        coords = [(1.30, 103.80), (1.31, 103.81)]
        route_line = detector.create_route_linestring(coords)

        # Gantry at midpoint of route
        gantry = make_gantry("Z001", "Midpoint Gantry", 1.305, 103.805)

        result = detector.is_gantry_on_route(gantry, route_line, tolerance_meters=50)
        assert result is True

    def test_gantry_far_from_route(self, detector):
        # Create route from (1.30, 103.80) to (1.31, 103.81)
        coords = [(1.30, 103.80), (1.31, 103.81)]
        route_line = detector.create_route_linestring(coords)

        # Gantry far away from route
        gantry = make_gantry("Z002", "Far Gantry", 1.40, 103.90)

        result = detector.is_gantry_on_route(gantry, route_line, tolerance_meters=50)
        assert result is False

    def test_gantry_near_start_point(self, detector):
        coords = [(1.30, 103.80), (1.31, 103.81)]
        route_line = detector.create_route_linestring(coords)

        # Gantry very close to start point
        gantry = make_gantry("Z003", "Start Gantry", 1.30, 103.80)

        result = detector.is_gantry_on_route(gantry, route_line, tolerance_meters=15)
        assert result is True


class TestGetGantryPositionOnRoute:
    def test_gantry_at_start(self, detector):
        coords = [(1.30, 103.80), (1.31, 103.81)]
        route_line = detector.create_route_linestring(coords)

        gantry = make_gantry("Z001", "Start Gantry", 1.30, 103.80)
        position = detector.get_gantry_position_on_route(gantry, route_line)

        assert position >= 0.0
        assert position < 0.1  # Should be very close to 0.0 (start)

    def test_gantry_at_end(self, detector):
        coords = [(1.30, 103.80), (1.31, 103.81)]
        route_line = detector.create_route_linestring(coords)

        gantry = make_gantry("Z002", "End Gantry", 1.31, 103.81)
        position = detector.get_gantry_position_on_route(gantry, route_line)

        assert position > 0.9  # Should be very close to 1.0 (end)
        assert position <= 1.0

    def test_gantry_at_midpoint(self, detector):
        coords = [(1.30, 103.80), (1.31, 103.81)]
        route_line = detector.create_route_linestring(coords)

        # Gantry at approximate midpoint
        gantry = make_gantry("Z003", "Mid Gantry", 1.305, 103.805)
        position = detector.get_gantry_position_on_route(gantry, route_line)

        # Should be around 0.5 (middle of route)
        assert 0.3 < position < 0.7

    def test_zero_length_route(self, detector):
        # Single point (degenerate case)
        coords = [(1.30, 103.80), (1.30, 103.80)]
        route_line = detector.create_route_linestring(coords)

        gantry = make_gantry("Z004", "Test Gantry", 1.30, 103.80)
        position = detector.get_gantry_position_on_route(gantry, route_line)

        assert position == 0.0  # Zero-length route should return 0.0


class TestDetectGantriesSimple:
    def test_returns_list_of_gantries(self, detector):
        # Mock the detect_gantries method
        g1 = make_gantry("Z001", "Gantry 1", 1.30, 103.80)
        g2 = make_gantry("Z002", "Gantry 2", 1.31, 103.81)
        detector.detect_gantries = Mock(return_value=[(g1, 0.2), (g2, 0.8)])

        result = detector.detect_gantries_simple("encoded_polyline")

        assert len(result) == 2
        assert result[0].zone_id == "Z001"
        assert result[1].zone_id == "Z002"

    def test_empty_route_returns_empty_list(self, detector):
        detector.detect_gantries = Mock(return_value=[])
        result = detector.detect_gantries_simple("encoded_polyline")
        assert result == []
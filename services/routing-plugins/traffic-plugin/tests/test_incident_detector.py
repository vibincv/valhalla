"""Tests for incident_detector service."""
import pytest
from src.services.incident_detector import decode_polyline, haversine_distance, min_distance_to_route


class TestDecodePolyline:
    def test_empty_string(self):
        result = decode_polyline("")
        assert result == []

    def test_returns_list_of_tuples(self):
        # Simple 2-point polyline (Marina Bay → City Hall, Singapore)
        encoded = "oqksFw`|cBgC?"
        result = decode_polyline(encoded)
        assert isinstance(result, list)
        assert len(result) >= 1
        for coord in result:
            assert len(coord) == 2

    def test_coordinates_in_singapore(self):
        encoded = "oqksFw`|cBgC?"
        result = decode_polyline(encoded)
        for lat, lon in result:
            assert 1.0 < lat < 2.0
            assert 103.0 < lon < 105.0

    def test_multiple_points(self):
        # Polyline encoding of 3 Singapore points
        encoded = "oqksFw`|cBgC?iA?{@?"
        result = decode_polyline(encoded)
        assert len(result) >= 2


class TestHaversineDistance:
    def test_same_point_zero(self):
        assert haversine_distance(1.35, 103.82, 1.35, 103.82) == 0.0

    def test_close_points_small_distance(self):
        dist = haversine_distance(1.35, 103.82, 1.351, 103.821)
        assert 0 < dist < 300  # ~150m

    def test_far_points_large_distance(self):
        # Singapore to KL (~350km)
        dist = haversine_distance(1.35, 103.82, 3.14, 101.69)
        assert dist > 300000  # > 300km in meters


class TestMinDistanceToRoute:
    def test_incident_on_route_point(self):
        route = [(1.35, 103.82), (1.36, 103.83), (1.37, 103.84)]
        dist = min_distance_to_route(1.35, 103.82, route)
        assert dist == 0.0

    def test_incident_far_from_route(self):
        route = [(1.35, 103.82), (1.36, 103.83)]
        dist = min_distance_to_route(1.50, 104.00, route)
        assert dist > 15000  # > 15km

    def test_single_point_route(self):
        route = [(1.35, 103.82)]
        dist = min_distance_to_route(1.35, 103.82, route)
        assert dist == 0.0
"""Tests for speed_analyzer service."""
import pytest
from src.services.speed_analyzer import (
    calculate_speed_factor,
    calculate_traffic_summary,
    _determine_overall_congestion,
    haversine_distance,
    is_near_segment,
)
from src.enums import CongestionLevel


MOCK_BAND = {
    "LinkID": "100",
    "RoadName": "Pan Island Expressway",
    "RoadCategory": "A",
    "SpeedBand": 2,
    "MinimumSpeed": 60.0,
    "MaximumSpeed": 90.0,
    "StartLat": 1.35,
    "StartLon": 103.82,
    "EndLat": 1.36,
    "EndLon": 103.83,
}


class TestCalculateSpeedFactor:
    def test_band_1_2_is_low(self):
        for band_num in [1, 2]:
            result = calculate_speed_factor({**MOCK_BAND, "SpeedBand": band_num})
            assert result.factor == 1.0
            assert result.congestion_level == CongestionLevel.LOW

    def test_band_3_4_is_medium(self):
        for band_num in [3, 4]:
            result = calculate_speed_factor({**MOCK_BAND, "SpeedBand": band_num})
            assert result.factor == 0.75
            assert result.congestion_level == CongestionLevel.MEDIUM

    def test_band_5_6_is_high(self):
        for band_num in [5, 6]:
            result = calculate_speed_factor({**MOCK_BAND, "SpeedBand": band_num})
            assert result.factor == 0.45
            assert result.congestion_level == CongestionLevel.HIGH

    def test_band_7_8_is_severe(self):
        for band_num in [7, 8]:
            result = calculate_speed_factor({**MOCK_BAND, "SpeedBand": band_num})
            assert result.factor == 0.15
            assert result.congestion_level == CongestionLevel.SEVERE

    def test_expressway_free_flow_speed_90(self):
        result = calculate_speed_factor({**MOCK_BAND, "RoadCategory": "A"})
        assert result.free_flow_speed == 90

    def test_local_road_free_flow_speed_40(self):
        result = calculate_speed_factor({**MOCK_BAND, "RoadCategory": "E"})
        assert result.free_flow_speed == 40

    def test_road_name_preserved(self):
        result = calculate_speed_factor(MOCK_BAND)
        assert result.road_name == "Pan Island Expressway"

    def test_link_id_preserved(self):
        result = calculate_speed_factor(MOCK_BAND)
        assert result.link_id == "100"


class TestDetermineOverallCongestion:
    def test_severe_over_20_percent(self):
        counts = {"low": 50, "medium": 20, "high": 9, "severe": 21}
        assert _determine_overall_congestion(counts, 100) == "severe"

    def test_high_over_30_percent(self):
        counts = {"low": 50, "medium": 10, "high": 35, "severe": 5}
        assert _determine_overall_congestion(counts, 100) == "high"

    def test_medium_over_40_percent(self):
        counts = {"low": 40, "medium": 45, "high": 10, "severe": 5}
        assert _determine_overall_congestion(counts, 100) == "medium"

    def test_low_traffic(self):
        counts = {"low": 90, "medium": 5, "high": 3, "severe": 2}
        assert _determine_overall_congestion(counts, 100) == "low"

    def test_zero_total_returns_unknown(self):
        assert _determine_overall_congestion({}, 0) == "unknown"


class TestCalculateTrafficSummary:
    def test_empty_returns_no_data(self):
        result = calculate_traffic_summary([])
        assert result["status"] == "no_data"
        assert result["total_roads"] == 0

    def test_returns_correct_total(self):
        bands = [{**MOCK_BAND, "LinkID": str(i)} for i in range(5)]
        result = calculate_traffic_summary(bands)
        assert result["total_roads"] == 5
        assert result["status"] == "ok"

    def test_average_speed_calculated(self):
        band = {**MOCK_BAND, "MaximumSpeed": 80.0}
        result = calculate_traffic_summary([band])
        assert result["average_speed"] == 80.0


class TestHaversineDistance:
    def test_same_point_is_zero(self):
        assert haversine_distance(1.3521, 103.8198, 1.3521, 103.8198) == 0.0

    def test_known_singapore_distance(self):
        # Approx 1.3 km between two close Singapore points
        dist = haversine_distance(1.3521, 103.8198, 1.3600, 103.8300)
        assert 1000 < dist < 1600

    def test_returns_meters(self):
        # Distance should be in meters (not km or degrees)
        dist = haversine_distance(1.35, 103.82, 1.36, 103.83)
        assert dist > 100  # definitely more than 100 meters


class TestIsNearSegment:
    def test_near_start_point(self):
        result = is_near_segment(1.35, 103.82, 1.35, 103.82, 1.36, 103.83, threshold_m=50)
        assert result is True

    def test_near_end_point(self):
        result = is_near_segment(1.36, 103.83, 1.35, 103.82, 1.36, 103.83, threshold_m=50)
        assert result is True

    def test_far_from_segment(self):
        result = is_near_segment(1.40, 103.90, 1.35, 103.82, 1.36, 103.83, threshold_m=50)
        assert result is False

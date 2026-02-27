"""Tests for travel_times analyzer."""
import pytest
from src.plugins.travel_times.analyzer import (
    get_segments_for_expressway,
    find_congested_segments,
    estimate_delay_for_expressways,
    summarize_expressway_conditions,
    KNOWN_EXPRESSWAYS,
)


SAMPLE_SEGMENTS = [
    {"Name": "PIE", "Direction": 1, "StartPoint": "A", "EndPoint": "B", "FarEndPoint": "Z", "EstTime": 3},
    {"Name": "PIE", "Direction": 1, "StartPoint": "B", "EndPoint": "C", "FarEndPoint": "Z", "EstTime": 7},
    {"Name": "PIE", "Direction": 2, "StartPoint": "X", "EndPoint": "Y", "FarEndPoint": "Z", "EstTime": 2},
    {"Name": "CTE", "Direction": 1, "StartPoint": "P", "EndPoint": "Q", "FarEndPoint": "W", "EstTime": 4},
    {"Name": "CTE", "Direction": 2, "StartPoint": "R", "EndPoint": "S", "FarEndPoint": "W", "EstTime": 1},
]


class TestKnownExpressways:
    def test_all_eight_covered(self):
        assert KNOWN_EXPRESSWAYS == {"AYE", "BKE", "CTE", "ECP", "KJE", "PIE", "SLE", "TPE"}

    def test_derived_from_enum(self):
        # KNOWN_EXPRESSWAYS must be a set of strings
        assert all(isinstance(e, str) for e in KNOWN_EXPRESSWAYS)


class TestGetSegmentsForExpressway:
    def test_filter_by_name(self):
        result = get_segments_for_expressway("PIE", SAMPLE_SEGMENTS)
        assert len(result) == 3
        assert all(s["Name"] == "PIE" for s in result)

    def test_filter_by_name_and_direction(self):
        result = get_segments_for_expressway("PIE", SAMPLE_SEGMENTS, direction=1)
        assert len(result) == 2
        assert all(s["Direction"] == 1 for s in result)

    def test_case_insensitive(self):
        result = get_segments_for_expressway("pie", SAMPLE_SEGMENTS)
        assert len(result) == 3

    def test_unknown_expressway_empty(self):
        result = get_segments_for_expressway("UNKNOWN", SAMPLE_SEGMENTS)
        assert result == []

    def test_empty_data(self):
        result = get_segments_for_expressway("PIE", [])
        assert result == []

    def test_direction_2(self):
        result = get_segments_for_expressway("PIE", SAMPLE_SEGMENTS, direction=2)
        assert len(result) == 1
        assert result[0]["Direction"] == 2


class TestFindCongestedSegments:
    def test_threshold_5_finds_one(self):
        result = find_congested_segments(SAMPLE_SEGMENTS, threshold_minutes=5)
        assert len(result) == 1
        assert result[0]["EstTime"] == 7

    def test_threshold_3_finds_three(self):
        result = find_congested_segments(SAMPLE_SEGMENTS, threshold_minutes=3)
        assert len(result) == 3

    def test_sorted_descending(self):
        result = find_congested_segments(SAMPLE_SEGMENTS, threshold_minutes=1)
        times = [s["EstTime"] for s in result]
        assert times == sorted(times, reverse=True)

    def test_empty_input(self):
        assert find_congested_segments([], threshold_minutes=5) == []

    def test_high_threshold_no_results(self):
        result = find_congested_segments(SAMPLE_SEGMENTS, threshold_minutes=100)
        assert result == []


class TestEstimateDelayForExpressways:
    def test_single_expressway(self):
        result = estimate_delay_for_expressways(
            [{"name": "PIE", "direction": 1}], SAMPLE_SEGMENTS
        )
        assert result["total_est_minutes"] == 10  # 3 + 7
        assert result["segments_found"] == 2
        assert result["segments_not_found"] == []

    def test_multiple_expressways(self):
        result = estimate_delay_for_expressways(
            [{"name": "PIE", "direction": 1}, {"name": "CTE", "direction": 2}],
            SAMPLE_SEGMENTS,
        )
        assert result["total_est_minutes"] == 11  # 10 + 1
        assert result["segments_found"] == 3

    def test_not_found_recorded(self):
        result = estimate_delay_for_expressways(
            [{"name": "SLE", "direction": 1}], SAMPLE_SEGMENTS
        )
        assert result["segments_found"] == 0
        assert len(result["segments_not_found"]) == 1

    def test_breakdown_structure(self):
        result = estimate_delay_for_expressways(
            [{"name": "PIE", "direction": 1}], SAMPLE_SEGMENTS
        )
        assert len(result["breakdown"]) == 1
        bd = result["breakdown"][0]
        assert bd["name"] == "PIE"
        assert bd["direction"] == 1
        assert bd["segment_count"] == 2
        assert bd["total_minutes"] == 10

    def test_empty_input(self):
        result = estimate_delay_for_expressways([], SAMPLE_SEGMENTS)
        assert result["total_est_minutes"] == 0
        assert result["segments_found"] == 0


class TestSummarizeExpresswayConditions:
    def test_returns_all_expressways(self):
        result = summarize_expressway_conditions(SAMPLE_SEGMENTS)
        assert "PIE" in result["expressways"]
        assert "CTE" in result["expressways"]

    def test_total_segments(self):
        result = summarize_expressway_conditions(SAMPLE_SEGMENTS)
        assert result["total_segments"] == 5

    def test_pie_totals(self):
        result = summarize_expressway_conditions(SAMPLE_SEGMENTS)
        pie = result["expressways"]["PIE"]
        assert pie["total_minutes"] == 12   # 3 + 7 + 2
        assert pie["segment_count"] == 3

    def test_most_congested(self):
        result = summarize_expressway_conditions(SAMPLE_SEGMENTS)
        # PIE total=12 > CTE total=5
        assert result["most_congested"] == "PIE"

    def test_status_field_present(self):
        result = summarize_expressway_conditions(SAMPLE_SEGMENTS)
        for name, data in result["expressways"].items():
            assert "status" in data
            assert data["status"] in ("FREE_FLOW", "SLOW", "CONGESTED")

    def test_empty_input(self):
        result = summarize_expressway_conditions([])
        assert result["expressways"] == {}
        assert result["most_congested"] is None
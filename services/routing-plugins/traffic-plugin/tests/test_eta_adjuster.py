"""Tests for eta_adjuster service."""
import pytest
from src.services.eta_adjuster import calculate_adjustment_factor, adjust_eta
from src.models import NearbyIncident


def make_incident(type_: str, penalty: float, dist: float = 100.0) -> NearbyIncident:
    return NearbyIncident(
        type=type_,
        latitude=1.35,
        longitude=103.82,
        message="Test incident",
        distance_meters=dist,
        eta_penalty=penalty,
    )


class TestCalculateAdjustmentFactor:
    def test_no_incidents_returns_zero(self):
        assert calculate_adjustment_factor([]) == 0.0

    def test_single_incident(self):
        inc = make_incident("Accident", 0.25)
        assert calculate_adjustment_factor([inc]) == 0.25

    def test_same_type_takes_worst_only(self):
        # Two accidents — only worst penalty counts, no stacking
        inc1 = make_incident("Accident", 0.25)
        inc2 = make_incident("Accident", 0.10)
        result = calculate_adjustment_factor([inc1, inc2])
        assert result == 0.25

    def test_different_types_partial_stack(self):
        inc1 = make_incident("Heavy Traffic", 0.30)
        inc2 = make_incident("Accident", 0.25)
        result = calculate_adjustment_factor([inc1, inc2])
        # 0.30 (first/worst) + 0.25 * 0.5 (second, diminishing) = 0.425
        assert abs(result - 0.425) < 0.001

    def test_capped_at_80_percent(self):
        incidents = [make_incident(f"Type{i}", 0.30) for i in range(20)]
        result = calculate_adjustment_factor(incidents)
        assert result <= 0.80

    def test_result_is_rounded(self):
        inc = make_incident("Accident", 0.255555)
        result = calculate_adjustment_factor([inc])
        # Should be rounded to 4 decimal places
        assert result == round(result, 4)


class TestAdjustEta:
    def test_no_incidents_unchanged(self):
        result = adjust_eta(600.0, [])
        assert result["original_duration_seconds"] == 600.0
        assert result["adjusted_duration_seconds"] == 600.0
        assert result["adjustment_factor"] == 0.0

    def test_single_incident_adds_time(self):
        inc = make_incident("Accident", 0.25)
        result = adjust_eta(600.0, [inc])
        assert result["adjusted_duration_seconds"] == 750.0
        assert result["adjustment_factor"] == 0.25

    def test_adjusted_always_gte_original(self):
        inc = make_incident("Roadwork", 0.15)
        result = adjust_eta(1000.0, [inc])
        assert result["adjusted_duration_seconds"] >= result["original_duration_seconds"]

    def test_returns_all_keys(self):
        result = adjust_eta(300.0, [])
        assert "original_duration_seconds" in result
        assert "adjusted_duration_seconds" in result
        assert "adjustment_factor" in result
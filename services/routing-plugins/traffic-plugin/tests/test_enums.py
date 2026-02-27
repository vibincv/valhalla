"""Tests for enums — validate values and coverage."""
from src.enums import IncidentType, RoadCategory, CongestionLevel, ExpresswayCode


class TestIncidentType:
    def test_values(self):
        assert IncidentType.ACCIDENT.value == "Accident"
        assert IncidentType.HEAVY_TRAFFIC.value == "Heavy Traffic"
        assert IncidentType.VEHICLE_BREAKDOWN.value == "Vehicle breakdown"
        assert IncidentType.ROADWORK.value == "Roadwork"
        assert IncidentType.ROAD_WORKS.value == "Road Works"

    def test_str_behaviour(self):
        assert IncidentType.ACCIDENT == "Accident"
        assert str(IncidentType.ACCIDENT) == "Accident"


class TestRoadCategory:
    def test_values(self):
        assert RoadCategory.EXPRESSWAY.value == "A"
        assert RoadCategory.MAJOR_ARTERIAL.value == "B"
        assert RoadCategory.TUNNEL.value == "G"

    def test_all_lta_categories_covered(self):
        values = {e.value for e in RoadCategory}
        assert values == {"A", "B", "C", "D", "E", "F", "G"}


class TestCongestionLevel:
    def test_values(self):
        assert CongestionLevel.LOW.value == "low"
        assert CongestionLevel.MEDIUM.value == "medium"
        assert CongestionLevel.HIGH.value == "high"
        assert CongestionLevel.SEVERE.value == "severe"


class TestExpresswayCode:
    def test_all_eight_expressways(self):
        codes = {e.value for e in ExpresswayCode}
        assert codes == {"AYE", "BKE", "CTE", "ECP", "KJE", "PIE", "SLE", "TPE"}

    def test_count(self):
        assert len(list(ExpresswayCode)) == 8

    def test_lookup_by_value(self):
        assert ExpresswayCode("PIE") == ExpresswayCode.PIE
        assert ExpresswayCode("AYE") == ExpresswayCode.AYE

    def test_invalid_value_raises(self):
        import pytest
        with pytest.raises(ValueError):
            ExpresswayCode("INVALID")
"""Tests for toll_calculator service."""
import pytest
from datetime import datetime, date, time, timedelta
from unittest.mock import Mock, MagicMock
from src.services.toll_calculator import TollCalculator
from src.models import TollGantry, VehicleType


# ── Test Fixtures ─────────────────────────────────────────────────────────────


@pytest.fixture
def mock_db():
    """Mock database session."""
    return Mock()


@pytest.fixture
def calculator(mock_db):
    """TollCalculator instance with mocked dependencies."""
    calc = TollCalculator(mock_db)
    # Mock HolidayChecker to return False by default
    calc.holiday_checker = Mock()
    calc.holiday_checker.is_holiday.return_value = False
    return calc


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


class TestDateToDayOfWeek:
    def test_holiday_returns_zero(self):
        result = TollCalculator._date_to_day_of_week(date(2024, 1, 1), is_holiday=True)
        assert result == 0

    def test_monday_returns_one(self):
        # 2024-01-01 is Monday
        result = TollCalculator._date_to_day_of_week(date(2024, 1, 1), is_holiday=False)
        assert result == 1

    def test_friday_returns_five(self):
        # 2024-01-05 is Friday
        result = TollCalculator._date_to_day_of_week(date(2024, 1, 5), is_holiday=False)
        assert result == 5

    def test_saturday_returns_six(self):
        # 2024-01-06 is Saturday
        result = TollCalculator._date_to_day_of_week(date(2024, 1, 6), is_holiday=False)
        assert result == 6

    def test_sunday_returns_seven(self):
        # 2024-01-07 is Sunday
        result = TollCalculator._date_to_day_of_week(date(2024, 1, 7), is_holiday=False)
        assert result == 7


class TestRoundToSlotKey:
    def test_exact_slot(self):
        assert TollCalculator._round_to_slot_key(time(8, 0)) == "08:00"
        assert TollCalculator._round_to_slot_key(time(12, 30)) == "12:30"

    def test_round_down(self):
        assert TollCalculator._round_to_slot_key(time(8, 23)) == "08:22"
        assert TollCalculator._round_to_slot_key(time(9, 35)) == "09:34"
        assert TollCalculator._round_to_slot_key(time(17, 59)) == "17:58"

    def test_midnight(self):
        assert TollCalculator._round_to_slot_key(time(0, 0)) == "00:00"
        assert TollCalculator._round_to_slot_key(time(0, 1)) == "00:00"

    def test_end_of_day(self):
        assert TollCalculator._round_to_slot_key(time(23, 58)) == "23:58"
        assert TollCalculator._round_to_slot_key(time(23, 59)) == "23:58"


class TestVehicleInt:
    def test_car_returns_one(self):
        assert TollCalculator._vehicle_int("car") == 1
        assert TollCalculator._vehicle_int("Car") == 1
        assert TollCalculator._vehicle_int("CAR") == 1

    def test_taxi_returns_one(self):
        assert TollCalculator._vehicle_int("taxi") == 1

    def test_light_goods_returns_one(self):
        assert TollCalculator._vehicle_int("light_goods") == 1

    def test_motorcycle_returns_two(self):
        assert TollCalculator._vehicle_int("motorcycle") == 2
        assert TollCalculator._vehicle_int("Motorcycle") == 2

    def test_heavy_goods_returns_three(self):
        assert TollCalculator._vehicle_int("heavy_goods") == 3

    def test_bus_returns_three(self):
        assert TollCalculator._vehicle_int("bus") == 3
        assert TollCalculator._vehicle_int("big_bus") == 3

    def test_unknown_defaults_to_one(self):
        assert TollCalculator._vehicle_int("unknown") == 1
        assert TollCalculator._vehicle_int("") == 1

    def test_vehicle_type_enum(self):
        assert TollCalculator._vehicle_int(VehicleType.CAR) == 1
        assert TollCalculator._vehicle_int(VehicleType.MOTORCYCLE) == 2
        assert TollCalculator._vehicle_int(VehicleType.HEAVY_GOODS) == 3


class TestRemoveDuplicateGantries:
    def test_no_duplicates(self, calculator):
        g1 = make_gantry("Z001", "Gantry 1", 1.30, 103.80)
        g2 = make_gantry("Z002", "Gantry 2", 1.31, 103.81)
        time1 = datetime(2024, 1, 1, 8, 0)
        time2 = datetime(2024, 1, 1, 8, 10)

        gantries_with_time = [(g1, time1), (g2, time2)]
        result = calculator.remove_duplicate_gantries(gantries_with_time)

        assert len(result) == 2

    def test_within_threshold_duplicate_removed(self, calculator):
        g1 = make_gantry("Z001", "Gantry 1", 1.30, 103.80)
        g2 = make_gantry("Z001", "Gantry 1", 1.30, 103.80)  # Same zone
        time1 = datetime(2024, 1, 1, 8, 0)
        time2 = datetime(2024, 1, 1, 8, 2)  # 2 minutes later (within threshold)

        gantries_with_time = [(g1, time1), (g2, time2)]
        result = calculator.remove_duplicate_gantries(gantries_with_time)

        # Should keep only the first crossing
        assert len(result) == 1
        assert result[0][1] == time1

    def test_outside_threshold_both_kept(self, calculator):
        g1 = make_gantry("Z001", "Gantry 1", 1.30, 103.80)
        g2 = make_gantry("Z001", "Gantry 1", 1.30, 103.80)  # Same zone
        time1 = datetime(2024, 1, 1, 8, 0)
        time2 = datetime(2024, 1, 1, 8, 20)  # 20 minutes later (outside threshold)

        gantries_with_time = [(g1, time1), (g2, time2)]
        result = calculator.remove_duplicate_gantries(gantries_with_time)

        # Should keep both crossings
        assert len(result) == 2

    def test_empty_list(self, calculator):
        result = calculator.remove_duplicate_gantries([])
        assert result == []


class TestEstimateCrossingTimes:
    def test_no_duration_2min_spacing(self, calculator):
        g1 = make_gantry("Z001", "Gantry 1", 1.30, 103.80)
        g2 = make_gantry("Z002", "Gantry 2", 1.31, 103.81)
        departure = datetime(2024, 1, 1, 8, 0)

        result = calculator.estimate_crossing_times([g1, g2], departure, total_duration_seconds=None)

        assert len(result) == 2
        assert result[0][1] == departure
        assert result[1][1] == departure + timedelta(minutes=2)

    def test_single_gantry_midpoint(self, calculator):
        g1 = make_gantry("Z001", "Gantry 1", 1.30, 103.80)
        departure = datetime(2024, 1, 1, 8, 0)

        result = calculator.estimate_crossing_times([g1], departure, total_duration_seconds=600)

        # Should be at midpoint (5 minutes into 10-minute route)
        assert len(result) == 1
        assert result[0][1] == departure + timedelta(seconds=300)

    def test_multiple_gantries_evenly_spaced(self, calculator):
        g1 = make_gantry("Z001", "Gantry 1", 1.30, 103.80)
        g2 = make_gantry("Z002", "Gantry 2", 1.31, 103.81)
        g3 = make_gantry("Z003", "Gantry 3", 1.32, 103.82)
        departure = datetime(2024, 1, 1, 8, 0)

        # 600 seconds (10 minutes) total, 3 gantries → 200 seconds apart
        result = calculator.estimate_crossing_times([g1, g2, g3], departure, total_duration_seconds=600)

        assert len(result) == 3
        assert result[0][1] == departure
        assert result[1][1] == departure + timedelta(seconds=200)
        assert result[2][1] == departure + timedelta(seconds=400)

    def test_empty_gantries(self, calculator):
        departure = datetime(2024, 1, 1, 8, 0)
        result = calculator.estimate_crossing_times([], departure, total_duration_seconds=600)
        assert result == []


class TestCalculateToll:
    def test_holiday_returns_zero_toll(self, calculator):
        calculator.holiday_checker.is_holiday.return_value = True
        g1 = make_gantry("Z001", "Gantry 1", 1.30, 103.80)
        departure = datetime(2024, 1, 1, 8, 0)

        total, details, is_holiday, calc_id = calculator.calculate_toll(
            [g1], departure, "car", 600
        )

        assert total == 0.0
        assert details == []
        assert is_holiday is True
        assert calc_id  # Should return a valid UUID string

    def test_returns_all_required_fields(self, calculator):
        g1 = make_gantry("Z001", "Gantry 1", 1.30, 103.80)
        departure = datetime(2024, 1, 1, 8, 0)

        # Mock get_toll_rate to return a fixed value
        calculator.get_toll_rate = Mock(return_value=2.50)

        total, details, is_holiday, calc_id = calculator.calculate_toll(
            [g1], departure, "car", 600
        )

        assert isinstance(total, float)
        assert isinstance(details, list)
        assert isinstance(is_holiday, bool)
        assert isinstance(calc_id, str)

    def test_gantry_details_structure(self, calculator):
        g1 = make_gantry("Z001", "Marina Gateway", 1.30, 103.80)
        departure = datetime(2024, 1, 1, 8, 0)

        calculator.get_toll_rate = Mock(return_value=2.50)

        total, details, is_holiday, calc_id = calculator.calculate_toll(
            [g1], departure, "car", 600
        )

        assert len(details) == 1
        detail = details[0]
        assert detail.zone_id == "Z001"
        assert detail.name == "Marina Gateway"
        assert detail.toll == 2.50
        assert detail.location.lat == 1.30
        assert detail.location.lng == 103.80
        assert ":" in detail.crossing_time  # Should be formatted as HH:MM:SS
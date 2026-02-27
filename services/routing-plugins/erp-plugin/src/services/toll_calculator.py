"""
Toll Calculator Service — GraphHopper-style implementation.

Rate lookup:  toll_time_table JSONB (2-minute price slots)
Audit log:    MongoDB  toll_calculations  collection
"""

from datetime import datetime, time, date, timedelta
from typing import List, Tuple, Optional, Dict, Union
from sqlalchemy.orm import Session
import uuid
import hashlib
import logging

from pymongo import MongoClient

from src.models import TollGantry, TollTimeTable, GantryDetail, LegacyLocation, VehicleType
from src.services.holiday_checker import HolidayChecker
from src.config import settings
from src.cache_manager import get_cache_manager
from src.redis_cache import get_redis_cache

logger = logging.getLogger(__name__)


# ── Vehicle-type integer mapping (GraphHopper pattern) ────────────────────────
#   1 = Passenger Cars / Light Goods Vehicles / Taxis
#   2 = Motorcycles
#   3 = Heavy Goods Vehicles / Buses
_VEHICLE_TYPE_INT: Dict[str, int] = {
    "car": 1,
    "taxi": 1,
    "light_goods": 1,
    "motorcycle": 2,
    "heavy_goods": 3,
    "bus": 3,
    "big_bus": 3,
}


class TollCalculator:
    """Calculate toll fees for routes (GraphHopper-style)."""

    def __init__(self, db: Session):
        self.db = db
        self.holiday_checker = HolidayChecker(db)
        self.duplicate_threshold = timedelta(
            minutes=settings.toll_duplicate_threshold_minutes
        )
        self._mongo_col = None  # lazy-init
        self._cache_l1 = get_cache_manager()  # In-memory L1 cache
        self._cache_l2 = get_redis_cache()    # Redis L2 cache (GraphHopper 3-tier)

    # ── MongoDB ───────────────────────────────────────────────────────────────

    def _mongo_collection(self):
        """Return MongoDB collection, creating connection on first call."""
        if self._mongo_col is None:
            try:
                client = MongoClient(
                    host=settings.mongo_host,
                    port=settings.mongo_port,
                    serverSelectionTimeoutMS=2000,
                )
                self._mongo_col = client[settings.mongo_db]["toll_calculations"]
            except Exception as exc:
                logger.warning("MongoDB unavailable: %s", exc)
        return self._mongo_col

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _date_to_day_of_week(check_date: date, is_holiday: bool) -> int:
        """
        Map date to day_of_week integer (GraphHopper pattern).
          0 = Public Holiday
          1 = Monday … 5 = Friday
          6 = Saturday
          7 = Sunday
        """
        if is_holiday:
            return 0
        # Python weekday(): 0=Mon … 6=Sun  →  add 1 for GraphHopper 1-7
        return check_date.weekday() + 1

    @staticmethod
    def _round_to_slot_key(t: time) -> str:
        """
        Round a time to the nearest 2-minute JSONB slot key.
        Examples:  08:23 → "08:22",  09:35 → "09:34",  23:59 → "23:58"
        """
        slot_minute = (t.minute // 2) * 2
        return f"{t.hour:02d}:{slot_minute:02d}"

    @staticmethod
    def _vehicle_int(vehicle_type: Union[str, VehicleType]) -> int:
        """
        Map vehicle type (string or enum) to GraphHopper integer.

        Accepts both string ("car") and VehicleType enum (VehicleType.CAR).
        """
        # Convert VehicleType enum to string value
        if isinstance(vehicle_type, VehicleType):
            vehicle_type = vehicle_type.value
        return _VEHICLE_TYPE_INT.get(vehicle_type.lower(), 1)

    # ── Rate lookup ───────────────────────────────────────────────────────────

    def get_toll_rate(
        self,
        zone_id: str,
        day_of_week: int,
        crossing_time: time,
        vehicle_type_int: int,
    ) -> float:
        """
        Look up toll rate with GraphHopper 3-tier caching.

        Tier 1: In-memory cache (fastest, <0.001ms)
        Tier 2: Redis cache (fast, ~2ms, shared across instances)
        Tier 3: PostgreSQL database (source of truth, ~5ms)

        Cache strategy:
        1. Try L1 (in-memory) → Hit? Return immediately
        2. Try L2 (Redis) → Hit? Cache in L1, return
        3. Query L3 (PostgreSQL) → Cache in L2 & L1, return
        """
        # ── Tier 1: In-Memory Cache (L1) ─────────────────────────────────────
        row = None
        time_table = self._cache_l1.get_time_table(zone_id)

        if time_table:
            # Found in L1 - check if it matches our criteria
            if (time_table.vehicle_type == vehicle_type_int and
                time_table.day_of_week == day_of_week):
                row = time_table
                # L1 cache hit - return immediately
                slot_key = self._round_to_slot_key(crossing_time)
                return float(row.time_prices.get(slot_key, 0.0))

        # ── Tier 2: Redis Cache (L2) ─────────────────────────────────────────
        if row is None and self._cache_l2.is_available():
            redis_data = self._cache_l2.get_time_table(zone_id, vehicle_type_int, day_of_week)
            if redis_data:
                # L2 cache hit - reconstruct TollTimeTable and cache in L1
                from datetime import datetime as dt

                # Reconstruct TollTimeTable object from Redis data
                reconstructed_row = TollTimeTable(
                    zone_id=redis_data.get("zone_id"),
                    vehicle_type=redis_data.get("vehicle_type"),
                    day_of_week=redis_data.get("day_of_week"),
                    time_prices=redis_data.get("time_prices"),
                    effective_from=dt.fromisoformat(redis_data.get("effective_from")).date(),
                )

                # Cache in L1 for next time (completes 3-tier pattern)
                self._cache_l1.cache_time_table(zone_id, reconstructed_row)

                slot_key = self._round_to_slot_key(crossing_time)
                rate = float(redis_data.get("time_prices", {}).get(slot_key, 0.0))
                return rate

        # ── Tier 3: PostgreSQL Database (L3) ─────────────────────────────────
        if row is None:
            row = (
                self.db.query(TollTimeTable)
                .filter(
                    TollTimeTable.zone_id == zone_id,
                    TollTimeTable.vehicle_type == vehicle_type_int,
                    TollTimeTable.day_of_week == day_of_week,
                )
                .order_by(TollTimeTable.effective_from.desc())
                .first()
            )

            # Cache in L2 (Redis) for next time
            if row and self._cache_l2.is_available():
                time_table_data = {
                    "zone_id": row.zone_id,
                    "vehicle_type": row.vehicle_type,
                    "day_of_week": row.day_of_week,
                    "time_prices": row.time_prices,
                    "effective_from": row.effective_from.isoformat()
                }
                self._cache_l2.set_time_table(zone_id, vehicle_type_int, day_of_week, time_table_data, ttl_seconds=3600)

        if not row:
            return 0.0

        slot_key = self._round_to_slot_key(crossing_time)
        return float(row.time_prices.get(slot_key, 0.0))

    # ── Deduplication ─────────────────────────────────────────────────────────

    def remove_duplicate_gantries(
        self,
        gantries_with_time: List[Tuple[TollGantry, datetime]],
    ) -> List[Tuple[TollGantry, datetime]]:
        """Remove gantry crossings in the same zone within duplicate_threshold."""
        if not gantries_with_time:
            return []

        last_crossing: Dict[str, datetime] = {}
        filtered = []

        for gantry, crossing_time in gantries_with_time:
            zone_id = gantry.zone_id
            if zone_id in last_crossing:
                if crossing_time - last_crossing[zone_id] < self.duplicate_threshold:
                    continue
            filtered.append((gantry, crossing_time))
            last_crossing[zone_id] = crossing_time

        return filtered

    # ── Crossing-time estimation ──────────────────────────────────────────────

    def estimate_crossing_times(
        self,
        gantries: List[TollGantry],
        departure_time: datetime,
        total_duration_seconds: Optional[float] = None,
    ) -> List[Tuple[TollGantry, datetime]]:
        """Distribute gantry crossings evenly across the route duration."""
        if not gantries:
            return []

        if total_duration_seconds is None:
            # No duration info — assume 2 minutes between each gantry
            result = []
            current = departure_time
            for g in gantries:
                result.append((g, current))
                current += timedelta(minutes=2)
            return result

        if len(gantries) == 1:
            mid = departure_time + timedelta(seconds=total_duration_seconds / 2)
            return [(gantries[0], mid)]

        increment = total_duration_seconds / len(gantries)
        return [
            (g, departure_time + timedelta(seconds=increment * i))
            for i, g in enumerate(gantries)
        ]

    # ── Main calculation ──────────────────────────────────────────────────────

    def calculate_toll(
        self,
        gantries: List[TollGantry],
        departure_time: Optional[datetime] = None,
        vehicle_type: Union[str, VehicleType] = "car",
        total_duration_seconds: Optional[float] = None,
    ) -> Tuple[float, List[GantryDetail], bool, str]:
        """
        Calculate total toll and per-gantry breakdown.

        Args:
            gantries: List of toll gantries crossed
            departure_time: When the journey starts
            vehicle_type: Vehicle type (string or VehicleType enum)
            total_duration_seconds: Total route duration for time estimation

        Returns:
            (total_toll, gantry_details, is_holiday, calculation_id)
        """
        if departure_time is None:
            departure_time = datetime.now()

        check_date = departure_time.date()
        is_holiday = self.holiday_checker.is_holiday(check_date)

        if is_holiday:
            return 0.0, [], True, str(uuid.uuid4())

        day_of_week = self._date_to_day_of_week(check_date, is_holiday)
        vehicle_type_int = self._vehicle_int(vehicle_type)

        gantries_with_time = self.estimate_crossing_times(
            gantries, departure_time, total_duration_seconds
        )
        gantries_with_time = self.remove_duplicate_gantries(gantries_with_time)

        total_toll = 0.0
        gantry_details: List[GantryDetail] = []

        for gantry, crossing_time in gantries_with_time:
            rate = self.get_toll_rate(
                gantry.zone_id,
                day_of_week,
                crossing_time.time(),
                vehicle_type_int,
            )
            total_toll += rate
            gantry_details.append(
                GantryDetail(
                    zone_id=gantry.zone_id,
                    name=gantry.gantry_name,
                    toll=rate,
                    crossing_time=crossing_time.strftime("%H:%M:%S"),
                    location=LegacyLocation(
                        lat=float(gantry.latitude),
                        lng=float(gantry.longitude),
                    ),
                )
            )

        calculation_id = str(uuid.uuid4())
        return total_toll, gantry_details, is_holiday, calculation_id

    # ── Audit log (MongoDB) ───────────────────────────────────────────────────

    def log_calculation(
        self,
        calculation_id: str,
        polyline: str,
        total_toll: float,
        gantry_count: int,
        vehicle_type: Union[str, VehicleType],
        departure_time: datetime,
        is_holiday: bool,
        gantries_crossed: List[Dict],
    ) -> None:
        """Write toll calculation audit record to MongoDB."""
        # Convert VehicleType enum to string for MongoDB storage
        if isinstance(vehicle_type, VehicleType):
            vehicle_type = vehicle_type.value
        col = self._mongo_collection()
        if col is None:
            logger.warning("MongoDB unavailable — audit log skipped")
            return

        doc = {
            "calculation_id": calculation_id,
            "polyline_hash": hashlib.sha256(polyline.encode()).hexdigest(),
            "total_toll": total_toll,
            "gantry_count": gantry_count,
            "vehicle_type": vehicle_type,
            "departure_time": departure_time.isoformat(),
            "is_holiday": is_holiday,
            "gantries_crossed": gantries_crossed,
            "created_at": datetime.utcnow(),
        }

        try:
            col.insert_one(doc)
        except Exception as exc:
            logger.warning("MongoDB insert failed: %s", exc)

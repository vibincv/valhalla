"""
In-Memory Cache Manager for ERP Plugin
GraphHopper-style 3-tier caching with event-driven refresh
"""
import logging
import threading
from typing import List, Dict, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from src.models import TollGantry, TollTimeTable, TollFreeDate
from src.database import SessionLocal

logger = logging.getLogger(__name__)


class ERPCacheManager:
    """
    In-memory L1 cache for ERP toll data (GraphHopper pattern).

    Provides fast lookups without hitting Redis or PostgreSQL.
    Thread-safe with read-write locks for concurrent access.
    """

    def __init__(self):
        self._lock = threading.RLock()

        # In-memory caches
        self._gantries_by_zone: Dict[str, TollGantry] = {}
        self._gantries_list: List[TollGantry] = []
        self._time_tables: Dict[str, TollTimeTable] = {}
        self._free_dates: List[TollFreeDate] = []
        self._last_refresh: Optional[datetime] = None

        # Initialize on startup
        self.refresh()

    def refresh(self) -> None:
        """
        Refresh all in-memory caches from database.
        Thread-safe write operation with exclusive lock.
        """
        logger.info("[ERPCacheManager] Refreshing in-memory cache from database...")

        db: Session = SessionLocal()
        try:
            with self._lock:
                # Load gantries
                gantries = db.query(TollGantry).filter(TollGantry.is_active == True).all()
                self._gantries_list = gantries
                self._gantries_by_zone = {g.zone_id: g for g in gantries}

                # Load time tables
                time_tables = db.query(TollTimeTable).all()
                self._time_tables = {tt.zone_id: tt for tt in time_tables}

                # Load free dates
                self._free_dates = db.query(TollFreeDate).all()

                self._last_refresh = datetime.utcnow()

                logger.info(
                    f"[ERPCacheManager] Cache refreshed: "
                    f"{len(self._gantries_list)} gantries, "
                    f"{len(self._time_tables)} time tables, "
                    f"{len(self._free_dates)} free dates"
                )
        except Exception as e:
            logger.error(f"[ERPCacheManager] Failed to refresh cache: {e}")
            raise
        finally:
            db.close()

    # ── Gantry Lookups ───────────────────────────────────────────────────────

    def get_gantry_by_zone(self, zone_id: str) -> Optional[TollGantry]:
        """Get gantry by zone ID (O(1) lookup)"""
        with self._lock:
            return self._gantries_by_zone.get(zone_id)

    def get_all_gantries(self) -> List[TollGantry]:
        """Get all active gantries"""
        with self._lock:
            return self._gantries_list.copy()

    def get_gantries_by_region(self, region: Optional[str] = None) -> List[TollGantry]:
        """Get gantries filtered by region (for future multi-region support)"""
        with self._lock:
            if region:
                # Future: filter by region when multi-region support is added
                return [g for g in self._gantries_list if hasattr(g, 'region') and g.region == region]
            return self._gantries_list.copy()

    # ── Time Table Lookups ────────────────────────────────────────────────────

    def get_time_table(self, zone_id: str) -> Optional[TollTimeTable]:
        """Get time table by zone ID (O(1) lookup)"""
        with self._lock:
            return self._time_tables.get(zone_id)

    def get_all_time_tables(self) -> Dict[str, TollTimeTable]:
        """Get all time tables"""
        with self._lock:
            return self._time_tables.copy()

    def cache_time_table(self, zone_id: str, time_table: TollTimeTable) -> None:
        """
        Cache a single time table in L1 memory.

        Note: L1 cache currently stores only one time table per zone_id.
        This is a limitation - ideally should key by (zone_id, vehicle_type, day_of_week).
        """
        with self._lock:
            self._time_tables[zone_id] = time_table

    # ── Free Dates Lookups ────────────────────────────────────────────────────

    def get_free_dates(self) -> List[TollFreeDate]:
        """Get all toll-free dates"""
        with self._lock:
            return self._free_dates.copy()

    def is_free_date(self, check_date: datetime) -> bool:
        """Check if a date is toll-free (O(n) but small dataset)"""
        with self._lock:
            check_date_only = check_date.date()
            return any(
                fd.holiday_date == check_date_only
                for fd in self._free_dates
            )

    # ── Cache Stats ───────────────────────────────────────────────────────────

    def get_stats(self) -> Dict:
        """Get cache statistics"""
        with self._lock:
            return {
                "gantries_count": len(self._gantries_list),
                "time_tables_count": len(self._time_tables),
                "free_dates_count": len(self._free_dates),
                "last_refresh": self._last_refresh.isoformat() if self._last_refresh else None,
            }

    def clear(self) -> None:
        """Clear all caches (for testing)"""
        with self._lock:
            self._gantries_by_zone.clear()
            self._gantries_list.clear()
            self._time_tables.clear()
            self._free_dates.clear()
            self._last_refresh = None
            logger.info("[ERPCacheManager] Cache cleared")


# Global singleton instance
_cache_manager: Optional[ERPCacheManager] = None


def get_cache_manager() -> ERPCacheManager:
    """Get or create the global cache manager instance"""
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = ERPCacheManager()
    return _cache_manager


def refresh_cache() -> None:
    """Trigger cache refresh (called after data updates)"""
    manager = get_cache_manager()
    manager.refresh()

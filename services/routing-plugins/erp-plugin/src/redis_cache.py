"""
Redis L2 Cache for ERP Plugin
GraphHopper 3-tier caching: In-memory (L1) → Redis (L2) → PostgreSQL (L3)
"""
import redis
import json
import logging
from typing import Optional, List, Dict
from datetime import datetime, timedelta

from src.config import settings

logger = logging.getLogger(__name__)


class RedisL2Cache:
    """
    Redis L2 cache layer (GraphHopper pattern).

    Sits between in-memory L1 cache and PostgreSQL L3.
    Shared across multiple instances for distributed caching.
    """

    def __init__(self):
        self.enabled = settings.redis_enabled
        self._client: Optional[redis.Redis] = None

        if self.enabled:
            try:
                self._client = redis.Redis(
                    host=settings.redis_host,
                    port=settings.redis_port,
                    db=settings.redis_db,
                    decode_responses=True,
                    socket_timeout=settings.redis_timeout,
                    socket_connect_timeout=settings.redis_timeout
                )
                # Test connection
                self._client.ping()
                logger.info(f"[RedisL2Cache] Connected to Redis at {settings.redis_host}:{settings.redis_port}")
            except Exception as e:
                logger.warning(f"[RedisL2Cache] Redis connection failed: {e}. Falling back to L3 (DB)")
                self._client = None
                self.enabled = False

    def is_available(self) -> bool:
        """Check if Redis is available"""
        if not self.enabled or not self._client:
            return False
        try:
            self._client.ping()
            return True
        except (redis.ConnectionError, redis.TimeoutError, redis.RedisError) as e:
            logger.debug(f"[RedisL2Cache] Connection check failed: {e}")
            return False

    # ── Gantry Cache ──────────────────────────────────────────────────────────

    def get_gantry(self, zone_id: str) -> Optional[Dict]:
        """Get gantry from Redis L2 cache"""
        if not self.is_available():
            return None

        try:
            key = f"erp:gantry:{zone_id}"
            data = self._client.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"[RedisL2Cache] Failed to get gantry {zone_id}: {e}")
            return None

    def set_gantry(self, zone_id: str, gantry_data: Dict, ttl_seconds: int = 3600) -> bool:
        """Set gantry in Redis L2 cache with TTL"""
        if not self.is_available():
            return False

        try:
            key = f"erp:gantry:{zone_id}"
            self._client.setex(key, ttl_seconds, json.dumps(gantry_data))
            return True
        except Exception as e:
            logger.error(f"[RedisL2Cache] Failed to set gantry {zone_id}: {e}")
            return False

    # ── Time Table Cache ──────────────────────────────────────────────────────

    def get_time_table(self, zone_id: str, vehicle_type: int, day_of_week: int) -> Optional[Dict]:
        """Get time table from Redis L2 cache"""
        if not self.is_available():
            return None

        try:
            key = f"erp:timetable:{zone_id}:{vehicle_type}:{day_of_week}"
            data = self._client.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"[RedisL2Cache] Failed to get time table: {e}")
            return None

    def set_time_table(self, zone_id: str, vehicle_type: int, day_of_week: int,
                       time_table_data: Dict, ttl_seconds: int = 3600) -> bool:
        """Set time table in Redis L2 cache with TTL"""
        if not self.is_available():
            return False

        try:
            key = f"erp:timetable:{zone_id}:{vehicle_type}:{day_of_week}"
            self._client.setex(key, ttl_seconds, json.dumps(time_table_data))
            return True
        except Exception as e:
            logger.error(f"[RedisL2Cache] Failed to set time table: {e}")
            return False

    # ── Toll-Free Date Cache ──────────────────────────────────────────────────

    def is_toll_free_date(self, check_date: datetime) -> Optional[bool]:
        """
        Check if date is toll-free from Redis L2 cache.

        GraphHopper pattern: TTL expires at midnight.
        """
        if not self.is_available():
            return None

        try:
            date_str = check_date.strftime("%Y-%m-%d")
            key = f"erp:tollfree:{date_str}"
            result = self._client.get(key)
            if result is not None:
                return result.lower() == "true"
            return None
        except Exception as e:
            logger.error(f"[RedisL2Cache] Failed to check toll-free date: {e}")
            return None

    def set_toll_free_date(self, check_date: datetime, is_free: bool) -> bool:
        """
        Set toll-free date in Redis with TTL until midnight.

        GraphHopper pattern: Dynamic TTL expires at end of day.
        """
        if not self.is_available():
            return False

        try:
            date_str = check_date.strftime("%Y-%m-%d")
            key = f"erp:tollfree:{date_str}"

            # Calculate TTL until midnight
            midnight = datetime.combine(check_date.date(), datetime.max.time())
            ttl_seconds = int((midnight - datetime.now()).total_seconds())

            if ttl_seconds > 0:
                self._client.setex(key, ttl_seconds, str(is_free).lower())
                return True
            return False
        except Exception as e:
            logger.error(f"[RedisL2Cache] Failed to set toll-free date: {e}")
            return False

    # ── Cache Invalidation ────────────────────────────────────────────────────

    def invalidate_all(self) -> bool:
        """Invalidate all ERP cache entries"""
        if not self.is_available():
            return False

        try:
            # Delete all keys matching erp:*
            for key in self._client.scan_iter(match="erp:*"):
                self._client.delete(key)
            logger.info("[RedisL2Cache] All ERP cache entries invalidated")
            return True
        except Exception as e:
            logger.error(f"[RedisL2Cache] Failed to invalidate cache: {e}")
            return False

    def invalidate_time_tables(self) -> bool:
        """Invalidate all time table cache entries"""
        if not self.is_available():
            return False

        try:
            for key in self._client.scan_iter(match="erp:timetable:*"):
                self._client.delete(key)
            logger.info("[RedisL2Cache] Time table cache invalidated")
            return True
        except Exception as e:
            logger.error(f"[RedisL2Cache] Failed to invalidate time tables: {e}")
            return False

    # ── Statistics ────────────────────────────────────────────────────────────

    def get_stats(self) -> Dict:
        """Get Redis L2 cache statistics"""
        if not self.is_available():
            return {
                "enabled": False,
                "connected": False
            }

        try:
            info = self._client.info()

            # Count ERP keys
            erp_keys_count = 0
            for _ in self._client.scan_iter(match="erp:*", count=100):
                erp_keys_count += 1

            return {
                "enabled": True,
                "connected": True,
                "redis_version": info.get("redis_version"),
                "used_memory_human": info.get("used_memory_human"),
                "total_connections": info.get("total_connections_received"),
                "erp_keys_count": erp_keys_count,
                "hit_rate": info.get("keyspace_hits", 0) / max(1, info.get("keyspace_hits", 0) + info.get("keyspace_misses", 0)) * 100
            }
        except Exception as e:
            logger.error(f"[RedisL2Cache] Failed to get stats: {e}")
            return {"enabled": True, "connected": False, "error": str(e)}


# Global singleton instance
_redis_cache: Optional[RedisL2Cache] = None


def get_redis_cache() -> RedisL2Cache:
    """Get or create the global Redis L2 cache instance"""
    global _redis_cache
    if _redis_cache is None:
        _redis_cache = RedisL2Cache()
    return _redis_cache

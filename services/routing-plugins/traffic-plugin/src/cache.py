"""
Traffic Data Cache — 2-Tier: In-Memory (L1) → Redis (L2)

Mirrors the ERP plugin's cache architecture:
  L1: In-memory (thread-safe, <0.001ms) — per-instance
  L2: Redis (shared across instances, ~2ms, 300s TTL)
"""
import redis
import json
import logging
import threading
from datetime import datetime
from typing import List, Dict, Optional

from src.config import settings

logger = logging.getLogger(__name__)

INCIDENTS_KEY         = "traffic:incidents"
SPEED_BANDS_KEY       = "traffic:speed_bands"
SPEED_BANDS_INDEX_KEY = "traffic:speed_bands:index"
LAST_FETCH_KEY        = "traffic:last_fetch"
LAST_SPEED_FETCH_KEY  = "traffic:speed_bands:last_fetch"
TRAVEL_TIMES_KEY      = "traffic:travel_times"
LAST_TRAVEL_FETCH_KEY = "traffic:travel_times:last_fetch"


# ── Persistent Redis connection (singleton) ───────────────────────────────────
# Fixes: previous code created a new connection on every function call.

_redis_client: Optional[redis.Redis] = None
_redis_lock = threading.Lock()


def get_redis_client() -> redis.Redis:
    """Return the shared Redis client, creating it once."""
    global _redis_client
    if _redis_client is None:
        with _redis_lock:
            if _redis_client is None:
                _redis_client = redis.Redis(
                    host=settings.redis_host,
                    port=settings.redis_port,
                    decode_responses=True,
                    socket_timeout=5,
                    socket_connect_timeout=5,
                )
    return _redis_client


# ── In-Memory L1 Cache (matches ERP plugin pattern) ──────────────────────────

class TrafficL1Cache:
    """
    Thread-safe in-memory cache for traffic data.

    Sits in front of Redis (L2) — same architecture as ERP plugin's
    ERPCacheManager. Reduces Redis round-trips for high-frequency reads.
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._incidents: List[Dict] = []
        self._speed_bands: List[Dict] = []
        self._travel_times: List[Dict] = []
        self._last_incident_fetch: Optional[datetime] = None
        self._last_speed_fetch: Optional[datetime] = None
        self._last_travel_fetch: Optional[datetime] = None

    def set_incidents(self, incidents: List[Dict], fetched_at: datetime) -> None:
        with self._lock:
            self._incidents = incidents
            self._last_incident_fetch = fetched_at

    def get_incidents(self) -> List[Dict]:
        with self._lock:
            return list(self._incidents)

    def set_speed_bands(self, speed_bands: List[Dict], fetched_at: datetime) -> None:
        with self._lock:
            self._speed_bands = speed_bands
            self._last_speed_fetch = fetched_at

    def get_speed_bands(self) -> List[Dict]:
        with self._lock:
            return list(self._speed_bands)

    def set_travel_times(self, travel_times: List[Dict], fetched_at: datetime) -> None:
        with self._lock:
            self._travel_times = travel_times
            self._last_travel_fetch = fetched_at

    def get_travel_times(self) -> List[Dict]:
        with self._lock:
            return list(self._travel_times)

    def get_last_incident_fetch(self) -> Optional[datetime]:
        with self._lock:
            return self._last_incident_fetch

    def get_last_speed_fetch(self) -> Optional[datetime]:
        with self._lock:
            return self._last_speed_fetch

    def get_last_travel_fetch(self) -> Optional[datetime]:
        with self._lock:
            return self._last_travel_fetch

    def is_stale(self, last_fetch: Optional[datetime], ttl_seconds: int) -> bool:
        """True if data is older than TTL or has never been fetched."""
        if last_fetch is None:
            return True
        age = (datetime.utcnow() - last_fetch).total_seconds()
        return age >= ttl_seconds


# Global L1 cache instance
_l1_cache = TrafficL1Cache()


def get_l1_cache() -> TrafficL1Cache:
    return _l1_cache


# ── Redis connectivity ────────────────────────────────────────────────────────

def is_redis_connected() -> bool:
    """Check Redis connectivity."""
    try:
        get_redis_client().ping()
        return True
    except (redis.ConnectionError, redis.TimeoutError):
        return False


# ── Incidents ─────────────────────────────────────────────────────────────────

def store_incidents(incidents: List[Dict]) -> bool:
    """Store incidents in Redis L2 and L1."""
    try:
        now = datetime.utcnow()
        r = get_redis_client()
        r.setex(INCIDENTS_KEY, settings.redis_ttl_seconds, json.dumps(incidents))
        r.setex(LAST_FETCH_KEY, settings.redis_ttl_seconds, now.isoformat())

        # Populate L1
        _l1_cache.set_incidents(incidents, now)

        logger.info(f"Stored {len(incidents)} incidents (TTL: {settings.redis_ttl_seconds}s)")
        return True
    except (redis.RedisError, TypeError, json.JSONDecodeError) as e:
        logger.error(f"Redis incident store failed: {e}")
        return False


def get_incidents() -> List[Dict]:
    """
    Get incidents — L1 first, fall back to Redis L2.

    L1 hit: <0.001ms  |  L2 hit: ~2ms
    """
    # L1 cache check
    if not _l1_cache.is_stale(_l1_cache.get_last_incident_fetch(), settings.redis_ttl_seconds):
        return _l1_cache.get_incidents()

    # L2 Redis fallback
    try:
        r = get_redis_client()
        data = r.get(INCIDENTS_KEY)
        if data:
            incidents = json.loads(data)
            # Backfill L1
            _l1_cache.set_incidents(incidents, datetime.utcnow())
            return incidents
        return []
    except (redis.RedisError, json.JSONDecodeError, TypeError) as e:
        logger.error(f"Redis incident get failed: {e}")
        return _l1_cache.get_incidents()  # Return stale L1 rather than empty


def get_last_fetch() -> Optional[datetime]:
    """Get timestamp of last LTA incident fetch."""
    ts = _l1_cache.get_last_incident_fetch()
    if ts:
        return ts
    try:
        r = get_redis_client()
        val = r.get(LAST_FETCH_KEY)
        if val:
            return datetime.fromisoformat(val)
        return None
    except (redis.RedisError, ValueError):
        return None


# ── Speed Bands ───────────────────────────────────────────────────────────────

def store_speed_bands(speed_bands: List[Dict]) -> bool:
    """Store speed bands in Redis L2 and L1."""
    try:
        now = datetime.utcnow()
        r = get_redis_client()
        pipeline = r.pipeline()

        # Clear old index
        pipeline.delete(SPEED_BANDS_INDEX_KEY)

        for band in speed_bands:
            link_id = band.get("LinkID")
            if not link_id:
                continue
            key = f"traffic:speed_band:{link_id}"
            pipeline.setex(key, settings.redis_ttl_seconds, json.dumps(band))
            pipeline.sadd(SPEED_BANDS_INDEX_KEY, link_id)

        pipeline.setex(LAST_SPEED_FETCH_KEY, settings.redis_ttl_seconds, now.isoformat())
        pipeline.setex(f"{SPEED_BANDS_KEY}:count", settings.redis_ttl_seconds, len(speed_bands))
        pipeline.execute()

        # Populate L1
        _l1_cache.set_speed_bands(speed_bands, now)

        logger.info(f"Stored {len(speed_bands)} speed bands (TTL: {settings.redis_ttl_seconds}s)")
        return True
    except (redis.RedisError, TypeError, json.JSONDecodeError) as e:
        logger.error(f"Redis speed band store failed: {e}")
        return False


def get_speed_bands() -> List[Dict]:
    """
    Get all speed bands — L1 first, fall back to Redis L2.

    L1 hit: <0.001ms  |  L2 hit: ~2ms
    """
    # L1 cache check
    if not _l1_cache.is_stale(_l1_cache.get_last_speed_fetch(), settings.redis_ttl_seconds):
        return _l1_cache.get_speed_bands()

    # L2 Redis fallback
    try:
        r = get_redis_client()
        link_ids = r.smembers(SPEED_BANDS_INDEX_KEY)
        if not link_ids:
            return []

        speed_bands = []
        for link_id in link_ids:
            data = r.get(f"traffic:speed_band:{link_id}")
            if data:
                speed_bands.append(json.loads(data))

        if speed_bands:
            # Backfill L1
            _l1_cache.set_speed_bands(speed_bands, datetime.utcnow())

        return speed_bands
    except (redis.RedisError, json.JSONDecodeError, TypeError) as e:
        logger.error(f"Redis speed band get failed: {e}")
        return _l1_cache.get_speed_bands()  # Return stale L1 rather than empty


def get_speed_band_by_link(link_id: str) -> Optional[Dict]:
    """Get a specific speed band by link ID."""
    try:
        r = get_redis_client()
        data = r.get(f"traffic:speed_band:{link_id}")
        if data:
            return json.loads(data)
        return None
    except (redis.RedisError, json.JSONDecodeError, TypeError) as e:
        logger.error(f"Redis speed band lookup failed for {link_id}: {e}")
        return None


def get_speed_bands_count() -> int:
    """Get count of cached speed bands."""
    # Check L1 first
    l1_bands = _l1_cache.get_speed_bands()
    if l1_bands:
        return len(l1_bands)
    try:
        r = get_redis_client()
        count = r.get(f"{SPEED_BANDS_KEY}:count")
        return int(count) if count else 0
    except (redis.RedisError, ValueError):
        return 0


def get_last_speed_fetch() -> Optional[datetime]:
    """Get timestamp of last speed bands fetch."""
    ts = _l1_cache.get_last_speed_fetch()
    if ts:
        return ts
    try:
        r = get_redis_client()
        val = r.get(LAST_SPEED_FETCH_KEY)
        if val:
            return datetime.fromisoformat(val)
        return None
    except (redis.RedisError, ValueError):
        return None


# ── Travel Times ──────────────────────────────────────────────────────────────

def store_travel_times(travel_times: List[Dict]) -> bool:
    """Store travel times in Redis L2 and L1."""
    try:
        now = datetime.utcnow()
        r = get_redis_client()
        r.setex(TRAVEL_TIMES_KEY, settings.redis_ttl_seconds, json.dumps(travel_times))
        r.setex(LAST_TRAVEL_FETCH_KEY, settings.redis_ttl_seconds, now.isoformat())

        _l1_cache.set_travel_times(travel_times, now)

        logger.info(f"Stored {len(travel_times)} travel time segments (TTL: {settings.redis_ttl_seconds}s)")
        return True
    except (redis.RedisError, TypeError, json.JSONDecodeError) as e:
        logger.error(f"Redis travel times store failed: {e}")
        return False


def get_travel_times() -> List[Dict]:
    """
    Get travel times — L1 first, fall back to Redis L2.

    L1 hit: <0.001ms  |  L2 hit: ~2ms
    """
    if not _l1_cache.is_stale(_l1_cache.get_last_travel_fetch(), settings.redis_ttl_seconds):
        return _l1_cache.get_travel_times()

    try:
        r = get_redis_client()
        data = r.get(TRAVEL_TIMES_KEY)
        if data:
            travel_times = json.loads(data)
            _l1_cache.set_travel_times(travel_times, datetime.utcnow())
            return travel_times
        return []
    except (redis.RedisError, json.JSONDecodeError, TypeError) as e:
        logger.error(f"Redis travel times get failed: {e}")
        return _l1_cache.get_travel_times()


def get_last_travel_fetch() -> Optional[datetime]:
    """Get timestamp of last travel times fetch."""
    ts = _l1_cache.get_last_travel_fetch()
    if ts:
        return ts
    try:
        r = get_redis_client()
        val = r.get(LAST_TRAVEL_FETCH_KEY)
        if val:
            return datetime.fromisoformat(val)
        return None
    except (redis.RedisError, ValueError):
        return None


def get_travel_times_count() -> int:
    """Get count of cached travel time segments."""
    l1 = _l1_cache.get_travel_times()
    if l1:
        return len(l1)
    try:
        r = get_redis_client()
        data = r.get(TRAVEL_TIMES_KEY)
        if data:
            return len(json.loads(data))
        return 0
    except (redis.RedisError, json.JSONDecodeError, TypeError):
        return 0

"""
Traffic Plugin — FastAPI Application
Port: 8804

Sub-plugins (each owns its endpoints):
  incidents/     → /api/v1/traffic/incidents, /api/v1/traffic/impact
  speed_bands/   → /api/v1/traffic/speed-bands, /api/v1/traffic/speed-factor, /api/v1/traffic/summary
  travel_times/  → /api/v1/traffic/travel-times, /api/v1/traffic/travel-times/{name}, ...

Shared:
  GET  /health              — health check (all sub-plugins)
  POST /api/v1/traffic/refresh — manual data refresh (all sub-plugins)
"""
import asyncio
import logging
import httpx
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config import settings
from src.models import HealthResponse
from src.lta_client import LTATrafficClient
from src import cache
from src.database import check_database_connection, init_db, SessionLocal
from src.services.historical_data import (
    store_speed_bands_history,
    store_incidents_history,
    store_travel_times_history,
    log_fetch_operation
)

# Sub-plugin routers
from src.plugins.incidents.router import router as incidents_router
from src.plugins.speed_bands.router import router as speed_bands_router
from src.plugins.travel_times.router import router as travel_times_router

logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

lta_client = LTATrafficClient()


# ─── Data Fetch Orchestrator ──────────────────────────────────────────────────

async def fetch_and_cache_traffic_data():
    """Fetch all traffic data from LTA and store in Redis + PostgreSQL."""
    fetch_time = datetime.utcnow()

    # ── Incidents ─────────────────────────────────────────────────────────────
    fetch_start = datetime.utcnow()
    try:
        incidents = await lta_client.fetch_incidents()
        cache.store_incidents(incidents)
        logger.info(f"Refreshed {len(incidents)} incidents")

        db = SessionLocal()
        try:
            stored = store_incidents_history(db, incidents, fetch_time)
            log_fetch_operation(
                db, "incidents", "success",
                len(incidents), stored,
                fetch_start, datetime.utcnow()
            )
        finally:
            db.close()

    except (httpx.HTTPError, ValueError, KeyError) as e:
        logger.error(f"Failed to fetch incidents: {e}")
        db = SessionLocal()
        try:
            log_fetch_operation(
                db, "incidents", "error",
                0, 0, fetch_start, datetime.utcnow(),
                error_message=str(e)
            )
        finally:
            db.close()

    # ── Speed Bands ───────────────────────────────────────────────────────────
    fetch_start = datetime.utcnow()
    try:
        speed_bands = await lta_client.fetch_speed_bands()
        cache.store_speed_bands(speed_bands)
        logger.info(f"Refreshed {len(speed_bands)} speed bands")

        db = SessionLocal()
        try:
            stored = store_speed_bands_history(db, speed_bands, fetch_time)
            log_fetch_operation(
                db, "speed_bands", "success",
                len(speed_bands), stored,
                fetch_start, datetime.utcnow()
            )
        finally:
            db.close()

    except (httpx.HTTPError, ValueError, KeyError) as e:
        logger.error(f"Failed to fetch speed bands: {e}")
        db = SessionLocal()
        try:
            log_fetch_operation(
                db, "speed_bands", "error",
                0, 0, fetch_start, datetime.utcnow(),
                error_message=str(e)
            )
        finally:
            db.close()

    # ── Estimated Travel Times ────────────────────────────────────────────────
    fetch_start = datetime.utcnow()
    try:
        travel_times = await lta_client.fetch_travel_times()
        cache.store_travel_times(travel_times)
        logger.info(f"Refreshed {len(travel_times)} travel time segments")

        db = SessionLocal()
        try:
            stored = store_travel_times_history(db, travel_times, fetch_time)
            log_fetch_operation(
                db, "travel_times", "success",
                len(travel_times), stored,
                fetch_start, datetime.utcnow()
            )
        finally:
            db.close()

    except (httpx.HTTPError, ValueError, KeyError) as e:
        logger.error(f"Failed to fetch travel times: {e}")
        db = SessionLocal()
        try:
            log_fetch_operation(
                db, "travel_times", "error",
                0, 0, fetch_start, datetime.utcnow(),
                error_message=str(e)
            )
        finally:
            db.close()


async def background_fetcher():
    """Background task — fetches all traffic data every FETCH_INTERVAL_SECONDS."""
    logger.info(f"Background fetcher started (interval: {settings.fetch_interval_seconds}s)")
    while True:
        await fetch_and_cache_traffic_data()
        await asyncio.sleep(settings.fetch_interval_seconds)


# ─── App Lifespan ─────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting {settings.plugin_name} plugin v{settings.plugin_version}")

    if not check_database_connection():
        logger.error("Failed to connect to PostgreSQL")
        raise Exception("PostgreSQL connection failed")

    try:
        init_db()
        logger.info("✓ PostgreSQL initialized")
    except Exception as e:
        logger.error(f"✗ PostgreSQL init failed: {e}")
        raise

    logger.info("Starting background traffic fetcher...")
    await fetch_and_cache_traffic_data()
    task = asyncio.create_task(background_fetcher())

    logger.info(f"Traffic Plugin ready — http://{settings.api_host}:{settings.api_port}")
    logger.info("Sub-plugins active: incidents | speed_bands | travel_times")

    yield

    task.cancel()
    logger.info("Traffic Plugin shut down")


# ─── App Setup ────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Traffic Plugin",
    description=(
        "Real-time LTA traffic data for Valhalla routing.\n\n"
        "**Sub-plugins:**\n"
        "- `incidents` — TrafficIncidents API (2-min event-driven)\n"
        "- `speed_bands` — TrafficSpeedBands API (5-min batch)\n"
        "- `travel_times` — EstTravelTimes API (4-min batch, 192 expressway segments)\n"
    ),
    version=settings.plugin_version,
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)


# ─── Mount sub-plugin routers ─────────────────────────────────────────────────

app.include_router(incidents_router)
app.include_router(speed_bands_router)
app.include_router(travel_times_router)


# ─── Shared endpoints ─────────────────────────────────────────────────────────

@app.get("/health", response_model=HealthResponse)
def health():
    """Health check across all sub-plugins."""
    incidents = cache.get_incidents()
    speed_band_count = cache.get_speed_bands_count()
    travel_time_count = cache.get_travel_times_count()
    return HealthResponse(
        status="healthy",
        plugin=settings.plugin_name,
        version=settings.plugin_version,
        redis_connected=cache.is_redis_connected(),
        last_fetch=cache.get_last_fetch(),
        incident_count=len(incidents),
        speed_band_count=speed_band_count,
        travel_time_count=travel_time_count
    )


@app.post("/api/v1/traffic/refresh")
async def manual_refresh():
    """Manually trigger an LTA data refresh across all sub-plugins."""
    await fetch_and_cache_traffic_data()
    return {
        "status": "refreshed",
        "incident_count": len(cache.get_incidents()),
        "speed_band_count": cache.get_speed_bands_count(),
        "travel_time_count": cache.get_travel_times_count(),
        "timestamp": datetime.utcnow().isoformat()
    }

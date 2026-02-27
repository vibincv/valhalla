"""
ERP Plugin - FastAPI Application
Main entry point for the ERP toll calculation service
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text
from datetime import datetime
from typing import Optional
import logging
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from src.config import settings
from src.database import get_db_session, check_database_connection, init_db
from src.models import (
    TollCalculationRequest,
    TollCalculationResponse,
    TollDetailDto,
    GantriesResponse,
    GantryInfo,
    RatesResponse,
    RateInfo,
    HealthCheckResponse,
    LocationModel,
    TollGantry,
    TollTimeTable,
)
from src.services.gantry_detector import GantryDetector
from src.services.toll_calculator import TollCalculator
from src.services.holiday_checker import HolidayChecker
from src.services.lta_sync_service import LTAERPRatesSync
from src.cache_manager import get_cache_manager, refresh_cache
from src.redis_cache import get_redis_cache
from src.database import SessionLocal

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app (lifespan registered below after its definition)
app = FastAPI(
    title="ERP Plugin API",
    description=settings.plugin_description,
    version=settings.plugin_version,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Scheduler for LTA sync - DEPRECATED
# ⚠️ WARNING: LTA removed the /ERPRates API endpoint in Feb 2026
# ⚠️ ERP rates are now provided as static PDF (ad-hoc updates only)
# ⚠️ Use manual import process instead (see docs/ERP_UPDATE_RUNBOOK.md)
scheduler = AsyncIOScheduler(timezone="Asia/Singapore")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Modern FastAPI lifespan manager (replaces deprecated @on_event).
    Matches the Traffic plugin's pattern.
    """
    # ── Startup ──────────────────────────────────────────────────────────────
    logger.info(f"Starting {settings.plugin_name} plugin v{settings.plugin_version}")

    if not check_database_connection():
        logger.error("Failed to connect to database")
        raise Exception("Database connection failed")

    try:
        init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        raise

    # Initialize in-memory L1 cache (GraphHopper pattern)
    try:
        cache = get_cache_manager()
        logger.info("In-memory cache initialized successfully")
        logger.info(f"Cache stats: {cache.get_stats()}")
    except Exception as e:
        logger.error(f"Cache initialization failed: {e}")
        raise

    # Initialize Redis L2 cache (GraphHopper 3-tier pattern)
    logger.info(f"Initializing Redis L2 cache (enabled={settings.redis_enabled})...")
    try:
        redis_cache = get_redis_cache()
        if redis_cache.is_available():
            stats = redis_cache.get_stats()
            logger.info(f"✓ Redis L2 cache connected successfully")
            logger.info(f"  Redis version: {stats.get('redis_version')}")
            logger.info(f"  Memory used: {stats.get('used_memory_human')}")
            logger.info(f"  ERP keys cached: {stats.get('erp_keys_count')}")
        else:
            logger.warning(f"Redis L2 cache disabled or unavailable (enabled={settings.redis_enabled})")
    except Exception as e:
        logger.warning(f"Redis L2 cache initialization failed: {e}. Falling back to 2-tier (L1→L3)")

    # ⚠️ DEPRECATED: LTA removed /ERPRates API endpoint (Feb 2026)
    # Automatic sync no longer works - use manual import instead
    if settings.lta_sync_enabled:
        logger.warning("⚠️ LTA_SYNC_ENABLED is set to true, but automatic sync is DEPRECATED")
        logger.warning("⚠️ LTA removed the /ERPRates API endpoint in February 2026")
        logger.warning("⚠️ ERP rates are now provided as static PDF with ad-hoc updates")
        logger.warning("⚠️ Please use manual import process: python scripts/import_erp_rates.py")
        logger.warning("⚠️ See docs/ERP_UPDATE_RUNBOOK.md for details")
    else:
        logger.info("✓ LTA sync disabled (correct - API endpoint no longer exists)")

    logger.info(f"ERP Plugin API ready at http://{settings.plugin_api_host}:{settings.plugin_api_port}")

    yield  # App runs here

    # ── Shutdown ─────────────────────────────────────────────────────────────
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Scheduler shut down")
    logger.info("ERP Plugin shut down")


async def scheduled_lta_sync():
    """Scheduled job: Sync ERP rates from LTA DataMall"""
    logger.info("[Scheduled] Starting LTA ERP rates sync...")
    db = SessionLocal()
    try:
        sync_service = LTAERPRatesSync()
        result = await sync_service.sync_from_lta(db)
        logger.info(f"[Scheduled] LTA sync completed: {result}")
    except Exception as e:
        logger.error(f"[Scheduled] LTA sync failed: {e}")
    finally:
        db.close()


@app.get("/", tags=["Info"])
async def root():
    """Root endpoint - API information"""
    return {
        "plugin": settings.plugin_name,
        "version": settings.plugin_version,
        "description": settings.plugin_description,
        "endpoints": {
            "calculate_toll": "POST /api/v1/erp/calculate",
            "list_gantries": "GET /api/v1/erp/gantries",
            "get_rates": "GET /api/v1/erp/rates/{zone_id}",
            "health_check": "GET /health",
            "docs": "GET /docs"
        }
    }


@app.get("/health", response_model=HealthCheckResponse, tags=["Health"])
async def health_check(db: Session = Depends(get_db_session)):
    """Health check endpoint with cache and scheduler status"""
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        db_status = "disconnected"

    # Get cache stats
    try:
        cache = get_cache_manager()
        cache_stats = cache.get_stats()
    except Exception as e:
        logger.error(f"Cache stats failed: {e}")
        cache_stats = {"error": str(e)}

    # Get scheduler info
    lta_sync_info = {
        "enabled": settings.lta_sync_enabled,
        "last_sync": None,
        "next_sync": None,
        "status": "disabled" if not settings.lta_sync_enabled else "pending"
    }

    if settings.lta_sync_enabled and scheduler.running:
        jobs = scheduler.get_jobs()
        for job in jobs:
            if job.id == "lta_erp_rates_sync":
                lta_sync_info["next_sync"] = job.next_run_time.isoformat() if job.next_run_time else None
                lta_sync_info["status"] = "scheduled"
                break

    status = "healthy" if db_status == "connected" else "unhealthy"

    return HealthCheckResponse(
        status=status,
        plugin=settings.plugin_name,
        version=settings.plugin_version,
        database=db_status,
        lta_sync=lta_sync_info,
        cache_stats=cache_stats
    )


@app.post("/api/v1/erp/calculate", response_model=TollCalculationResponse, tags=["Toll Calculation"])
async def calculate_toll(
    request: TollCalculationRequest,
    db: Session = Depends(get_db_session)
):
    """
    Calculate toll fee for a route.

    Accepts an encoded Valhalla polyline (6-decimal precision),
    departure time, and vehicle type. Returns total toll with
    per-gantry breakdown.
    """
    try:
        if request.departure_time:
            try:
                departure_time = datetime.fromisoformat(request.departure_time)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid departure_time format. Use ISO format: 2025-01-15T08:30:00+08:00"
                )
        else:
            departure_time = datetime.now()

        # Detect gantries along route
        detector = GantryDetector(db)
        gantries = detector.detect_gantries_simple(request.polyline)
        logger.info(f"Detected {len(gantries)} gantries for route")

        # Calculate toll using GraphHopper-style JSONB lookup
        calculator = TollCalculator(db)
        total_toll, gantry_details, is_holiday, calculation_id = calculator.calculate_toll(
            gantries=gantries,
            departure_time=departure_time,
            vehicle_type=request.vehicle_type or "car"
        )

        # Convert to GraphHopper format
        toll_details = []
        for detail in gantry_details:
            # Convert crossing time to epoch milliseconds
            crossing_dt = datetime.combine(departure_time.date(), datetime.strptime(detail.crossing_time, "%H:%M:%S").time())
            estimated_time_ms = int(crossing_dt.timestamp() * 1000)

            toll_details.append(TollDetailDto(
                gantryName=detail.name,
                location=LocationModel(latitude=detail.location.lat, longitude=detail.location.lng),
                originEdgePoint=LocationModel(latitude=detail.location.lat, longitude=detail.location.lng),
                estimatedToll=detail.toll,
                estimatedTime=estimated_time_ms,
                gantryCode=detail.zone_id,
                gantryType="ERP"
            ))

        # Write audit log to MongoDB (non-critical — silently ignored on failure)
        try:
            calculator.log_calculation(
                calculation_id=calculation_id,
                polyline=request.polyline,
                total_toll=total_toll,
                gantry_count=len(gantries),
                vehicle_type=request.vehicle_type or "car",
                departure_time=departure_time,
                is_holiday=is_holiday,
                gantries_crossed=[{
                    "gantryCode": d.gantryCode,
                    "gantryName": d.gantryName,
                    "estimatedToll": d.estimatedToll,
                    "estimatedTime": d.estimatedTime
                } for d in toll_details]
            )
        except Exception as e:
            logger.warning(f"Failed to log calculation: {e}")

        return TollCalculationResponse(
            tollAmount=total_toll,
            tollDetails=toll_details
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Toll calculation failed: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/v1/erp/gantries", response_model=GantriesResponse, tags=["Gantries"])
async def list_gantries(
    zone_id: Optional[str] = Query(None, description="Filter by zone ID"),
    limit: int = Query(100, ge=1, le=500, description="Number of results"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    db: Session = Depends(get_db_session)
):
    """List all ERP gantries."""
    try:
        query = db.query(TollGantry).filter(TollGantry.is_active == True)

        if zone_id:
            query = query.filter(TollGantry.zone_id == zone_id)

        total_count = query.count()
        gantries = query.offset(offset).limit(limit).all()

        gantry_list = [
            GantryInfo(
                zone_id=g.zone_id,
                name=g.gantry_name,
                location=LocationModel(
                    lat=float(g.latitude),
                    lng=float(g.longitude)
                ),
                direction=g.direction,
                gantry_type=g.gantry_type,
                is_active=g.is_active
            )
            for g in gantries
        ]

        return GantriesResponse(count=total_count, gantries=gantry_list)

    except Exception as e:
        logger.error(f"Failed to list gantries: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/v1/erp/rates/{zone_id}", response_model=RatesResponse, tags=["Rates"])
async def get_rates(
    zone_id: str,
    date_str: Optional[str] = Query(None, description="Date in YYYY-MM-DD format"),
    vehicle_type: Optional[str] = Query(None, description="Vehicle type: car, motorcycle, heavy_goods"),
    db: Session = Depends(get_db_session)
):
    """
    Get toll rates for a specific zone from toll_time_table (JSONB 2-min slots).

    Returns one RateInfo entry per active time-window per day_of_week / vehicle_type.
    The 'start_time' and 'end_time' are derived from contiguous non-zero slots.
    """
    try:
        if date_str:
            try:
                check_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")
        else:
            check_date = datetime.now().date()

        # Map vehicle type string → integer
        from src.services.toll_calculator import _VEHICLE_TYPE_INT
        vehicle_int = _VEHICLE_TYPE_INT.get((vehicle_type or "car").lower(), 1)

        # Fetch all rows for this zone / vehicle_type (most recent effective)
        rows = (
            db.query(TollTimeTable)
            .filter(
                TollTimeTable.zone_id == zone_id,
                TollTimeTable.vehicle_type == vehicle_int,
                TollTimeTable.effective_from <= check_date,
            )
            .order_by(TollTimeTable.day_of_week, TollTimeTable.effective_from.desc())
            .all()
        )

        if not rows:
            raise HTTPException(status_code=404, detail=f"No rates found for zone {zone_id}")

        # Day labels
        _day_labels = {
            0: "Holiday", 1: "Monday", 2: "Tuesday", 3: "Wednesday",
            4: "Thursday", 5: "Friday", 6: "Saturday", 7: "Sunday",
        }
        _vehicle_labels = {1: "car", 2: "motorcycle", 3: "heavy_goods"}

        rate_list: list[RateInfo] = []

        # Deduplicate: keep only the most-recent effective row per day_of_week
        seen_days: set[int] = set()
        for row in rows:
            if row.day_of_week in seen_days:
                continue
            seen_days.add(row.day_of_week)

            # Extract contiguous non-zero windows from the JSONB
            time_prices: dict = row.time_prices or {}
            sorted_slots = sorted(time_prices.keys())

            window_start: Optional[str] = None
            prev_key: Optional[str] = None
            prev_rate: float = 0.0

            def flush_window(start: str, end: str, rate: float):
                rate_list.append(RateInfo(
                    day_type=_day_labels.get(row.day_of_week, str(row.day_of_week)),
                    start_time=start,
                    end_time=end,
                    rate=rate,
                    vehicle_type=_vehicle_labels.get(vehicle_int, "car"),
                    effective_from=row.effective_from.isoformat(),
                ))

            for slot in sorted_slots:
                rate = float(time_prices[slot])
                if rate > 0:
                    if window_start is None:
                        window_start = slot
                        prev_rate = rate
                    elif rate != prev_rate:
                        # Rate changed inside a paying window — close old, open new
                        flush_window(window_start, slot, prev_rate)
                        window_start = slot
                        prev_rate = rate
                else:
                    if window_start is not None:
                        flush_window(window_start, slot, prev_rate)
                        window_start = None
                prev_key = slot

            # Close any open window at end of day
            if window_start is not None and prev_key:
                flush_window(window_start, prev_key, prev_rate)

        if not rate_list:
            raise HTTPException(status_code=404, detail=f"No active rates for zone {zone_id}")

        return RatesResponse(zone_id=zone_id, rates=rate_list)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get rates: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# ═══════════════════════════════════════════════════════════════════════════
# Admin Endpoints (GraphHopper pattern)
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/admin/cache/refresh", tags=["Admin"])
async def admin_refresh_cache():
    """
    Manually trigger in-memory cache refresh.

    GraphHopper pattern: Refresh L1 cache from database after data changes.
    """
    try:
        refresh_cache()
        cache = get_cache_manager()
        stats = cache.get_stats()

        logger.info(f"[Admin] Cache refreshed manually: {stats}")

        return {
            "status": "success",
            "message": "In-memory cache refreshed",
            "cache_stats": stats
        }
    except Exception as e:
        logger.error(f"[Admin] Cache refresh failed: {e}")
        raise HTTPException(status_code=500, detail=f"Cache refresh failed: {str(e)}")


@app.post("/admin/lta/sync", tags=["Admin"], deprecated=True)
async def admin_trigger_lta_sync(background_tasks: BackgroundTasks, db: Session = Depends(get_db_session)):
    """
    ⚠️ DEPRECATED: LTA removed the /ERPRates API endpoint in February 2026.

    This endpoint will fail because the LTA DataMall /ERPRates API no longer exists.
    ERP rates are now provided as static PDF with ad-hoc updates.

    **Use manual import instead:**
    ```bash
    python scripts/import_erp_rates.py --file data/erp_rates_2026-01-02.json
    ```

    See docs/ERP_UPDATE_RUNBOOK.md for the new update process.
    """
    raise HTTPException(
        status_code=410,  # 410 Gone - resource no longer available
        detail={
            "error": "LTA /ERPRates API endpoint has been removed",
            "deprecated_since": "2026-02-01",
            "lta_announcement": "LTA DataMall API User Guide Version 6.7 (5 Feb 2026)",
            "replacement": "Static PDF dataset (ad-hoc updates)",
            "new_process": "Use manual import: python scripts/import_erp_rates.py",
            "documentation": "See docs/ERP_UPDATE_RUNBOOK.md"
        }
    )


@app.get("/admin/cache/stats", tags=["Admin"])
async def admin_get_cache_stats():
    """Get in-memory cache statistics"""
    try:
        cache = get_cache_manager()
        stats = cache.get_stats()

        return {
            "status": "success",
            "cache_stats": stats
        }
    except Exception as e:
        logger.error(f"[Admin] Failed to get cache stats: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get cache stats: {str(e)}")


@app.get("/admin/scheduler/status", tags=["Admin"])
async def admin_get_scheduler_status():
    """Get scheduler status and jobs"""
    try:
        jobs = []
        for job in scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                "trigger": str(job.trigger)
            })

        return {
            "status": "success",
            "scheduler_running": scheduler.running,
            "scheduled_jobs": jobs
        }
    except Exception as e:
        logger.error(f"[Admin] Failed to get scheduler status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get scheduler status: {str(e)}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.plugin_api_host,
        port=settings.plugin_api_port,
        reload=True,
        log_level=settings.log_level.lower()
    )

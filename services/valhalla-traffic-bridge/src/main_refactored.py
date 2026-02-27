"""
Valhalla-Traffic Bridge Service - REFACTORED (Loosely Coupled)
Port: 8805

Changes from original:
- ✅ Services communicate via HTTP APIs only (no shared databases)
- ✅ Circuit breaker pattern for resilience
- ✅ Automatic retries with exponential backoff
- ✅ Graceful degradation when Traffic Plugin is unavailable
- ✅ Environment-based service URLs (works in dev and prod)
- ✅ Health check verifies external service connectivity
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, List, Optional

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from src.config import settings
from src.database import init_db
from src.models import (
    RouteRequest,
    TrafficRouteResponse,
    AlternativeRoutesResponse,
    HealthResponse,
)

# ⭐ NEW: Import refactored Traffic Plugin client
from src.integrations.traffic_plugin_client import (
    init_traffic_plugin_client,
    get_traffic_plugin_client,
    close_traffic_plugin_client,
    CircuitBreakerOpenError
)

# LEGACY: Still used for backward compatibility
from src.services.cost_calculator import TrafficCostCalculator
from src.services.route_processor import RouteProcessor

# NEW: SOLID architecture (for future migration)
from src.infrastructure.factory import create_default_traffic_service
from src.application.traffic_service import TrafficService

logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


# ── Global instances ──────────────────────────────────────────────────────────

traffic_service: Optional[TrafficService] = None
cost_calculator: Optional[TrafficCostCalculator] = None
route_processor: Optional[RouteProcessor] = None


# ── App Lifespan ──────────────────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager
    Handles startup and shutdown events
    """
    global cost_calculator, route_processor, traffic_service

    logger.info(f"Starting {settings.service_name} v{settings.service_version}")
    logger.info("🔄 REFACTORED VERSION - Loosely Coupled Architecture")

    # ========================================================================
    # STARTUP
    # ========================================================================

    # Initialize database tables
    try:
        logger.info("Initializing database tables...")
        init_db()
        logger.info("✓ Database tables initialized")
    except Exception as e:
        logger.warning(f"Database initialization warning: {e}")

    # ⭐ NEW: Initialize Traffic Plugin HTTP client with resilience
    logger.info(f"Initializing Traffic Plugin client: {settings.traffic_plugin_url}")
    try:
        init_traffic_plugin_client(
            base_url=settings.traffic_plugin_url,
            timeout_seconds=10,
            retry_attempts=getattr(settings, 'api_retry_attempts', 3),
            retry_backoff_seconds=getattr(settings, 'api_retry_backoff_seconds', 1),
            circuit_breaker_enabled=getattr(settings, 'circuit_breaker_enabled', True),
            circuit_breaker_failure_threshold=getattr(settings, 'circuit_breaker_failure_threshold', 5),
            circuit_breaker_timeout_seconds=getattr(settings, 'circuit_breaker_timeout_seconds', 60)
        )
        logger.info("✓ Traffic Plugin client initialized with circuit breaker")
    except Exception as e:
        logger.error(f"Failed to initialize Traffic Plugin client: {e}")
        raise

    # Verify Traffic Plugin connectivity (non-blocking)
    asyncio.create_task(_verify_traffic_plugin_connectivity())

    # Initialize SOLID architecture traffic service
    logger.info("Initializing SOLID architecture traffic service...")
    traffic_service = create_default_traffic_service(
        traffic_api_url=settings.traffic_plugin_url
    )
    logger.info("✓ Traffic service initialized (SOLID architecture)")

    # LEGACY: Initialize old services (backward compatibility)
    cost_calculator = TrafficCostCalculator(
        traffic_api_url=settings.traffic_plugin_url
    )
    route_processor = RouteProcessor(
        valhalla_url=settings.valhalla_url,
        traffic_api_url=settings.traffic_plugin_url,
        cost_calculator=cost_calculator,
    )

    logger.info(f"✓ Valhalla URL: {settings.valhalla_url}")
    logger.info(f"✓ Traffic Plugin URL: {settings.traffic_plugin_url}")
    logger.info(f"✓ Region: Singapore (default)")
    logger.info(
        f"✓ Bridge Service ready — http://{settings.api_host}:{settings.api_port}"
    )

    # Run startup health check
    asyncio.create_task(_startup_health_check())

    yield  # App runs here

    # ========================================================================
    # SHUTDOWN
    # ========================================================================

    logger.info("Shutting down...")

    # ⭐ NEW: Close Traffic Plugin client
    await close_traffic_plugin_client()
    logger.info("✓ Traffic Plugin client closed")

    logger.info("Valhalla-Traffic Bridge shut down")


async def _verify_traffic_plugin_connectivity():
    """Background task: Verify Traffic Plugin is reachable"""
    try:
        client = get_traffic_plugin_client()
        health = await client.health_check()

        if health["status"] == "healthy":
            logger.info(f"✓ Traffic Plugin is healthy: {health}")
        else:
            logger.warning(f"⚠️ Traffic Plugin health check failed: {health}")
    except Exception as e:
        logger.warning(
            f"⚠️ Traffic Plugin connectivity check failed: {e}. "
            f"Service will operate in degraded mode (no traffic adjustments)"
        )


async def _startup_health_check():
    """Background task: Perform full health check after startup"""
    await asyncio.sleep(5)  # Wait for services to stabilize

    try:
        # Check Valhalla
        valhalla_ok = await _check_service(f"{settings.valhalla_url}/status")
        logger.info(f"Valhalla: {'✓ Connected' if valhalla_ok else '✗ Unavailable'}")

        # Check Traffic Plugin
        client = get_traffic_plugin_client()
        plugin_health = await client.health_check()
        plugin_ok = plugin_health["status"] == "healthy"
        logger.info(f"Traffic Plugin: {'✓ Connected' if plugin_ok else '✗ Unavailable'}")

        if not valhalla_ok:
            logger.error(
                "⚠️ Valhalla is unavailable! Bridge cannot serve routes without it."
            )

        if not plugin_ok:
            logger.warning(
                "⚠️ Traffic Plugin is unavailable. "
                "Bridge will serve routes without traffic adjustments (degraded mode)."
            )

    except Exception as e:
        logger.error(f"Startup health check failed: {e}")


# ── App Setup ─────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Valhalla-Traffic Bridge (Refactored)",
    description=(
        "Traffic-aware routing bridge - REFACTORED for loose coupling\n\n"
        "**Changes:**\n"
        "- ✅ Services communicate via HTTP APIs only\n"
        "- ✅ Circuit breaker pattern for resilience\n"
        "- ✅ Graceful degradation when Traffic Plugin is down\n"
        "- ✅ Automatic retries with exponential backoff\n"
        "- ✅ Environment-based service URLs\n"
    ),
    version=settings.service_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Endpoints ─────────────────────────────────────────────────────────────────


@app.get("/health", response_model=HealthResponse)
async def health():
    """
    Health check for bridge service

    Checks connectivity to:
    - Valhalla (required)
    - Traffic Plugin (optional - degrades gracefully)
    """
    # Check Valhalla
    valhalla_ok = await _check_service(f"{settings.valhalla_url}/status")

    # ⭐ NEW: Check Traffic Plugin via client
    try:
        client = get_traffic_plugin_client()
        plugin_health = await client.health_check()
        traffic_ok = plugin_health["status"] == "healthy"

        # Get circuit breaker state
        if client.circuit_breaker_enabled:
            cb_state = client.circuit_breaker.state
            circuit_breaker_state = cb_state.value  # Convert enum to string
        else:
            circuit_breaker_state = 'disabled'
    except Exception as e:
        logger.warning(f"Traffic Plugin health check failed: {e}")
        traffic_ok = False
        circuit_breaker_state = 'error'

    # Determine overall status
    if valhalla_ok and traffic_ok:
        status = "healthy"
    elif valhalla_ok:
        status = "degraded"  # Can route, but without traffic
    else:
        status = "unhealthy"  # Cannot route at all

    return HealthResponse(
        status=status,
        service=settings.service_name,
        version=settings.service_version,
        valhalla_connected=valhalla_ok,
        traffic_plugin_connected=traffic_ok,
        circuit_breaker_state=str(circuit_breaker_state),
        timestamp=datetime.utcnow().isoformat(),
    )


@app.post("/route/live", response_model=TrafficRouteResponse)
async def route_with_live_traffic(request: RouteRequest):
    """
    Get route with real-time traffic-adjusted ETA

    **Resilience:**
    - If Traffic Plugin is unavailable, returns route without traffic (degraded mode)
    - Circuit breaker prevents cascading failures
    - Automatic retries on transient failures

    **Traffic control:**
    - Set `with_traffic: false` to disable traffic adjustments
    - Set `with_traffic: true` to enable traffic adjustments (default)
    """
    try:
        # Check if traffic is disabled by flag
        if not request.with_traffic:
            logger.info("Traffic disabled by request flag (with_traffic=false)")
            result = await route_processor.route_without_traffic(request.dict())
            return result

        # ⭐ NEW: Try traffic-aware routing with graceful degradation
        try:
            result = await route_processor.route_with_traffic(request.dict())
            return result

        except CircuitBreakerOpenError as e:
            # Circuit breaker is OPEN - Traffic Plugin is down
            logger.warning(
                f"Circuit breaker OPEN: {e}. Falling back to route without traffic."
            )
            result = await route_processor.route_without_traffic(request.dict())
            return result

    except httpx.HTTPError as e:
        logger.error(f"HTTP error during routing: {e}")
        raise HTTPException(status_code=502, detail=f"Upstream service error: {e}")
    except Exception as e:
        logger.error(f"Error processing route: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/route/avoid-incidents", response_model=TrafficRouteResponse)
async def route_avoiding_incidents(request: RouteRequest):
    """
    Get route that actively avoids traffic incidents

    **Graceful degradation:**
    - If Traffic Plugin unavailable, returns normal route
    """
    try:
        result = await route_processor.route_avoiding_incidents(request.dict())
        return result
    except CircuitBreakerOpenError:
        logger.warning("Circuit breaker OPEN. Returning normal route (no incident avoidance).")
        result = await route_processor.route_without_traffic(request.dict())
        return result
    except httpx.HTTPError as e:
        logger.error(f"HTTP error during routing: {e}")
        raise HTTPException(status_code=502, detail=f"Upstream service error: {e}")
    except Exception as e:
        logger.error(f"Error processing route: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/route/alternatives", response_model=AlternativeRoutesResponse)
async def get_alternative_routes(request: RouteRequest):
    """
    Get multiple route alternatives with traffic comparison

    **Graceful degradation:**
    - If Traffic Plugin unavailable, returns routes without traffic data
    """
    try:
        result = await route_processor.get_alternatives_with_traffic(request.dict())
        return result
    except CircuitBreakerOpenError:
        logger.warning("Circuit breaker OPEN. Returning alternatives without traffic.")
        # Return routes without traffic comparison
        result = await route_processor.get_alternatives_without_traffic(request.dict())
        return result
    except httpx.HTTPError as e:
        logger.error(f"HTTP error during routing: {e}")
        raise HTTPException(status_code=502, detail=f"Upstream service error: {e}")
    except Exception as e:
        logger.error(f"Error processing alternatives: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/regions")
async def list_regions():
    """List supported regions"""
    return {
        "regions": [
            {
                "id": "singapore",
                "name": "Singapore",
                "status": "active",
                "features": ["traffic", "erp", "incidents"]
            }
        ]
    }


@app.get("/architecture/info")
async def architecture_info():
    """
    Get information about the SOLID architecture implementation

    Shows which providers are active and their implementation classes
    """
    return {
        "architecture": "SOLID (Single Responsibility, Open/Closed, Liskov Substitution, Interface Segregation, Dependency Inversion)",
        "version": "2.0-refactored",
        "integration_mode": "API-only (loosely coupled)",
        "circuit_breaker": {
            "enabled": getattr(settings, 'circuit_breaker_enabled', True),
            "failure_threshold": getattr(settings, 'circuit_breaker_failure_threshold', 5),
            "timeout_seconds": getattr(settings, 'circuit_breaker_timeout_seconds', 60)
        },
        "retry_policy": {
            "attempts": getattr(settings, 'api_retry_attempts', 3),
            "backoff_seconds": getattr(settings, 'api_retry_backoff_seconds', 1)
        },
        "services": {
            "valhalla": settings.valhalla_url,
            "traffic_plugin": settings.traffic_plugin_url
        }
    }


# ── Helper Functions ──────────────────────────────────────────────────────────


async def _check_service(url: str, timeout: int = 5) -> bool:
    """
    Check if a service is reachable

    Args:
        url: Service URL to check
        timeout: Request timeout in seconds

    Returns:
        True if service is reachable, False otherwise
    """
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(url)
            return response.status_code == 200
    except Exception:
        return False


# ── Main Entry Point ──────────────────────────────────────────────────────────


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main_refactored:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
        log_level=settings.log_level.lower()
    )
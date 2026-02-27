"""
Traffic Plugin API Client - Loosely Coupled Integration
Handles communication with Traffic Plugin service with retries, circuit breaker, and fallbacks
"""

import logging
import httpx
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from enum import Enum

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Too many failures, stop calling
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitBreaker:
    """
    Circuit Breaker pattern implementation
    Prevents cascading failures when Traffic Plugin is down
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        timeout_seconds: int = 60,
        success_threshold: int = 2
    ):
        self.failure_threshold = failure_threshold
        self.timeout_seconds = timeout_seconds
        self.success_threshold = success_threshold

        self.failure_count = 0
        self.success_count = 0
        self.state = CircuitState.CLOSED
        self.last_failure_time: Optional[datetime] = None

    def call(self, func, *args, **kwargs):
        """Execute function with circuit breaker protection"""

        # If circuit is OPEN, check if timeout passed
        if self.state == CircuitState.OPEN:
            if self._should_attempt_reset():
                logger.info("Circuit breaker: Attempting reset (HALF_OPEN)")
                self.state = CircuitState.HALF_OPEN
            else:
                raise CircuitBreakerOpenError(
                    f"Circuit breaker OPEN. Service unavailable. "
                    f"Retry after {self._time_until_retry()}s"
                )

        try:
            # Execute the function
            result = func(*args, **kwargs)

            # Success!
            self._on_success()
            return result

        except Exception as e:
            # Failure!
            self._on_failure()
            raise e

    def _on_success(self):
        """Handle successful call"""
        self.failure_count = 0

        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.success_threshold:
                logger.info("Circuit breaker: Service recovered (CLOSED)")
                self.state = CircuitState.CLOSED
                self.success_count = 0

    def _on_failure(self):
        """Handle failed call"""
        self.failure_count += 1
        self.last_failure_time = datetime.utcnow()

        if self.failure_count >= self.failure_threshold:
            logger.warning(
                f"Circuit breaker: Too many failures ({self.failure_count}) - OPENING"
            )
            self.state = CircuitState.OPEN
            self.success_count = 0

    def _should_attempt_reset(self) -> bool:
        """Check if enough time passed to try calling service again"""
        if not self.last_failure_time:
            return True

        elapsed = (datetime.utcnow() - self.last_failure_time).total_seconds()
        return elapsed >= self.timeout_seconds

    def _time_until_retry(self) -> int:
        """Seconds until circuit breaker will attempt reset"""
        if not self.last_failure_time:
            return 0

        elapsed = (datetime.utcnow() - self.last_failure_time).total_seconds()
        remaining = max(0, self.timeout_seconds - elapsed)
        return int(remaining)


class CircuitBreakerOpenError(Exception):
    """Raised when circuit breaker is OPEN"""
    pass


class TrafficPluginClient:
    """
    HTTP client for Traffic Plugin API

    Features:
    - ✅ Configurable base URL (works locally or in production)
    - ✅ Automatic retries with exponential backoff
    - ✅ Circuit breaker to prevent cascading failures
    - ✅ Graceful degradation (returns empty data if plugin down)
    - ✅ Request timeouts
    - ✅ Structured logging
    """

    def __init__(
        self,
        base_url: str,
        timeout_seconds: int = 10,
        retry_attempts: int = 3,
        retry_backoff_seconds: float = 1.0,
        circuit_breaker_enabled: bool = True,
        circuit_breaker_failure_threshold: int = 5,
        circuit_breaker_timeout_seconds: int = 60
    ):
        """
        Initialize Traffic Plugin client

        Args:
            base_url: Traffic Plugin URL (e.g., http://traffic-plugin:8000)
            timeout_seconds: Request timeout
            retry_attempts: Number of retries on failure
            retry_backoff_seconds: Initial backoff between retries
            circuit_breaker_enabled: Enable circuit breaker pattern
            circuit_breaker_failure_threshold: Failures before opening circuit
            circuit_breaker_timeout_seconds: Seconds before attempting reset
        """
        self.base_url = base_url.rstrip('/')
        self.timeout_seconds = timeout_seconds
        self.retry_attempts = retry_attempts
        self.retry_backoff_seconds = retry_backoff_seconds

        # HTTP client (reuse connections)
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            limits=httpx.Limits(max_keepalive_connections=20, max_connections=100)
        )

        # Circuit breaker (optional)
        self.circuit_breaker_enabled = circuit_breaker_enabled
        if circuit_breaker_enabled:
            self.circuit_breaker = CircuitBreaker(
                failure_threshold=circuit_breaker_failure_threshold,
                timeout_seconds=circuit_breaker_timeout_seconds
            )

        logger.info(f"Traffic Plugin client initialized: {base_url}")

    async def get_incidents(self) -> List[Dict[str, Any]]:
        """
        Get all current traffic incidents

        Returns:
            List of incident dicts (empty list if plugin unavailable)
        """
        try:
            response = await self._request("GET", "/api/v1/traffic/incidents")
            return response.get("incidents", [])
        except Exception as e:
            logger.warning(f"Failed to fetch incidents from Traffic Plugin: {e}")
            return []  # Graceful degradation

    async def get_incidents_along_route(self, polyline: str) -> List[Dict[str, Any]]:
        """
        Get incidents along a specific route

        Args:
            polyline: Encoded route polyline

        Returns:
            List of incidents affecting the route (empty if plugin unavailable)
        """
        try:
            response = await self._request(
                "POST",
                "/api/v1/traffic/impact",
                json={"polyline": polyline}
            )
            return response.get("incidents", [])
        except Exception as e:
            logger.warning(f"Failed to fetch route incidents from Traffic Plugin: {e}")
            return []  # Graceful degradation

    async def get_speed_bands(self) -> List[Dict[str, Any]]:
        """
        Get all current speed band data

        Returns:
            List of speed band dicts (empty list if plugin unavailable)
        """
        try:
            response = await self._request("GET", "/api/v1/traffic/speed-bands")
            return response.get("speed_bands", [])
        except Exception as e:
            logger.warning(f"Failed to fetch speed bands from Traffic Plugin: {e}")
            return []  # Graceful degradation

    async def get_speed_factor(self, road_name: str) -> Optional[float]:
        """
        Get speed factor for a specific road

        Args:
            road_name: Name of the road

        Returns:
            Speed factor (0.0-1.0) or None if unavailable
        """
        try:
            response = await self._request(
                "POST",
                "/api/v1/traffic/speed-factor",
                json={"road_name": road_name}
            )
            return response.get("speed_factor")
        except Exception as e:
            logger.debug(f"Failed to fetch speed factor for {road_name}: {e}")
            return None  # Graceful degradation

    async def get_travel_times(self) -> List[Dict[str, Any]]:
        """
        Get all expressway travel times

        Returns:
            List of travel time dicts (empty list if plugin unavailable)
        """
        try:
            response = await self._request("GET", "/api/v1/traffic/travel-times")
            return response.get("travel_times", [])
        except Exception as e:
            logger.warning(f"Failed to fetch travel times from Traffic Plugin: {e}")
            return []  # Graceful degradation

    async def get_travel_time_estimate(
        self,
        polyline: str,
        base_time: int
    ) -> Optional[Dict[str, Any]]:
        """
        Get travel time estimate for a route

        Args:
            polyline: Encoded route polyline
            base_time: Base travel time in seconds

        Returns:
            Estimate dict or None if unavailable
        """
        try:
            response = await self._request(
                "POST",
                "/api/v1/traffic/travel-times/estimate",
                json={"polyline": polyline, "base_time": base_time}
            )
            return response
        except Exception as e:
            logger.warning(f"Failed to fetch travel time estimate: {e}")
            return None  # Graceful degradation

    async def health_check(self) -> Dict[str, Any]:
        """
        Check if Traffic Plugin is healthy

        Returns:
            Health status dict
        """
        try:
            response = await self._request("GET", "/health", timeout=5)
            return {
                "status": "healthy",
                "plugin_status": response.get("status"),
                "cache_stats": response.get("cache_stats", {})
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e)
            }

    async def _request(
        self,
        method: str,
        path: str,
        timeout: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Make HTTP request with retries and circuit breaker

        Args:
            method: HTTP method (GET, POST, etc.)
            path: API path (e.g., /api/v1/traffic/incidents)
            timeout: Optional timeout override
            **kwargs: Additional httpx request kwargs

        Returns:
            Response JSON dict

        Raises:
            CircuitBreakerOpenError: Circuit breaker is open
            httpx.HTTPError: Request failed after retries
        """
        url = f"{self.base_url}{path}"
        request_timeout = timeout or self.timeout_seconds

        async def _do_request():
            """Execute request with retries"""
            last_exception = None

            for attempt in range(1, self.retry_attempts + 1):
                try:
                    logger.debug(f"Traffic Plugin request: {method} {url} (attempt {attempt})")

                    response = await self.client.request(
                        method,
                        url,
                        timeout=request_timeout,
                        **kwargs
                    )
                    response.raise_for_status()

                    logger.debug(f"Traffic Plugin response: {response.status_code}")
                    return response.json()

                except httpx.HTTPError as e:
                    last_exception = e
                    logger.warning(
                        f"Traffic Plugin request failed (attempt {attempt}/{self.retry_attempts}): {e}"
                    )

                    # Don't retry on 4xx errors (client errors)
                    if hasattr(e, 'response') and e.response and 400 <= e.response.status_code < 500:
                        raise

                    # Exponential backoff before retry
                    if attempt < self.retry_attempts:
                        backoff = self.retry_backoff_seconds * (2 ** (attempt - 1))
                        logger.debug(f"Retrying after {backoff}s...")
                        import asyncio
                        await asyncio.sleep(backoff)

            # All retries exhausted
            raise last_exception

        # Check circuit breaker state before making request
        if self.circuit_breaker_enabled:
            # If circuit is OPEN, check if timeout passed
            if self.circuit_breaker.state == CircuitState.OPEN:
                if self.circuit_breaker._should_attempt_reset():
                    logger.info("Circuit breaker: Attempting reset (HALF_OPEN)")
                    self.circuit_breaker.state = CircuitState.HALF_OPEN
                else:
                    raise CircuitBreakerOpenError(
                        f"Circuit breaker OPEN. Service unavailable. "
                        f"Retry after {self.circuit_breaker._time_until_retry()}s"
                    )

        # Execute request with retries
        try:
            result = await _do_request()
            # Success - update circuit breaker
            if self.circuit_breaker_enabled:
                self.circuit_breaker._on_success()
            return result
        except Exception as e:
            # Failure - update circuit breaker
            if self.circuit_breaker_enabled:
                self.circuit_breaker._on_failure()
            raise e

    async def close(self):
        """Close HTTP client"""
        await self.client.aclose()
        logger.info("Traffic Plugin client closed")


# ============================================================================
# Singleton instance (initialized in main.py during startup)
# ============================================================================

_traffic_plugin_client: Optional[TrafficPluginClient] = None


def init_traffic_plugin_client(
    base_url: str,
    timeout_seconds: int = 10,
    retry_attempts: int = 3,
    retry_backoff_seconds: float = 1.0,
    circuit_breaker_enabled: bool = True,
    circuit_breaker_failure_threshold: int = 5,
    circuit_breaker_timeout_seconds: int = 60
) -> TrafficPluginClient:
    """Initialize global Traffic Plugin client"""
    global _traffic_plugin_client

    _traffic_plugin_client = TrafficPluginClient(
        base_url=base_url,
        timeout_seconds=timeout_seconds,
        retry_attempts=retry_attempts,
        retry_backoff_seconds=retry_backoff_seconds,
        circuit_breaker_enabled=circuit_breaker_enabled,
        circuit_breaker_failure_threshold=circuit_breaker_failure_threshold,
        circuit_breaker_timeout_seconds=circuit_breaker_timeout_seconds
    )

    return _traffic_plugin_client


def get_traffic_plugin_client() -> TrafficPluginClient:
    """Get global Traffic Plugin client"""
    if _traffic_plugin_client is None:
        raise RuntimeError("Traffic Plugin client not initialized. Call init_traffic_plugin_client() first.")
    return _traffic_plugin_client


async def close_traffic_plugin_client():
    """Close global Traffic Plugin client"""
    global _traffic_plugin_client
    if _traffic_plugin_client:
        await _traffic_plugin_client.close()
        _traffic_plugin_client = None

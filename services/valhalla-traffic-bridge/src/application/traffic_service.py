"""
Traffic Service (Application Layer)

Orchestrates traffic data providers to calculate traffic-aware routes.

SOLID Principles:
- Single Responsibility: Orchestrates traffic calculation workflow
- Dependency Inversion: Depends on interfaces, not concrete implementations
- Open/Closed: Extensible without modification (inject different providers)
"""

import logging
from typing import Dict, List

from src.domain.interfaces import (
    TrafficIncidentProvider,
    TrafficSpeedProvider,
    TrafficEstimateProvider,
    TrafficDataCombiner,
)

logger = logging.getLogger(__name__)


class TrafficService:
    """
    High-level traffic service.

    Uses dependency injection - doesn't care about concrete implementations!
    Can work with Singapore LTA, NYC DOT, Google Traffic, etc.
    """

    def __init__(
        self,
        incident_provider: TrafficIncidentProvider,
        speed_provider: TrafficSpeedProvider,
        estimate_provider: TrafficEstimateProvider,
        data_combiner: TrafficDataCombiner,
    ):
        """
        Initialize traffic service with injected dependencies.

        Args:
            incident_provider: Provides traffic incidents
            speed_provider: Provides real-time speeds
            estimate_provider: Provides travel time estimates (detects expressways internally)
            data_combiner: Combines multiple data sources
        """
        self._incident_provider = incident_provider
        self._speed_provider = speed_provider
        self._estimate_provider = estimate_provider
        self._data_combiner = data_combiner

    async def calculate_traffic_cost(
        self,
        polyline: str,
        base_time: float,
        route_data: Dict
    ) -> Dict:
        """
        Calculate traffic-adjusted cost for route.

        This is the main use case that orchestrates all providers.

        Args:
            polyline: Encoded route polyline
            base_time: Base travel time from Valhalla (seconds)
            route_data: Route data with road names

        Returns:
            {
                "base_time": float,
                "adjusted_time": float,
                "delay": float,
                "delay_percent": float,
                "speed_factor": float,
                "congestion_level": str,
                "incidents_count": int,
                "incidents": list,
                "confidence": float,
                "data_sources": dict
            }
        """
        # Step 1: Fetch incidents
        incidents = await self._incident_provider.get_incidents(polyline)

        # Step 2: Get expressway estimates (provider detects expressways internally)
        expressway_info = await self._estimate_provider.get_estimates(route_data)

        # Step 3: Get traffic data based on route composition
        data_sources = {
            "incidents": len(incidents) > 0,
            "speed_bands": False,
            "travel_times": expressway_info.get("data_available", False)
        }

        if expressway_info.get("expressway_count", 0) > 0:
            # Route has expressways - use combined approach
            logger.info(f"Route has {expressway_info['expressway_count']} expressway segments")

            # Get speed data for regular roads
            speed_info = await self._speed_provider.get_speeds(route_data)
            data_sources["speed_bands"] = speed_info.get("data_available", False)

            # Combine both sources
            combined_speed_info = self._data_combiner.combine_sources(
                expressway_info,
                speed_info,
                route_data
            )

        else:
            # No expressways - use only speed bands
            logger.info("Route has no expressways, using speed bands only")
            combined_speed_info = await self._speed_provider.get_speeds(route_data)
            data_sources["speed_bands"] = combined_speed_info.get("data_available", False)

        # Step 4: Calculate delays
        incident_delay = self._calculate_incident_delay(incidents, base_time)
        speed_delay = self._calculate_speed_delay(combined_speed_info, base_time)

        total_delay = incident_delay + speed_delay
        adjusted_time = base_time + total_delay

        # Step 5: Calculate overall confidence
        confidence = combined_speed_info.get("confidence", 0.5)

        return {
            "base_time": base_time,
            "adjusted_time": adjusted_time,
            "delay": total_delay,
            "delay_percent": (total_delay / base_time * 100) if base_time > 0 else 0,
            "speed_factor": combined_speed_info.get("avg_speed_factor", 1.0),
            "congestion_level": combined_speed_info.get("congestion_level", "unknown"),
            "incidents_count": len(incidents),
            "incidents": incidents,
            "confidence": confidence,
            "data_sources": data_sources,
        }

    def _calculate_incident_delay(self, incidents: List[Dict], base_time: float) -> float:
        """
        Calculate delay caused by incidents.

        Args:
            incidents: List of incidents along route
            base_time: Base travel time

        Returns:
            Additional delay in seconds
        """
        if not incidents:
            return 0.0

        # Different incident types cause different delays
        incident_penalties = {
            "Accident": 300,  # 5 minutes
            "Heavy Traffic": 120,  # 2 minutes
            "Vehicle breakdown": 60,  # 1 minute
            "Roadwork": 90,  # 1.5 minutes
            "Road Block": 600,  # 10 minutes
        }

        total_delay = 0.0
        for incident in incidents:
            incident_type = incident.get("type", "Unknown")
            severity = incident.get("severity", 1)
            penalty = incident_penalties.get(incident_type, 60)
            total_delay += penalty * (severity / 3.0)  # Scale by severity

        # Cap at 50% of base time
        return min(total_delay, base_time * 0.5)

    def _calculate_speed_delay(self, speed_info: Dict, base_time: float) -> float:
        """
        Calculate delay caused by traffic speeds.

        Args:
            speed_info: Speed information from provider
            base_time: Base travel time

        Returns:
            Additional delay in seconds
        """
        if not speed_info.get("data_available"):
            return 0.0

        speed_factor = speed_info.get("avg_speed_factor", 1.0)

        # If speed is slower than expected, add delay
        if speed_factor < 1.0:
            # time = distance / speed
            # If speed is 50% (factor=0.5), time doubles
            # delay = (1/speed_factor - 1) * base_time
            delay = (1.0 / speed_factor - 1.0) * base_time
            return delay
        else:
            return 0.0

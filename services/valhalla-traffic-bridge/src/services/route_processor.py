"""
Route Processor

Orchestrates routing with Valhalla and traffic integration.

REFACTORED: Now uses TrafficPluginClient with circuit breaker for resilience.
"""

import logging
import math
from datetime import datetime
from typing import Dict, List

import httpx

from src.config import settings
from src.models import (
    TrafficRouteResponse,
    TrafficInfo,
    NearbyIncident,
    AlternativeRoutesResponse,
    RouteComparison,
)
from src.services.cost_calculator import TrafficCostCalculator

# ⭐ NEW: Import circuit breaker client
from src.integrations.traffic_plugin_client import (
    get_traffic_plugin_client,
    CircuitBreakerOpenError
)

logger = logging.getLogger(__name__)


class RouteProcessor:
    """Process routes with traffic integration."""

    def __init__(
        self,
        valhalla_url: str,
        traffic_api_url: str,
        cost_calculator: TrafficCostCalculator,
    ):
        self.valhalla_url = valhalla_url
        self.traffic_api_url = traffic_api_url
        self.cost_calculator = cost_calculator

    async def route_with_traffic(self, request: Dict) -> TrafficRouteResponse:
        """
        Get route from Valhalla and adjust ETA based on traffic.

        Steps:
        1. Call Valhalla /route endpoint
        2. Extract route polyline and base ETA
        3. Fetch traffic data for route
        4. Calculate adjusted ETA
        5. Return enhanced response
        """
        # Step 1: Get base route from Valhalla
        base_route = await self._get_valhalla_route(request)

        # Step 2: Extract route info
        leg = base_route["trip"]["legs"][0]
        polyline = leg["shape"]
        base_time = leg["summary"]["time"]  # seconds

        # Step 3: Calculate traffic cost (pass route data for road name matching)
        traffic_cost = await self.cost_calculator.calculate_route_traffic_cost(
            polyline, base_time, route_data=base_route
        )

        # Step 4: Build traffic info
        traffic_info = TrafficInfo(
            base_eta_seconds=base_time,
            adjusted_eta_seconds=traffic_cost["adjusted_time"],
            delay_seconds=traffic_cost["delay"],
            delay_percent=traffic_cost["delay_percent"],
            incidents_count=traffic_cost["incidents_count"],
            avg_speed_factor=traffic_cost["speed_factor"],
            congestion_level=traffic_cost["congestion_level"],
            confidence=traffic_cost["confidence"],
            data_sources=traffic_cost.get("data_sources"),
        )

        # Step 5: Update route time
        base_route["trip"]["legs"][0]["summary"]["time"] = int(
            traffic_cost["adjusted_time"]
        )
        base_route["trip"]["summary"]["time"] = int(traffic_cost["adjusted_time"])

        # Step 6: Build nearby incidents list
        nearby_incidents = [
            NearbyIncident(**incident) for incident in traffic_cost["incidents"]
        ]

        return TrafficRouteResponse(
            trip=base_route["trip"],
            traffic_adjusted=True,
            traffic_info=traffic_info,
            nearby_incidents=nearby_incidents,
            timestamp=datetime.utcnow().isoformat(),
        )

    async def route_without_traffic(self, request: Dict) -> TrafficRouteResponse:
        """
        Get route from Valhalla WITHOUT traffic adjustments.

        Returns route with static speeds only (no traffic data applied).
        """
        # Get base route from Valhalla
        base_route = await self._get_valhalla_route(request)

        # Extract route info
        leg = base_route["trip"]["legs"][0]
        base_time = leg["summary"]["time"]  # seconds

        # Create traffic info showing traffic is disabled
        traffic_info = TrafficInfo(
            base_eta_seconds=base_time,
            adjusted_eta_seconds=base_time,  # Same as base (no adjustment)
            delay_seconds=0.0,  # No delay
            delay_percent=0.0,  # No delay
            incidents_count=0,
            avg_speed_factor=1.0,  # Normal speed
            congestion_level="unknown",  # Not calculated
            confidence=0.0,  # No traffic data used
        )

        return TrafficRouteResponse(
            trip=base_route["trip"],
            traffic_adjusted=False,  # Traffic was NOT applied
            traffic_info=traffic_info,
            nearby_incidents=[],
            timestamp=datetime.utcnow().isoformat(),
        )

    async def route_avoiding_incidents(self, request: Dict) -> TrafficRouteResponse:
        """
        Get route that avoids major traffic incidents.

        Steps:
        1. Fetch active incidents
        2. Build avoid polygons around major incidents
        3. Add to Valhalla request
        4. Get route with traffic
        """
        # Step 1: Fetch active incidents (all incidents, not just along route)
        incidents = await self._fetch_all_incidents()

        # Step 2: Build avoid polygons
        avoid_polygons = self._build_avoid_polygons(incidents)

        # Step 3: Add to request
        if avoid_polygons:
            request["avoid_polygons"] = avoid_polygons
            logger.info(f"Avoiding {len(avoid_polygons)} incident zones")

        # Step 4: Get route with traffic
        result = await self.route_with_traffic(request)
        result.avoided_incidents = len(avoid_polygons)

        return result

    async def get_alternatives_with_traffic(
        self, request: Dict
    ) -> AlternativeRoutesResponse:
        """
        Generate alternative routes and compare traffic.

        Alternatives:
        1. Primary: Fastest with traffic (default)
        2. Alt 1: Avoid highways (use arterial roads)
        3. Alt 2: Shortest distance

        Returns best route based on traffic-adjusted time.
        """
        routes = []

        # Route 1: Primary (default Valhalla routing)
        try:
            primary = await self.route_with_traffic(request)
            routes.append(("primary", primary))
        except Exception as e:
            logger.warning(f"Primary route failed: {e}")

        # Route 2: Avoid highways
        try:
            alt1_request = request.copy()
            alt1_request["costing_options"] = alt1_request.get(
                "costing_options", {}
            )
            if "auto" not in alt1_request["costing_options"]:
                alt1_request["costing_options"]["auto"] = {}
            alt1_request["costing_options"]["auto"]["use_highways"] = 0.3
            alt1 = await self.route_with_traffic(alt1_request)
            routes.append(("avoid_highways", alt1))
        except Exception as e:
            logger.warning(f"Avoid highways route failed: {e}")

        # Route 3: Shortest distance
        try:
            alt2_request = request.copy()
            alt2_request["costing_options"] = alt2_request.get(
                "costing_options", {}
            )
            if "auto" not in alt2_request["costing_options"]:
                alt2_request["costing_options"]["auto"] = {}
            alt2_request["costing_options"]["auto"]["shortest"] = True
            alt2 = await self.route_with_traffic(alt2_request)
            routes.append(("shortest", alt2))
        except Exception as e:
            logger.warning(f"Shortest route failed: {e}")

        if not routes:
            raise Exception("All route alternatives failed")

        # Sort by traffic-adjusted time (fastest first)
        routes.sort(key=lambda r: r[1].traffic_info.adjusted_eta_seconds)

        # Build comparison
        comparison = []
        for route_id, route in routes:
            leg = route.trip["legs"][0]
            comparison.append(
                RouteComparison(
                    route_id=route_id,
                    eta_seconds=route.traffic_info.adjusted_eta_seconds,
                    distance_meters=leg["summary"]["length"] * 1000,  # km to m
                    incidents_count=route.traffic_info.incidents_count,
                    congestion_level=route.traffic_info.congestion_level,
                    is_recommended=(route_id == routes[0][0]),
                )
            )

        # Calculate time savings
        fastest_time = routes[0][1].traffic_info.adjusted_eta_seconds
        slowest_time = routes[-1][1].traffic_info.adjusted_eta_seconds
        time_savings = slowest_time - fastest_time

        return AlternativeRoutesResponse(
            recommended=routes[0][1],
            alternatives=[r[1] for r in routes[1:]],
            comparison=comparison,
            time_savings_seconds=time_savings,
            timestamp=datetime.utcnow().isoformat(),
        )

    async def _get_valhalla_route(self, request: Dict) -> Dict:
        """Call Valhalla routing API."""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.valhalla_url}/route", json=request
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            logger.error(f"Valhalla routing failed: {e}")
            raise

    async def _fetch_all_incidents(self) -> List[Dict]:
        """Fetch all active traffic incidents using circuit breaker client."""
        try:
            client = get_traffic_plugin_client()
            incidents = await client.get_incidents()
            return incidents
        except CircuitBreakerOpenError:
            logger.info("Circuit breaker OPEN - skipping incident fetch (fast-fail)")
            return []
        except Exception as e:
            logger.warning(f"Failed to fetch incidents: {e}")
            return []

    def _build_avoid_polygons(self, incidents: List[Dict]) -> List[Dict]:
        """
        Build avoid polygons around major incidents.

        Strategy:
        - Accident: 200m radius
        - Road Block: 300m radius
        - Heavy Traffic: 150m radius
        - Other: 100m radius
        """
        polygons = []

        radius_map = {
            "Accident": 200,
            "Road Block": 300,
            "Heavy Traffic": 150,
        }

        for incident in incidents:
            incident_type = incident.get("Type", "")

            # Only avoid major incidents
            if incident_type not in ["Accident", "Road Block", "Heavy Traffic"]:
                continue

            lat = incident.get("Latitude")
            lon = incident.get("Longitude")

            if not lat or not lon:
                continue

            radius_m = radius_map.get(incident_type, 100)
            polygon = self._create_circle_polygon(lat, lon, radius_m)

            polygons.append({
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [polygon],
                },
                "properties": {
                    "incident_type": incident_type,
                    "message": incident.get("Message", ""),
                },
            })

        return polygons

    def _create_circle_polygon(
        self, lat: float, lon: float, radius_m: float, num_points: int = 12
    ) -> List[List[float]]:
        """
        Create circular polygon around a point.

        Args:
            lat, lon: Center point
            radius_m: Radius in meters
            num_points: Number of polygon vertices

        Returns:
            List of [lon, lat] coordinates (GeoJSON format)
        """
        # Approximate degrees per meter at given latitude
        meters_per_degree_lat = 111000
        meters_per_degree_lon = 111000 * math.cos(math.radians(lat))

        radius_deg_lat = radius_m / meters_per_degree_lat
        radius_deg_lon = radius_m / meters_per_degree_lon

        points = []
        for i in range(num_points + 1):  # +1 to close polygon
            angle = (i / num_points) * 2 * math.pi
            point_lon = lon + radius_deg_lon * math.cos(angle)
            point_lat = lat + radius_deg_lat * math.sin(angle)
            points.append([point_lon, point_lat])

        return points

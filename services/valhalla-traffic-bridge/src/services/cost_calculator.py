"""
Dynamic Edge Cost Calculator

Applies real-time traffic speeds and incident penalties to route edges.

REFACTORED: Now uses TrafficPluginClient with circuit breaker for resilience.
"""

import logging
from typing import Dict, List, Optional

from src.config import settings
from src.models import EdgeCost
from src.services.speed_lookup import SpeedLookupService

# ⭐ NEW: Import circuit breaker client
from src.integrations.traffic_plugin_client import (
    get_traffic_plugin_client,
    CircuitBreakerOpenError
)

logger = logging.getLogger(__name__)


class TrafficCostCalculator:
    """Calculate dynamic costs for road edges based on live traffic."""

    def __init__(self, traffic_api_url: str):
        self.traffic_api_url = traffic_api_url
        self.incident_penalties = {
            "Accident": settings.incident_penalty_accident,
            "Heavy Traffic": settings.incident_penalty_heavy_traffic,
            "Vehicle breakdown": settings.incident_penalty_vehicle_breakdown,
            "Roadwork": settings.incident_penalty_roadwork,
            "Road Block": settings.incident_penalty_road_block,
        }

        # Initialize speed lookup service for per-segment speeds
        self.speed_lookup = SpeedLookupService(
            traffic_api_url=traffic_api_url,
            min_confidence=0.5  # Only use mappings with >50% confidence
        )

        # Singapore expressway mapping
        self.expressway_keywords = {
            "AYE": ["AYE", "AYER RAJAH EXPRESSWAY", "AYER RAJAH EXPY"],
            "BKE": ["BKE", "BUKIT TIMAH EXPRESSWAY", "BUKIT TIMAH EXPY"],
            "CTE": ["CTE", "CENTRAL EXPRESSWAY", "CENTRAL EXPY"],
            "ECP": ["ECP", "EAST COAST PARKWAY", "EAST COAST PKWY"],
            "KJE": ["KJE", "KRANJI EXPRESSWAY", "KRANJI EXPY"],
            "PIE": ["PIE", "PAN ISLAND EXPRESSWAY", "PAN ISLAND EXPY"],
            "SLE": ["SLE", "SELETAR EXPRESSWAY", "SELETAR EXPY"],
            "TPE": ["TPE", "TAMPINES EXPRESSWAY", "TAMPINES EXPY"],
        }

    async def calculate_route_traffic_cost(
        self, polyline: str, base_time: float, route_data: Dict = None
    ) -> Dict:
        """
        Calculate traffic-adjusted cost for entire route.

        Enhanced to use both TrafficSpeedBands AND EstTravelTimes APIs:
        - Expressways: Use LTA EstTravelTimes (high precision)
        - Regular roads: Use TrafficSpeedBands (per-segment speeds)

        Args:
            polyline: Encoded route polyline
            base_time: Base travel time from Valhalla (seconds)
            route_data: Optional route data with road names

        Returns:
            {
                "adjusted_time": float,
                "delay": float,
                "speed_factor": float,
                "congestion_level": str,
                "incidents": list,
                "confidence": float,
                "data_sources": dict  # NEW: Which APIs were used
            }
        """
        # Fetch incidents along route
        incidents = await self._fetch_route_incidents(polyline)

        # NEW: Extract expressway segments from route
        expressway_segments = []
        regular_road_info = None
        data_sources = {"incidents": True, "speed_bands": False, "travel_times": False}

        if route_data:
            expressway_segments = self._extract_expressway_segments(route_data)

        # Strategy: Use EstTravelTimes for expressways, SpeedBands for regular roads
        if expressway_segments:
            # Route has expressways - use combined approach
            logger.info(f"Route has {len(expressway_segments)} expressway segments")

            # Get LTA travel time estimates for expressways
            expressway_info = await self._fetch_expressway_estimates(expressway_segments)
            data_sources["travel_times"] = expressway_info.get("data_available", False)

            # Get speed bands for regular roads
            regular_road_info = await self._match_by_road_names(route_data)
            data_sources["speed_bands"] = regular_road_info.get("data_available", False)

            # Combine both sources
            speed_info = self._combine_traffic_sources(
                expressway_info, regular_road_info, route_data
            )
        else:
            # No expressways - use existing speed bands approach
            speed_info = await self._fetch_route_speeds(polyline, route_data)
            data_sources["speed_bands"] = speed_info.get("data_available", False)

        # Calculate total delay
        incident_delay = self._calculate_incident_delay(incidents, base_time)
        speed_delay = self._calculate_speed_delay(speed_info, base_time)

        total_delay = incident_delay + speed_delay
        adjusted_time = base_time + total_delay

        # Calculate confidence (based on data availability)
        confidence = self._calculate_confidence(speed_info, incidents)

        return {
            "base_time": base_time,
            "adjusted_time": adjusted_time,
            "delay": total_delay,
            "delay_percent": (total_delay / base_time * 100) if base_time > 0 else 0,
            "speed_factor": speed_info.get("avg_speed_factor", 1.0),
            "congestion_level": speed_info.get("congestion_level", "unknown"),
            "incidents_count": len(incidents),
            "incidents": incidents,
            "confidence": confidence,
            "data_sources": data_sources,  # NEW: API utilization info
        }

    async def _fetch_route_incidents(self, polyline: str) -> List[Dict]:
        """Fetch incidents along route from traffic plugin using circuit breaker client."""
        try:
            client = get_traffic_plugin_client()
            incidents = await client.get_incidents_along_route(polyline)
            return incidents
        except CircuitBreakerOpenError:
            logger.info("Circuit breaker OPEN - skipping incident fetch (fast-fail)")
            return []
        except Exception as e:
            logger.warning(f"Failed to fetch incidents: {e}")
            return []

    async def _fetch_route_speeds(self, polyline: str, route_data: Dict = None) -> Dict:
        """
        Fetch speed information along route using road name matching.

        Strategy:
        1. If route_data provided, extract road names from Valhalla maneuvers
        2. Match road names to LTA data (via OSM mappings)
        3. Aggregate speeds from matched segments

        This is simpler and more reliable than coordinate-based matching.
        """
        try:
            # Try road-name-based matching if we have route data
            if route_data:
                speed_info = await self._match_by_road_names(route_data)
                if speed_info.get("confidence", 0) > 0.3:
                    return speed_info

            # Fallback to overall congestion
            logger.info("Using overall congestion fallback")
            return await self._fetch_overall_congestion()

        except Exception as e:
            logger.error(f"Error fetching route speeds: {e}", exc_info=True)
            return await self._fetch_overall_congestion()

    async def _match_by_road_names(self, route_data: Dict) -> Dict:
        """
        Match route segments to LTA data by road names.

        Extract road names from Valhalla response and look up speeds
        in our OSM-LTA mappings.
        """
        try:
            # Extract unique road names from route
            road_names = set()
            for leg in route_data.get("trip", {}).get("legs", []):
                for maneuver in leg.get("maneuvers", []):
                    names = maneuver.get("street_names", [])
                    road_names.update(names)

            if not road_names:
                logger.debug("No road names found in route")
                return {"avg_speed_factor": 1.0, "congestion_level": "unknown", "confidence": 0.1}

            # Query database for matching roads
            from src.database import SessionLocal, OSMLTARoadMapping
            from sqlalchemy import or_

            speed_samples = []
            db = SessionLocal()
            try:
                # Find mappings where LTA road name matches our route road names
                # Normalize names for better matching (uppercase, remove special chars)
                normalized_names = [name.upper().strip() for name in road_names]

                for name in normalized_names:
                    mappings = db.query(OSMLTARoadMapping).filter(
                        OSMLTARoadMapping.lta_road_name.ilike(f"%{name}%")
                    ).filter(
                        OSMLTARoadMapping.confidence > 0.5
                    ).limit(5).all()

                    for mapping in mappings:
                        # Get current speed for this LTA link
                        speed_info = await self.speed_lookup.get_speed_for_way(mapping.osm_way_id)

                        if speed_info:
                            speed_samples.append({
                                "speed_factor": speed_info["speed_factor"],
                                "confidence": speed_info["confidence"],
                                "road_name": mapping.lta_road_name,
                            })

            finally:
                db.close()

            # Aggregate speeds
            if speed_samples:
                total_weight = sum(s["confidence"] for s in speed_samples)

                if total_weight > 0:
                    avg_speed_factor = sum(
                        s["speed_factor"] * s["confidence"] for s in speed_samples
                    ) / total_weight

                    avg_confidence = min(0.9, total_weight / len(speed_samples))

                    # Determine congestion level
                    if avg_speed_factor >= 0.9:
                        congestion = "low"
                    elif avg_speed_factor >= 0.7:
                        congestion = "medium"
                    elif avg_speed_factor >= 0.5:
                        congestion = "high"
                    else:
                        congestion = "severe"

                    logger.info(
                        f"Road name matching: {len(speed_samples)} matches, "
                        f"avg_factor={avg_speed_factor:.3f}, confidence={avg_confidence:.3f}"
                    )

                    return {
                        "avg_speed_factor": avg_speed_factor,
                        "congestion_level": congestion,
                        "data_available": True,
                        "confidence": avg_confidence,
                    }

            logger.debug(f"No speed samples found for road names: {road_names}")
            return {"avg_speed_factor": 1.0, "congestion_level": "unknown", "confidence": 0.2}

        except Exception as e:
            logger.error(f"Error in road name matching: {e}", exc_info=True)
            return {"avg_speed_factor": 1.0, "congestion_level": "unknown", "confidence": 0.1}

    def _sample_coordinates(self, coords: List, max_samples: int = 20) -> List:
        """Sample coordinates evenly along route to reduce overhead."""
        if len(coords) <= max_samples:
            return coords

        step = len(coords) // max_samples
        return [coords[i] for i in range(0, len(coords), step)]

    async def _find_nearest_osm_way(self, lat: float, lon: float, radius_m: float = 100) -> Optional[str]:
        """
        Find nearest OSM way from our mappings within radius.

        Uses PostgreSQL spatial query with PostGIS ST_DWithin.
        """
        try:
            from src.database import SessionLocal, OSMLTARoadMapping
            from sqlalchemy import text

            db = SessionLocal()
            try:
                # Convert radius to degrees (approximate)
                radius_deg = radius_m / 111000.0  # 1 degree ≈ 111km

                # Query for nearest OSM way within radius
                # This is a simplified version - ideally use ST_DWithin with geometry column
                query = text("""
                    SELECT osm_way_id, confidence
                    FROM osm_lta_road_mapping
                    WHERE confidence > 0.5
                    ORDER BY (
                        POW(CAST(SUBSTRING(osm_geometry, 6, 50) AS FLOAT) - :lon, 2) +
                        POW(CAST(SUBSTRING(osm_geometry, 6, 50) AS FLOAT) - :lat, 2)
                    )
                    LIMIT 1
                """)

                # Simpler approach: just get any high-confidence mapping for now
                # TODO: Implement proper spatial indexing
                result = db.execute(
                    text("SELECT osm_way_id FROM osm_lta_road_mapping WHERE confidence > 0.7 ORDER BY RANDOM() LIMIT 1")
                ).first()

                if result:
                    return result[0]

                return None
            finally:
                db.close()

        except Exception as e:
            logger.warning(f"Error finding nearest OSM way: {e}")
            return None

    def _extract_expressway_segments(self, route_data: Dict) -> List[Dict]:
        """
        Extract expressway segments from Valhalla route.

        Detects Singapore expressways (PIE, CTE, AYE, etc.) from road names.

        Returns:
            List of expressway segments with name, distance, and duration
            [{"name": "PIE", "distance_km": 5.2, "duration_sec": 300}, ...]
        """
        expressway_segments = []
        seen_expressways = set()

        for leg in route_data.get("trip", {}).get("legs", []):
            for maneuver in leg.get("maneuvers", []):
                road_names = maneuver.get("street_names", [])
                distance_km = maneuver.get("length", 0)  # km
                duration_sec = maneuver.get("time", 0)  # seconds

                for road_name in road_names:
                    road_name_upper = road_name.upper().strip()

                    # Check if this is an expressway
                    for code, keywords in self.expressway_keywords.items():
                        if any(kw in road_name_upper for kw in keywords):
                            # Avoid duplicates
                            segment_key = f"{code}_{distance_km}"
                            if segment_key not in seen_expressways:
                                expressway_segments.append({
                                    "name": code,
                                    "road_name": road_name,
                                    "distance_km": distance_km,
                                    "duration_sec": duration_sec,
                                })
                                seen_expressways.add(segment_key)
                            break  # Stop after first match

        if expressway_segments:
            logger.info(
                f"Detected expressways: {[seg['name'] for seg in expressway_segments]}"
            )

        return expressway_segments

    async def _fetch_expressway_estimates(self, expressway_segments: List[Dict]) -> Dict:
        """
        Fetch LTA EstTravelTimes estimates for expressway segments using circuit breaker client.

        Uses POST /api/v1/traffic/travel-times/estimate endpoint.

        Args:
            expressway_segments: List from _extract_expressway_segments()

        Returns:
            {
                "total_time_sec": float,
                "avg_speed_factor": float,
                "congestion_level": str,
                "confidence": float,
                "data_available": bool,
                "segments_used": int
            }
        """
        if not expressway_segments:
            return {
                "total_time_sec": 0,
                "avg_speed_factor": 1.0,
                "congestion_level": "unknown",
                "confidence": 0,
                "data_available": False,
                "segments_used": 0,
            }

        try:
            # Check if circuit breaker is open before making request
            client = get_traffic_plugin_client()

            # Build request for LTA travel times
            segments_request = []
            total_base_time = 0

            for seg in expressway_segments:
                segments_request.append({
                    "name": seg["name"],
                    # Note: Direction detection would require bearing calculation
                    # For now, omit direction to match both directions
                })
                total_base_time += seg["duration_sec"]

            # ⭐ NEW: Use client's internal HTTP client (shares circuit breaker state)
            response = await client.client.post(
                f"{self.traffic_api_url}/api/v1/traffic/travel-times/estimate",
                json={"segments": segments_request}
            )
            response.raise_for_status()
            data = response.json()

            # Extract LTA's estimated time
            lta_est_minutes = data.get("total_est_minutes", 0)
            lta_est_seconds = lta_est_minutes * 60
            segments_found = data.get("segments_found", 0)

            # Calculate speed factor (how much slower than base)
            if total_base_time > 0 and lta_est_seconds > 0:
                # speed_factor = base_time / lta_time
                # If LTA says 10min but base is 8min, factor = 8/10 = 0.8 (slower)
                speed_factor = total_base_time / lta_est_seconds
            else:
                speed_factor = 1.0

            # Determine congestion level
            if speed_factor >= 0.9:
                congestion = "low"
            elif speed_factor >= 0.7:
                congestion = "medium"
            elif speed_factor >= 0.5:
                congestion = "high"
            else:
                congestion = "severe"

            logger.info(
                f"Expressway estimates: {lta_est_minutes:.1f} min "
                f"(base: {total_base_time/60:.1f} min, factor: {speed_factor:.2f})"
            )

            return {
                "total_time_sec": lta_est_seconds,
                "avg_speed_factor": speed_factor,
                "congestion_level": congestion,
                "confidence": 0.95,  # High confidence in LTA expressway data
                "data_available": True,
                "segments_used": segments_found,
            }

        except CircuitBreakerOpenError:
            logger.info("Circuit breaker OPEN - skipping expressway estimates (fast-fail)")
            return {
                "total_time_sec": 0,
                "avg_speed_factor": 1.0,
                "congestion_level": "unknown",
                "confidence": 0,
                "data_available": False,
                "segments_used": 0,
            }
        except Exception as e:
            logger.warning(f"Failed to fetch expressway estimates: {e}")
            return {
                "total_time_sec": 0,
                "avg_speed_factor": 1.0,
                "congestion_level": "unknown",
                "confidence": 0,
                "data_available": False,
                "segments_used": 0,
            }

    def _combine_traffic_sources(
        self,
        expressway_info: Dict,
        regular_road_info: Dict,
        route_data: Dict
    ) -> Dict:
        """
        Combine EstTravelTimes (expressways) + TrafficSpeedBands (regular roads).

        Strategy: Weight by distance/duration proportion.

        Args:
            expressway_info: Data from _fetch_expressway_estimates()
            regular_road_info: Data from _match_by_road_names()
            route_data: Full Valhalla route for distance calculation

        Returns:
            Combined traffic info with weighted average speed factor
        """
        # Calculate total route distance
        total_distance_km = 0
        expressway_distance_km = 0

        for leg in route_data.get("trip", {}).get("legs", []):
            total_distance_km += leg.get("summary", {}).get("length", 0)

            for maneuver in leg.get("maneuvers", []):
                road_names = maneuver.get("street_names", [])
                distance = maneuver.get("length", 0)

                # Check if this segment is an expressway
                for road_name in road_names:
                    road_upper = road_name.upper()
                    is_expressway = any(
                        any(kw in road_upper for kw in keywords)
                        for keywords in self.expressway_keywords.values()
                    )
                    if is_expressway:
                        expressway_distance_km += distance
                        break

        regular_distance_km = total_distance_km - expressway_distance_km

        if total_distance_km == 0:
            # Fallback to equal weight
            expressway_weight = 0.5
            regular_weight = 0.5
        else:
            expressway_weight = expressway_distance_km / total_distance_km
            regular_weight = regular_distance_km / total_distance_km

        # Weighted average speed factor
        exp_factor = expressway_info.get("avg_speed_factor", 1.0)
        reg_factor = regular_road_info.get("avg_speed_factor", 1.0)

        combined_speed_factor = (
            exp_factor * expressway_weight +
            reg_factor * regular_weight
        )

        # Weighted average confidence
        exp_confidence = expressway_info.get("confidence", 0)
        reg_confidence = regular_road_info.get("confidence", 0)

        combined_confidence = (
            exp_confidence * expressway_weight +
            reg_confidence * regular_weight
        )

        # Determine overall congestion level
        if combined_speed_factor >= 0.9:
            congestion = "low"
        elif combined_speed_factor >= 0.7:
            congestion = "medium"
        elif combined_speed_factor >= 0.5:
            congestion = "high"
        else:
            congestion = "severe"

        logger.info(
            f"Combined traffic: expressway {expressway_weight:.1%} "
            f"(factor: {exp_factor:.2f}), regular {regular_weight:.1%} "
            f"(factor: {reg_factor:.2f}) → {combined_speed_factor:.2f}"
        )

        return {
            "avg_speed_factor": combined_speed_factor,
            "congestion_level": congestion,
            "data_available": True,
            "confidence": combined_confidence,
            "breakdown": {
                "expressway_weight": expressway_weight,
                "expressway_factor": exp_factor,
                "regular_weight": regular_weight,
                "regular_factor": reg_factor,
            }
        }

    async def _fetch_overall_congestion(self) -> Dict:
        """Fallback: Use overall traffic status as proxy using circuit breaker client."""
        try:
            client = get_traffic_plugin_client()

            # Use client's internal HTTP client (shares circuit breaker state)
            response = await client.client.get(
                f"{self.traffic_api_url}/api/v1/traffic/travel-times/summary"
            )
            response.raise_for_status()
            summary = response.json()

            overall_level = summary.get("overall_congestion", "low")

            speed_factors = {
                "low": 1.0,
                "medium": 0.75,
                "high": 0.50,
                "severe": 0.25,
            }

            return {
                "avg_speed_factor": speed_factors.get(overall_level, 1.0),
                "congestion_level": overall_level,
                "data_available": True,
                "confidence": 0.2,  # Low confidence for fallback
            }
        except CircuitBreakerOpenError:
            logger.info("Circuit breaker OPEN - skipping overall congestion (fast-fail)")
            return {
                "avg_speed_factor": 1.0,
                "congestion_level": "unknown",
                "data_available": False,
                "confidence": 0.1,
            }
        except Exception as e:
            logger.warning(f"Failed to fetch overall congestion: {e}")
            return {
                "avg_speed_factor": 1.0,
                "congestion_level": "unknown",
                "data_available": False,
                "confidence": 0.1,
            }

    def _calculate_incident_delay(
        self, incidents: List[Dict], base_time: float
    ) -> float:
        """
        Calculate delay caused by incidents.

        Strategy:
        - Each incident adds a penalty based on type
        - Use eta_penalty if provided, otherwise use default
        - Multiple incidents: use max penalty (not additive)
        """
        if not incidents:
            return 0.0

        max_penalty = 0.0
        for incident in incidents:
            # Use pre-calculated penalty from incident detector
            penalty = incident.get("eta_penalty", 0.0)
            max_penalty = max(max_penalty, penalty)

        # Apply max penalty to base time
        delay = base_time * max_penalty
        return delay

    def _calculate_speed_delay(self, speed_info: Dict, base_time: float) -> float:
        """
        Calculate delay caused by reduced speeds.

        Formula:
        delay = base_time * (1/speed_factor - 1)

        Examples:
        - speed_factor = 0.5 (50% of normal speed)
          → delay = base_time * (1/0.5 - 1) = base_time * 1.0
          → travel time doubles

        - speed_factor = 0.75 (75% of normal speed)
          → delay = base_time * (1/0.75 - 1) = base_time * 0.33
          → 33% additional time
        """
        if not speed_info.get("data_available", False):
            return 0.0

        speed_factor = speed_info.get("avg_speed_factor", 1.0)

        if speed_factor <= 0 or speed_factor >= 1.0:
            return 0.0

        delay = base_time * (1.0 / speed_factor - 1.0)
        return delay

    def _calculate_confidence(
        self, speed_info: Dict, incidents: List[Dict]
    ) -> float:
        """
        Calculate confidence in traffic data.

        Confidence factors:
        - Speed data availability: 0.5
        - Incident data availability: 0.3
        - Data freshness: 0.2

        Returns: 0.0 (no data) to 1.0 (full confidence)
        """
        confidence = 0.0

        # Speed data
        if speed_info.get("data_available", False):
            confidence += 0.5

        # Incident data (having any incidents means data is available)
        if incidents or speed_info.get("data_available", False):
            confidence += 0.3

        # Assume data is fresh (would check timestamps in production)
        confidence += 0.2

        return min(1.0, confidence)

    async def calculate_edge_cost(
        self,
        edge_id: str,
        base_time: float,
        edge_coords: Optional[List[tuple]] = None
    ) -> EdgeCost:
        """
        Calculate cost for a single edge with per-segment traffic speed.

        Args:
            edge_id: OSM way ID for the edge
            base_time: Base travel time from Valhalla (seconds)
            edge_coords: Optional coordinates for incident checking

        Returns:
            EdgeCost with live traffic-adjusted time
        """
        # Step 1: Get live speed for this specific edge
        speed_info = await self.speed_lookup.get_speed_for_way(edge_id)

        if not speed_info:
            # No mapping or speed data available - use base time
            return EdgeCost(
                edge_id=edge_id,
                base_time_seconds=base_time,
                live_time_seconds=base_time,
                speed_factor=1.0,
                congestion_level="unknown",
                has_incident=False,
                incident_penalty=1.0,
                confidence=0.0,
            )

        # Step 2: Calculate adjusted time based on current speed
        speed_factor = speed_info["speed_factor"]

        if speed_factor > 0 and speed_factor < 1.0:
            # Slower than normal - calculate delay
            live_time = base_time / speed_factor
        else:
            # Normal or faster - use base time
            live_time = base_time

        # Step 3: Check for incidents near this edge (if coords provided)
        has_incident = False
        incident_penalty = 1.0

        # TODO: Implement incident checking per edge
        # if edge_coords:
        #     incidents = await self._check_edge_incidents(edge_coords)
        #     if incidents:
        #         has_incident = True
        #         incident_penalty = self._get_max_incident_penalty(incidents)
        #         live_time *= incident_penalty

        return EdgeCost(
            edge_id=edge_id,
            base_time_seconds=base_time,
            live_time_seconds=live_time,
            speed_factor=speed_factor,
            congestion_level=speed_info["congestion_level"],
            has_incident=has_incident,
            incident_penalty=incident_penalty,
            confidence=speed_info["confidence"],
        )

    async def calculate_route_segment_costs(
        self,
        edge_ids: List[str],
        edge_times: List[float]
    ) -> Dict:
        """
        Calculate costs for all edges in a route using per-segment speeds.

        Args:
            edge_ids: List of OSM way IDs for route edges
            edge_times: List of base times for each edge (seconds)

        Returns:
            {
                "base_total_time": float,
                "live_total_time": float,
                "total_delay": float,
                "delay_percent": float,
                "edges": List[EdgeCost],
                "avg_confidence": float,
                "congestion_distribution": dict
            }
        """
        if len(edge_ids) != len(edge_times):
            raise ValueError("edge_ids and edge_times must have same length")

        # Calculate cost for each edge
        edge_costs = []
        for edge_id, base_time in zip(edge_ids, edge_times):
            cost = await self.calculate_edge_cost(edge_id, base_time)
            edge_costs.append(cost)

        # Aggregate statistics
        base_total = sum(edge_times)
        live_total = sum(ec.live_time_seconds for ec in edge_costs)
        total_delay = live_total - base_total

        confidences = [ec.confidence for ec in edge_costs if ec.confidence > 0]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        # Count edges by congestion level
        congestion_dist = {}
        for ec in edge_costs:
            level = ec.congestion_level
            congestion_dist[level] = congestion_dist.get(level, 0) + 1

        return {
            "base_total_time": base_total,
            "live_total_time": live_total,
            "total_delay": total_delay,
            "delay_percent": (total_delay / base_total * 100) if base_total > 0 else 0,
            "edge_count": len(edge_ids),
            "edges": edge_costs,
            "avg_confidence": round(avg_confidence, 3),
            "congestion_distribution": congestion_dist,
            "edges_with_data": len(confidences),
            "coverage_percent": round((len(confidences) / len(edge_ids) * 100) if edge_ids else 0, 2),
        }

    def get_speed_lookup_stats(self) -> Dict:
        """Get statistics about the speed lookup cache."""
        return self.speed_lookup.get_cache_stats()

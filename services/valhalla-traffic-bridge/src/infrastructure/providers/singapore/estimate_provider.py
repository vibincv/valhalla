"""
Singapore LTA Estimate Provider

Implements: TrafficEstimateProvider (abstract base)
API: LTA EstTravelTimes (192 expressway segments)
"""

import logging
from typing import Dict, List, Optional
import httpx

from src.domain.interfaces import TrafficEstimateProvider

logger = logging.getLogger(__name__)


class LTAEstimateProvider(TrafficEstimateProvider):
    """
    Singapore LTA travel time estimate provider.

    Single Responsibility: Fetches expressway estimates from LTA.
    Handles expressway detection internally (no separate detector needed).
    """

    # Singapore expressway keywords
    EXPRESSWAY_KEYWORDS = {
        "AYE": ["AYE", "AYER RAJAH EXPRESSWAY", "AYER RAJAH EXPY"],
        "BKE": ["BKE", "BUKIT TIMAH EXPRESSWAY", "BUKIT TIMAH EXPY"],
        "CTE": ["CTE", "CENTRAL EXPRESSWAY", "CENTRAL EXPY"],
        "ECP": ["ECP", "EAST COAST PARKWAY", "EAST COAST PKWY"],
        "KJE": ["KJE", "KRANJI EXPRESSWAY", "KRANJI EXPY"],
        "PIE": ["PIE", "PAN ISLAND EXPRESSWAY", "PAN ISLAND EXPY"],
        "SLE": ["SLE", "SELETAR EXPRESSWAY", "SELETAR EXPY"],
        "TPE": ["TPE", "TAMPINES EXPRESSWAY", "TAMPINES EXPY"],
    }

    def __init__(self, traffic_api_url: str):
        """
        Initialize Singapore estimate provider.

        Args:
            traffic_api_url: URL of traffic-plugin service
        """
        self.traffic_api_url = traffic_api_url
        self._client = httpx.AsyncClient(timeout=10.0)

    async def get_estimates(self, route_data: Dict) -> Dict:
        """
        Get travel time estimates for route.

        Detects expressways in route and fetches LTA estimates.

        Args:
            route_data: Route data from Valhalla with road names

        Returns:
            {
                "matched_segments": int,
                "total_segments": int,
                "total_time_minutes": float,
                "data_available": bool,
                "expressway_count": int
            }
        """
        # Step 1: Detect expressways in route
        expressway_segments = self._detect_expressways(route_data)

        if not expressway_segments:
            logger.debug("No expressways detected in route")
            return self._empty_response()

        logger.info(f"Detected {len(expressway_segments)} expressway segments")

        try:
            # Step 2: Fetch all expressway estimates from LTA
            response = await self._client.get(
                f"{self.traffic_api_url}/api/v1/traffic/travel-times"
            )
            response.raise_for_status()
            lta_estimates = response.json().get("estimates", [])

            # Step 3: Match our segments to LTA data
            matched_count = 0
            total_time = 0.0

            for segment in expressway_segments:
                matched = self._find_matching_estimate(segment, lta_estimates)
                if matched:
                    matched_count += 1
                    total_time += matched.get("estimate_minutes", 0.0)
                    logger.debug(
                        f"Matched {segment['name']}: {matched.get('estimate_minutes', 0)} min"
                    )

            logger.info(
                f"Matched {matched_count}/{len(expressway_segments)} expressway segments, "
                f"total time: {total_time:.1f} min"
            )

            return {
                "matched_segments": matched_count,
                "total_segments": len(expressway_segments),
                "total_time_minutes": total_time,
                "data_available": matched_count > 0,
                "expressway_count": len(expressway_segments)
            }

        except Exception as e:
            logger.error(f"Error fetching expressway estimates: {e}")
            return self._empty_response()

    def _find_matching_estimate(
        self,
        segment: Dict,
        lta_estimates: List[Dict]
    ) -> Dict:
        """
        Find LTA estimate matching our segment.

        Args:
            segment: Our expressway segment
            lta_estimates: List of LTA estimates

        Returns:
            Matching estimate or None
        """
        segment_name = segment.get("name", "").upper()

        for estimate in lta_estimates:
            lta_name = estimate.get("expressway", "").upper()

            # Simple name matching (can be enhanced)
            if segment_name in lta_name or lta_name in segment_name:
                return estimate

        return None

    def _detect_expressways(self, route_data: Dict) -> List[Dict]:
        """
        Detect expressway segments in route.

        Args:
            route_data: Route data with road names from Valhalla

        Returns:
            List of expressway segments with distance info
        """
        expressways = []

        for leg in route_data.get("trip", {}).get("legs", []):
            for idx, maneuver in enumerate(leg.get("maneuvers", [])):
                for street_name in maneuver.get("street_names", []):
                    expressway_code = self._match_expressway(street_name)

                    if expressway_code:
                        # Found an expressway segment
                        segment = {
                            "name": expressway_code,
                            "full_name": street_name,
                            "maneuver_index": idx,
                            "distance_km": maneuver.get("length", 0.0),
                            "time_seconds": maneuver.get("time", 0.0)
                        }
                        expressways.append(segment)
                        logger.debug(f"Detected expressway: {expressway_code} ({street_name})")

        return expressways

    def _match_expressway(self, road_name: str) -> Optional[str]:
        """
        Match road name to expressway code.

        Args:
            road_name: Road name from route

        Returns:
            Expressway code (e.g., "AYE") or None
        """
        road_upper = road_name.upper()

        for code, keywords in self.EXPRESSWAY_KEYWORDS.items():
            for keyword in keywords:
                if keyword in road_upper:
                    return code

        return None

    def is_expressway(self, road_name: str) -> bool:
        """
        Check if road name is a Singapore expressway.

        Args:
            road_name: Road name from route

        Returns:
            True if expressway, False otherwise
        """
        return self._match_expressway(road_name) is not None

    def _empty_response(self) -> Dict:
        """Return empty response when no data available."""
        return {
            "matched_segments": 0,
            "total_segments": 0,
            "total_time_minutes": 0.0,
            "data_available": False,
            "expressway_count": 0
        }

    async def close(self):
        """Close HTTP client."""
        await self._client.aclose()

"""
Singapore LTA Speed Provider

Implements: TrafficSpeedProvider (abstract base)
API: LTA TrafficSpeedBands (500 non-expressway roads)
"""

import logging
from typing import Dict
import httpx

from src.domain.interfaces import TrafficSpeedProvider

logger = logging.getLogger(__name__)


class LTASpeedProvider(TrafficSpeedProvider):
    """
    Singapore LTA speed provider.

    Single Responsibility: Only fetches speed data from LTA SpeedBands API.
    Uses road name matching via OSM-LTA mappings.
    """

    def __init__(self, traffic_api_url: str):
        """
        Initialize Singapore speed provider.

        Args:
            traffic_api_url: URL of traffic-plugin service
        """
        self.traffic_api_url = traffic_api_url
        self._client = httpx.AsyncClient(timeout=10.0)

    async def get_speeds(self, route_data: Dict) -> Dict:
        """
        Get real-time speeds for roads in route.

        Uses LTA TrafficSpeedBands API via traffic-plugin.
        Matches route road names to LTA data using OSM mappings.

        Args:
            route_data: Route from Valhalla with road names

        Returns:
            {
                "matched_roads": int,
                "total_roads": int,
                "average_speed_kmh": float,
                "speed_factor": float,
                "congestion_level": str,
                "data_available": bool,
                "confidence": float
            }
        """
        try:
            # Extract road names from route
            road_names = self._extract_road_names(route_data)

            if not road_names:
                logger.debug("No road names found in route")
                return self._empty_response()

            # Query OSM-LTA mappings
            speed_info = await self._match_by_road_names(road_names)

            # Fallback to overall congestion if no matches
            if speed_info.get("confidence", 0) < 0.3:
                logger.info("Low confidence, using overall congestion")
                speed_info = await self._fetch_overall_congestion()

            return speed_info

        except Exception as e:
            logger.error(f"Error fetching speeds: {e}")
            return self._empty_response()

    def _extract_road_names(self, route_data: Dict) -> set:
        """Extract unique road names from Valhalla route."""
        road_names = set()
        for leg in route_data.get("trip", {}).get("legs", []):
            for maneuver in leg.get("maneuvers", []):
                names = maneuver.get("street_names", [])
                road_names.update(names)
        return road_names

    async def _match_by_road_names(self, road_names: set) -> Dict:
        """
        Match road names to LTA speed data via OSM mappings.

        Args:
            road_names: Set of road names from route

        Returns:
            Speed information with confidence score
        """
        try:
            from src.database import SessionLocal, OSMLTARoadMapping
            from sqlalchemy import or_

            speed_samples = []
            db = SessionLocal()

            try:
                # Normalize road names for matching
                normalized_names = [name.upper().strip() for name in road_names]

                # Query database for matches
                conditions = []
                for name in normalized_names:
                    conditions.append(OSMLTARoadMapping.lta_road_name.ilike(f"%{name}%"))
                    conditions.append(OSMLTARoadMapping.osm_road_name.ilike(f"%{name}%"))

                if conditions:
                    mappings = db.query(OSMLTARoadMapping).filter(or_(*conditions)).all()

                    # Collect speed samples
                    for mapping in mappings:
                        if mapping.current_speed_kmh and mapping.current_speed_kmh > 0:
                            speed_samples.append(mapping.current_speed_kmh)

                    logger.info(f"Matched {len(mappings)} roads, {len(speed_samples)} with speed data")

            finally:
                db.close()

            # Calculate average speed
            if speed_samples:
                avg_speed = sum(speed_samples) / len(speed_samples)
                speed_factor = min(avg_speed / 50.0, 1.0)  # Assuming 50 km/h baseline

                return {
                    "matched_roads": len(speed_samples),
                    "total_roads": len(road_names),
                    "average_speed_kmh": avg_speed,
                    "speed_factor": speed_factor,
                    "congestion_level": self._determine_congestion(speed_factor),
                    "data_available": True,
                    "confidence": len(speed_samples) / max(len(road_names), 1)
                }
            else:
                return self._empty_response()

        except Exception as e:
            logger.error(f"Error matching road names: {e}")
            return self._empty_response()

    async def _fetch_overall_congestion(self) -> Dict:
        """
        Fallback: Get overall city congestion level.

        Returns:
            Aggregated congestion data
        """
        try:
            response = await self._client.get(
                f"{self.traffic_api_url}/api/v1/traffic/overall-congestion"
            )
            response.raise_for_status()
            data = response.json()

            return {
                "matched_roads": 0,
                "total_roads": 0,
                "average_speed_kmh": data.get("average_speed_kmh", 40.0),
                "speed_factor": data.get("speed_factor", 0.8),
                "congestion_level": data.get("congestion_level", "medium"),
                "data_available": True,
                "confidence": 0.3  # Low confidence (citywide average)
            }

        except Exception as e:
            logger.error(f"Error fetching overall congestion: {e}")
            return self._empty_response()

    def _determine_congestion(self, speed_factor: float) -> str:
        """
        Determine congestion level from speed factor.

        Args:
            speed_factor: Speed ratio (0.0-1.0)

        Returns:
            Congestion level: "low" | "medium" | "high" | "severe"
        """
        if speed_factor >= 0.8:
            return "low"
        elif speed_factor >= 0.6:
            return "medium"
        elif speed_factor >= 0.4:
            return "high"
        else:
            return "severe"

    def _empty_response(self) -> Dict:
        """Return empty response when no data available."""
        return {
            "matched_roads": 0,
            "total_roads": 0,
            "average_speed_kmh": 0.0,
            "speed_factor": 1.0,
            "congestion_level": "unknown",
            "data_available": False,
            "confidence": 0.0
        }

    async def close(self):
        """Close HTTP client."""
        await self._client.aclose()

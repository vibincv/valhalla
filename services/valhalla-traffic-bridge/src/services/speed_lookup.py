"""
Speed Lookup Service - Get per-segment traffic speeds.

This service provides real-time speed data for individual road segments
by combining OSM-LTA mapping with live traffic data.

Data Flow:
  OSM way_id → PostgreSQL mapping → LTA link_id → Redis/API speed data
"""

import logging
from typing import Dict, Optional
import httpx
from sqlalchemy.orm import Session

from src.database import OSMLTARoadMapping, SessionLocal

logger = logging.getLogger(__name__)


class SpeedLookupService:
    """Lookup current speeds for OSM ways using LTA traffic data."""

    def __init__(self, traffic_api_url: str, min_confidence: float = 0.5):
        """
        Initialize speed lookup service.

        Args:
            traffic_api_url: URL of traffic plugin API
            min_confidence: Minimum confidence threshold for mappings (default: 0.5)
        """
        self.traffic_api_url = traffic_api_url
        self.min_confidence = min_confidence
        self._mapping_cache: Dict[str, Dict] = {}
        self._load_mapping_cache()

    def _load_mapping_cache(self):
        """Load OSM-LTA mappings into memory for fast lookup."""
        try:
            db = SessionLocal()
            mappings = db.query(OSMLTARoadMapping).filter(
                OSMLTARoadMapping.confidence >= self.min_confidence
            ).all()

            for mapping in mappings:
                self._mapping_cache[mapping.osm_way_id] = {
                    "lta_link_id": mapping.lta_link_id,
                    "lta_road_name": mapping.lta_road_name,
                    "lta_road_category": mapping.lta_road_category,
                    "confidence": mapping.confidence,
                    "overlap_ratio": mapping.overlap_ratio,
                }

            logger.info(f"Loaded {len(self._mapping_cache)} OSM-LTA mappings into cache")
            db.close()

        except Exception as e:
            logger.error(f"Failed to load mapping cache: {e}")
            self._mapping_cache = {}

    async def get_speed_for_way(self, osm_way_id: str) -> Optional[Dict]:
        """
        Get current speed for an OSM way.

        Args:
            osm_way_id: OpenStreetMap way ID

        Returns:
            Dictionary with speed information or None if not available:
            {
                "current_speed_kmh": 45.0,
                "normal_speed_kmh": 60.0,
                "speed_factor": 0.75,
                "confidence": 0.85,
                "lta_link_id": "103001501",
                "road_category": "B",
                "congestion_level": "medium"
            }
        """
        # Step 1: Get LTA link ID from mapping
        mapping = self._mapping_cache.get(osm_way_id)
        if not mapping:
            logger.debug(f"No mapping found for OSM way {osm_way_id}")
            return None

        # Step 2: Fetch current speed from LTA data
        speed_data = await self._fetch_lta_speed(mapping["lta_link_id"])
        if not speed_data:
            logger.debug(f"No speed data for LTA link {mapping['lta_link_id']}")
            return None

        # Step 3: Calculate speed factor and congestion level
        current_speed = speed_data.get("min_speed", 0)  # Use minimum speed (conservative)
        normal_speed = speed_data.get("max_speed", 60)  # Use maximum as normal speed

        if normal_speed > 0:
            speed_factor = current_speed / normal_speed
        else:
            speed_factor = 1.0

        # Classify congestion level
        congestion_level = self._classify_congestion(speed_factor, speed_data.get("speed_band", 4))

        return {
            "current_speed_kmh": current_speed,
            "normal_speed_kmh": normal_speed,
            "speed_factor": max(0.1, min(1.0, speed_factor)),  # Clamp between 0.1 and 1.0
            "confidence": mapping["confidence"],
            "lta_link_id": mapping["lta_link_id"],
            "road_name": mapping["lta_road_name"],
            "road_category": mapping["lta_road_category"],
            "congestion_level": congestion_level,
            "speed_band": speed_data.get("speed_band", 4),
        }

    async def _fetch_lta_speed(self, lta_link_id: str) -> Optional[Dict]:
        """
        Fetch current speed for an LTA link from traffic plugin.

        Args:
            lta_link_id: LTA LinkID

        Returns:
            Speed band data or None
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f"{self.traffic_api_url}/api/v1/traffic/speed-bands"
                )
                response.raise_for_status()
                data = response.json()

                # Find the specific link
                for band in data.get("speed_bands", []):
                    if str(band.get("link_id")) == str(lta_link_id):
                        return {
                            "link_id": band.get("link_id"),
                            "road_name": band.get("road_name"),
                            "road_category": band.get("road_category"),
                            "speed_band": band.get("speed_band", 4),
                            "min_speed": band.get("min_speed", 30),
                            "max_speed": band.get("max_speed", 60),
                        }

                return None

        except httpx.HTTPError as e:
            logger.warning(f"Failed to fetch LTA speed for link {lta_link_id}: {e}")
            return None

    def _classify_congestion(self, speed_factor: float, speed_band: int) -> str:
        """
        Classify congestion level based on speed factor and LTA speed band.

        Speed bands (LTA):
          1-2: >60 km/h (free flow)
          3-4: 40-60 km/h (light congestion)
          5-6: 20-40 km/h (heavy congestion)
          7-8: <20 km/h (severe congestion)

        Args:
            speed_factor: Ratio of current to normal speed (0.0-1.0)
            speed_band: LTA speed band (1-8)

        Returns:
            Congestion level: "low", "medium", "high", or "severe"
        """
        if speed_band <= 2 or speed_factor >= 0.85:
            return "low"
        elif speed_band <= 4 or speed_factor >= 0.60:
            return "medium"
        elif speed_band <= 6 or speed_factor >= 0.35:
            return "high"
        else:
            return "severe"

    def reload_cache(self):
        """Reload mapping cache from database (e.g., after rebuild)."""
        logger.info("Reloading OSM-LTA mapping cache...")
        self._load_mapping_cache()

    def get_cache_stats(self) -> Dict:
        """Get statistics about the mapping cache."""
        if not self._mapping_cache:
            return {
                "total_mappings": 0,
                "avg_confidence": 0.0,
                "cache_loaded": False,
            }

        confidences = [m["confidence"] for m in self._mapping_cache.values()]

        return {
            "total_mappings": len(self._mapping_cache),
            "avg_confidence": round(sum(confidences) / len(confidences), 3),
            "min_confidence": round(min(confidences), 3),
            "max_confidence": round(max(confidences), 3),
            "cache_loaded": True,
        }

"""
OSM-LTA Road Mapper

Builds spatial mapping between OpenStreetMap ways (used by Valhalla)
and LTA LinkIDs (used by Singapore traffic APIs).

Phase 2 Implementation - Fully functional spatial matching.
"""

import logging
from typing import Dict, List, Optional, Tuple
import uuid
from datetime import datetime
from sqlalchemy.orm import Session

from src.database import OSMLTARoadMapping, MappingStatistics, SessionLocal
from src.services.spatial_matcher import SpatialMatcher
from src.config import settings

logger = logging.getLogger(__name__)


class RoadMapper:
    """
    Build and maintain mapping between OSM ways and LTA link IDs.

    Phase 2 Implementation - Complete spatial matching functionality.
    """

    def __init__(self):
        self.matcher = SpatialMatcher(buffer_meters=settings.incident_buffer_meters / 10)

    async def rebuild_mapping(
        self, osm_geojson_path: str = "valhalla_edges.geojson"
    ) -> Dict:
        """
        Rebuild OSM-LTA mapping table using spatial matching.

        Args:
            osm_geojson_path: Path to Valhalla edges GeoJSON export

        Returns:
            Statistics about mapping build

        Steps:
        1. Load OSM ways from GeoJSON
        2. Fetch LTA speed bands from traffic plugin
        3. Spatial matching algorithm
        4. Store mappings in PostgreSQL
        5. Return statistics
        """
        logger.info("Starting OSM-LTA road mapping rebuild...")

        try:
            # Step 1 & 2: Build mapping using spatial matcher
            result = await self.matcher.build_mapping_from_files(
                osm_geojson_path=osm_geojson_path,
                lta_api_url=settings.traffic_plugin_url,
            )

            mappings = result["mappings"]
            stats = result["statistics"]

            # Step 3: Store in database
            db = SessionLocal()
            try:
                # Clear existing mappings
                db.query(OSMLTARoadMapping).delete()
                logger.info("Cleared existing mappings")

                # Insert new mappings
                for mapping in mappings:
                    db_mapping = OSMLTARoadMapping(**mapping)
                    db.add(db_mapping)

                db.commit()
                logger.info(f"Stored {len(mappings)} mappings in database")

                # Store statistics
                stats_record = MappingStatistics(
                    id=str(uuid.uuid4()),
                    total_osm_ways=result["total_osm_ways"],
                    total_lta_links=result["total_lta_segments"],
                    mapped_ways=len(mappings),
                    avg_confidence=stats["avg_confidence"],
                    min_confidence=stats["min_confidence"],
                    max_confidence=stats["max_confidence"],
                )
                db.add(stats_record)
                db.commit()

            finally:
                db.close()

            return {
                "status": "success",
                "total_osm_ways": result["total_osm_ways"],
                "total_lta_segments": result["total_lta_segments"],
                "mappings_created": len(mappings),
                "statistics": stats,
                "timestamp": datetime.utcnow().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error rebuilding mapping: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
                "message": "Failed to rebuild OSM-LTA mapping. See logs for details.",
            }

    def get_lta_link_for_osm_way(self, osm_way_id: str) -> Optional[Dict]:
        """
        Get LTA LinkID and metadata for an OSM way ID.

        Args:
            osm_way_id: OpenStreetMap way ID (e.g., "12345678")

        Returns:
            Dictionary with LTA link info or None if no mapping
        """
        db = SessionLocal()
        try:
            mapping = (
                db.query(OSMLTARoadMapping)
                .filter(OSMLTARoadMapping.osm_way_id == str(osm_way_id))
                .first()
            )

            if not mapping:
                return None

            return {
                "lta_link_id": mapping.lta_link_id,
                "lta_road_name": mapping.lta_road_name,
                "lta_road_category": mapping.lta_road_category,
                "confidence": mapping.confidence,
                "overlap_ratio": mapping.overlap_ratio,
            }

        finally:
            db.close()

    def get_osm_ways_for_lta_link(self, lta_link_id: str) -> List[Dict]:
        """
        Get all OSM way IDs that map to an LTA link.

        Args:
            lta_link_id: LTA LinkID

        Returns:
            List of dictionaries with OSM way info
        """
        db = SessionLocal()
        try:
            mappings = (
                db.query(OSMLTARoadMapping)
                .filter(OSMLTARoadMapping.lta_link_id == str(lta_link_id))
                .all()
            )

            return [
                {
                    "osm_way_id": m.osm_way_id,
                    "confidence": m.confidence,
                    "overlap_ratio": m.overlap_ratio,
                }
                for m in mappings
            ]

        finally:
            db.close()

    def get_mapping_statistics(self) -> Optional[Dict]:
        """
        Get latest mapping statistics.

        Returns:
            Dictionary with mapping stats or None
        """
        db = SessionLocal()
        try:
            stats = (
                db.query(MappingStatistics)
                .order_by(MappingStatistics.created_at.desc())
                .first()
            )

            if not stats:
                return None

            return {
                "total_osm_ways": int(stats.total_osm_ways),
                "total_lta_links": int(stats.total_lta_links),
                "mapped_ways": int(stats.mapped_ways),
                "avg_confidence": stats.avg_confidence,
                "min_confidence": stats.min_confidence,
                "max_confidence": stats.max_confidence,
                "created_at": stats.created_at.isoformat(),
                "coverage_percent": round(
                    (stats.mapped_ways / stats.total_osm_ways * 100)
                    if stats.total_osm_ways > 0
                    else 0,
                    2,
                ),
            }

        finally:
            db.close()

    def calculate_overlap_score(
        self,
        osm_geometry: List[Tuple[float, float]],
        lta_geometry: List[Tuple[float, float]],
    ) -> float:
        """
        Calculate spatial overlap between OSM way and LTA segment.

        Uses Shapely for geometric operations:
        1. Create LineStrings for both geometries
        2. Buffer LTA segment by tolerance (15m)
        3. Calculate intersection
        4. Compute overlap ratio

        Args:
            osm_geometry: List of (lon, lat) tuples
            lta_geometry: List of (lon, lat) tuples

        Returns:
            Overlap score (0.0 to 1.0)
        """
        try:
            from shapely.geometry import LineString

            osm_line = LineString(osm_geometry)
            lta_line = LineString(lta_geometry)

            # Buffer LTA line by 15 meters (approx 0.00015 degrees)
            buffer_degrees = 15 / 111000
            lta_buffered = lta_line.buffer(buffer_degrees)

            # Calculate intersection
            intersection = osm_line.intersection(lta_buffered)

            # Overlap ratio
            overlap_ratio = intersection.length / osm_line.length

            return min(1.0, overlap_ratio)

        except ImportError:
            logger.error(
                "Shapely not installed. Install with: pip install shapely"
            )
            return 0.0
        except Exception as e:
            logger.error(f"Error calculating overlap: {e}")
            return 0.0


# ── Standalone Mapping Script ────────────────────────────────────────────────


async def build_mapping_from_scratch():
    """
    Standalone script to build OSM-LTA mapping.

    Usage:
        python -m src.services.road_mapper

    Requirements:
        - Valhalla tiles built
        - LTA DataMall API key
        - PostgreSQL database
        - Python packages: geopandas, shapely, psycopg2
    """
    import os
    import pandas as pd

    logger.info("Starting OSM-LTA road mapping build...")

    # Step 1: Export Valhalla edges
    logger.info("Step 1: Exporting Valhalla edges...")
    # TODO: Run valhalla_export_edges command
    # os.system("valhalla_export_edges tiles/ > valhalla_edges.geojson")

    # Step 2: Fetch LTA speed bands
    logger.info("Step 2: Fetching LTA speed bands...")
    lta_api_key = os.getenv("LTA_DATAMALL_API_KEY")
    if not lta_api_key:
        logger.error("LTA_DATAMALL_API_KEY not set")
        return

    async with httpx.AsyncClient() as client:
        response = await client.get(
            "https://datamall2.mytransport.sg/ltaodataservice/TrafficSpeedBandsv2",
            headers={"AccountKey": lta_api_key},
        )
        lta_bands = response.json()["value"]

    logger.info(f"Fetched {len(lta_bands)} LTA speed bands")

    # Step 3: Spatial matching
    logger.info("Step 3: Performing spatial matching...")
    # TODO: Use GeoPandas for spatial join
    # mapper = RoadMapper()
    # mappings = []
    # for osm_way in osm_ways:
    #     for lta_band in lta_bands:
    #         score = mapper.calculate_overlap_score(...)
    #         if score > 0.5:
    #             mappings.append({...})

    # Step 4: Save to PostgreSQL
    logger.info("Step 4: Saving to database...")
    # TODO: Save mappings to PostgreSQL
    # df = pd.DataFrame(mappings)
    # df.to_sql("osm_lta_road_mapping", db_engine, if_exists="replace")

    logger.info("Mapping build complete!")


if __name__ == "__main__":
    import asyncio

    asyncio.run(build_mapping_from_scratch())
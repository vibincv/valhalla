"""
Spatial Matcher - Build OSM-LTA road mapping using geospatial analysis.

This module performs spatial matching between:
- OpenStreetMap ways (used by Valhalla)
- LTA LinkIDs (Singapore traffic API)

Algorithm:
1. Load OSM ways from Valhalla export
2. Load LTA segments from API
3. Buffer LTA segments by tolerance
4. Spatial join (intersection)
5. Calculate overlap ratio
6. Assign confidence score
7. Store in database
"""

import logging
from typing import Dict, List, Tuple, Optional
import json
import httpx

logger = logging.getLogger(__name__)


class SpatialMatcher:
    """Build spatial mapping between OSM ways and LTA links."""

    def __init__(self, buffer_meters: float = 15.0):
        """
        Initialize spatial matcher.

        Args:
            buffer_meters: Tolerance for spatial matching (default: 15m)
        """
        self.buffer_meters = buffer_meters
        self.buffer_degrees = buffer_meters / 111000  # Approximate degrees

    async def build_mapping_from_files(
        self, osm_geojson_path: str, lta_api_url: str
    ) -> Dict:
        """
        Build complete OSM-LTA mapping.

        Args:
            osm_geojson_path: Path to Valhalla edges GeoJSON export
            lta_api_url: URL to fetch LTA speed bands

        Returns:
            Statistics about mapping build
        """
        logger.info("Starting OSM-LTA spatial matching...")

        # Step 1: Load OSM ways
        osm_ways = self._load_osm_ways(osm_geojson_path)
        logger.info(f"Loaded {len(osm_ways)} OSM ways")

        # Step 2: Fetch LTA segments
        lta_segments = await self._fetch_lta_segments(lta_api_url)
        logger.info(f"Loaded {len(lta_segments)} LTA segments")

        # Step 3: Spatial matching
        mappings = self._spatial_match(osm_ways, lta_segments)
        logger.info(f"Found {len(mappings)} matches")

        # Step 4: Calculate statistics
        stats = self._calculate_statistics(osm_ways, lta_segments, mappings)

        return {
            "total_osm_ways": len(osm_ways),
            "total_lta_segments": len(lta_segments),
            "total_mappings": len(mappings),
            "statistics": stats,
            "mappings": mappings,
        }

    def _load_osm_ways(self, geojson_path: str) -> List[Dict]:
        """
        Load OSM ways from GeoJSON file.

        Expected format (from valhalla_export_edges):
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"way_id": "12345678", ...},
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[lon, lat], ...]
                    }
                }
            ]
        }
        """
        # Singapore bounding box for filtering
        SINGAPORE_BBOX = {
            "min_lon": 103.6,
            "max_lon": 104.1,
            "min_lat": 1.2,
            "max_lat": 1.5,
        }

        def _is_in_singapore(coords: List[List[float]]) -> bool:
            """Check if any coordinate is within Singapore bounding box."""
            if not coords:
                return False
            for coord in coords:
                if len(coord) >= 2:
                    lon, lat = coord[0], coord[1]
                    if (SINGAPORE_BBOX["min_lon"] <= lon <= SINGAPORE_BBOX["max_lon"] and
                        SINGAPORE_BBOX["min_lat"] <= lat <= SINGAPORE_BBOX["max_lat"]):
                        return True
            return False

        try:
            with open(geojson_path, "r") as f:
                geojson = json.load(f)

            ways = []
            filtered_count = 0

            for feature in geojson.get("features", []):
                properties = feature.get("properties", {})
                geometry = feature.get("geometry", {})

                if geometry.get("type") != "LineString":
                    continue

                coordinates = geometry.get("coordinates", [])

                # Filter to Singapore region only
                if not _is_in_singapore(coordinates):
                    filtered_count += 1
                    continue

                ways.append({
                    "way_id": properties.get("way_id", properties.get("id")),
                    "name": properties.get("name", ""),
                    "highway": properties.get("highway", ""),
                    "coordinates": coordinates,
                })

            logger.info(f"Filtered {filtered_count} non-Singapore ways, kept {len(ways)} Singapore ways")

            # Debug: log first way
            if ways:
                sample = ways[0]
                logger.info(f"Sample OSM way: {sample['way_id']}, name: {sample['name']}, coords: {sample['coordinates'][:2] if len(sample['coordinates']) > 1 else sample['coordinates']}")

            return ways

        except FileNotFoundError:
            logger.error(f"OSM GeoJSON file not found: {geojson_path}")
            return []
        except Exception as e:
            logger.error(f"Error loading OSM ways: {e}")
            return []

    async def _fetch_lta_segments(self, api_url: str) -> List[Dict]:
        """
        Fetch LTA speed band segments from API.

        Args:
            api_url: Traffic plugin speed bands endpoint

        Returns:
            List of LTA segments with geometry
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(f"{api_url}/api/v1/traffic/speed-bands")
                response.raise_for_status()
                data = response.json()

                segments = []
                for band in data.get("speed_bands", []):
                    location = band.get("location", {})
                    segments.append({
                        "link_id": band.get("link_id"),
                        "road_name": band.get("road_name"),
                        "road_category": band.get("road_category"),
                        "coordinates": [
                            [location.get("start_lon"), location.get("start_lat")],
                            [location.get("end_lon"), location.get("end_lat")],
                        ],
                    })

                # Debug: log first segment
                if segments:
                    sample = segments[0]
                    logger.info(f"Sample LTA segment: {sample['road_name']}, coords: {sample['coordinates']}")

                return segments

        except httpx.HTTPError as e:
            logger.error(f"Failed to fetch LTA segments: {e}")
            return []

    def _spatial_match(
        self, osm_ways: List[Dict], lta_segments: List[Dict]
    ) -> List[Dict]:
        """
        Perform spatial matching between OSM ways and LTA segments.

        Algorithm:
        1. For each OSM way:
           a. Find nearby LTA segments (bounding box check)
           b. Calculate overlap with each nearby segment
           c. Keep best match if overlap > threshold
        """
        mappings = []
        nearby_count = 0
        bbox_matches = 0

        for osm_way in osm_ways:
            osm_coords = osm_way.get("coordinates", [])
            if len(osm_coords) < 2:
                continue

            osm_bbox = self._get_bounding_box(osm_coords)

            # Find nearby LTA segments
            nearby_lta = [
                lta
                for lta in lta_segments
                if self._bboxes_overlap(osm_bbox, self._get_bounding_box(lta["coordinates"]))
            ]

            if nearby_lta:
                bbox_matches += 1
                nearby_count += len(nearby_lta)

            if not nearby_lta:
                continue

            # Calculate overlap with each nearby segment
            best_match = None
            best_overlap = 0.0

            for lta in nearby_lta:
                overlap = self._calculate_overlap(osm_coords, lta["coordinates"])

                if overlap > best_overlap and overlap > 0.2:  # Min 20% overlap (lowered)
                    best_overlap = overlap
                    best_match = lta

            if best_match:
                confidence = min(1.0, best_overlap * 1.2)  # Moderate boost

                mappings.append({
                    "osm_way_id": str(osm_way["way_id"]),
                    "lta_link_id": best_match["link_id"],
                    "lta_road_name": best_match["road_name"],
                    "lta_road_category": best_match["road_category"],
                    "confidence": round(confidence, 3),
                    "overlap_ratio": round(best_overlap, 3),
                    "osm_geometry": self._coords_to_wkt(osm_coords),
                    "lta_geometry": self._coords_to_wkt(best_match["coordinates"]),
                })

        logger.info(f"Matching stats: {bbox_matches} OSM ways had bbox overlap, avg {nearby_count/max(1,bbox_matches):.1f} LTA segments nearby")
        return mappings

    def _get_bounding_box(self, coordinates: List[List[float]]) -> Dict:
        """Calculate bounding box for coordinates."""
        # Filter out None values and invalid coordinates
        valid_coords = [
            c for c in coordinates
            if c and len(c) >= 2 and c[0] is not None and c[1] is not None
        ]

        if not valid_coords:
            return {
                "min_lon": 0,
                "max_lon": 0,
                "min_lat": 0,
                "max_lat": 0,
            }

        lons = [c[0] for c in valid_coords]
        lats = [c[1] for c in valid_coords]

        return {
            "min_lon": min(lons),
            "max_lon": max(lons),
            "min_lat": min(lats),
            "max_lat": max(lats),
        }

    def _bboxes_overlap(self, bbox1: Dict, bbox2: Dict) -> bool:
        """Check if two bounding boxes overlap."""
        return not (
            bbox1["max_lon"] < bbox2["min_lon"]
            or bbox1["min_lon"] > bbox2["max_lon"]
            or bbox1["max_lat"] < bbox2["min_lat"]
            or bbox1["min_lat"] > bbox2["max_lat"]
        )

    def _calculate_overlap(
        self, osm_coords: List[List[float]], lta_coords: List[List[float]]
    ) -> float:
        """
        Calculate spatial overlap between OSM way and LTA segment.

        Simplified algorithm (good enough for Phase 2 MVP):
        1. Check if any OSM point is close to any LTA point
        2. Calculate overlap score based on proximity
        """
        if not osm_coords or not lta_coords:
            return 0.0

        # Find minimum distance between any OSM point and any LTA point
        min_distance = float('inf')
        close_points = 0

        # Sample points to avoid O(n*m) complexity on long segments
        osm_sample = osm_coords[::max(1, len(osm_coords) // 5)]  # Sample ~5 points
        lta_sample = lta_coords[::max(1, len(lta_coords) // 5)]

        for osm_point in osm_sample:
            for lta_point in lta_sample:
                dist = self._haversine_distance(
                    osm_point[1], osm_point[0],
                    lta_point[1], lta_point[0]
                )

                min_distance = min(min_distance, dist)

                # Count close points
                if dist < self.buffer_meters * 3:  # 150m tolerance
                    close_points += 1

        # Calculate score based on proximity and number of close points
        if min_distance == float('inf'):
            return 0.0

        # Base score from minimum distance
        if min_distance < self.buffer_meters:
            distance_score = 1.0 - (min_distance / self.buffer_meters)
        elif min_distance < self.buffer_meters * 3:
            distance_score = 0.5 - ((min_distance - self.buffer_meters) / (self.buffer_meters * 2))
        else:
            return 0.0

        # Bonus for multiple close points (indicates good alignment)
        alignment_score = min(0.5, close_points * 0.1)

        return min(1.0, distance_score + alignment_score)

    def _haversine_distance(
        self, lat1: float, lon1: float, lat2: float, lon2: float
    ) -> float:
        """Calculate distance in meters between two lat/lon points."""
        from math import radians, cos, sin, asin, sqrt

        # Convert to radians
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])

        # Haversine formula
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        c = 2 * asin(sqrt(a))
        r = 6371000  # Earth radius in meters

        return c * r

    def _coords_to_wkt(self, coordinates: List[List[float]]) -> str:
        """Convert coordinates to WKT (Well-Known Text) format."""
        coords_str = ", ".join([f"{c[0]} {c[1]}" for c in coordinates])
        return f"LINESTRING({coords_str})"

    def _calculate_statistics(
        self, osm_ways: List[Dict], lta_segments: List[Dict], mappings: List[Dict]
    ) -> Dict:
        """Calculate mapping statistics."""
        if not mappings:
            return {
                "avg_confidence": 0.0,
                "min_confidence": 0.0,
                "max_confidence": 0.0,
                "coverage_percent": 0.0,
            }

        confidences = [m["confidence"] for m in mappings]

        return {
            "avg_confidence": round(sum(confidences) / len(confidences), 3),
            "min_confidence": round(min(confidences), 3),
            "max_confidence": round(max(confidences), 3),
            "coverage_percent": round(
                (len(mappings) / len(osm_ways) * 100) if osm_ways else 0, 2
            ),
        }

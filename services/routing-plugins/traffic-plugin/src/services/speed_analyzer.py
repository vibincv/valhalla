"""
Speed Analyzer Service — Calculate speed factors from LTA speed bands
"""
import math
import logging
from typing import Optional, List, Dict
from src.models import SpeedFactor, SpeedBandLocation
from src.enums import CongestionLevel

logger = logging.getLogger(__name__)


# Free-flow speed estimates by road category (km/h)
FREE_FLOW_SPEEDS = {
    "A": 90,   # Expressway (CTE, PIE, KPE, etc.)
    "B": 70,   # Major arterial (Orchard Rd, Beach Rd, etc.)
    "C": 60,   # Arterial
    "D": 50,   # Minor arterial
    "E": 40,   # Local road
    "F": 40,   # Slip road
    "G": 30,   # Other
}


def calculate_speed_factor(speed_band_data: Dict) -> SpeedFactor:
    """
    Calculate speed factor from LTA speed band data.

    Speed Band Mapping:
    - 1-2: >60 km/h (fast) → factor 1.0 (LOW congestion)
    - 3-4: 40-60 km/h (moderate) → factor 0.7-0.8 (MEDIUM congestion)
    - 5-6: 20-40 km/h (slow) → factor 0.4-0.5 (HIGH congestion)
    - 7-8: <20 km/h (very slow) → factor 0.1-0.2 (SEVERE congestion)

    Args:
        speed_band_data: Raw speed band data from LTA

    Returns:
        SpeedFactor with calculated metrics
    """
    link_id = speed_band_data.get("LinkID", "unknown")
    road_name = speed_band_data.get("RoadName", "Unknown Road")
    road_category = speed_band_data.get("RoadCategory", "G")
    speed_band = int(speed_band_data.get("SpeedBand", 4))
    max_speed = float(speed_band_data.get("MaximumSpeed", 50))

    # Estimate free-flow speed based on road category
    free_flow_speed = FREE_FLOW_SPEEDS.get(road_category, 50)

    # Calculate factor and congestion level based on speed band
    if speed_band <= 2:
        factor = 1.0
        congestion = CongestionLevel.LOW
    elif speed_band <= 4:
        factor = 0.75
        congestion = CongestionLevel.MEDIUM
    elif speed_band <= 6:
        factor = 0.45
        congestion = CongestionLevel.HIGH
    else:  # 7-8
        factor = 0.15
        congestion = CongestionLevel.SEVERE

    return SpeedFactor(
        link_id=link_id,
        road_name=road_name,
        factor=factor,
        current_speed=max_speed,
        free_flow_speed=free_flow_speed,
        congestion_level=congestion,
        speed_band=speed_band
    )


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate distance in meters between two GPS coordinates using Haversine formula.
    """
    R = 6371000  # Earth radius in meters

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (math.sin(delta_phi / 2) ** 2 +
         math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c


def is_near_segment(
    lat: float,
    lon: float,
    start_lat: float,
    start_lon: float,
    end_lat: float,
    end_lon: float,
    threshold_m: float = 100.0
) -> bool:
    """
    Check if a point is near a road segment.

    Simplified check: distance to either endpoint must be within threshold.
    For production, should use proper point-to-line-segment distance.

    Args:
        lat, lon: Point coordinates
        start_lat, start_lon: Segment start
        end_lat, end_lon: Segment end
        threshold_m: Distance threshold in meters

    Returns:
        True if point is near the segment
    """
    dist_to_start = haversine_distance(lat, lon, start_lat, start_lon)
    dist_to_end = haversine_distance(lat, lon, end_lat, end_lon)

    return min(dist_to_start, dist_to_end) < threshold_m


def find_speed_band_for_road(
    road_name: str,
    lat: float,
    lon: float,
    all_speed_bands: List[Dict],
    threshold_m: float = 100.0
) -> Optional[Dict]:
    """
    Find the speed band that matches a road name and is near the given coordinates.

    Args:
        road_name: Road name to search for (case-insensitive)
        lat, lon: Coordinates on the road
        all_speed_bands: List of all cached speed bands
        threshold_m: Distance threshold for matching (default 100m)

    Returns:
        Matching speed band dict or None
    """
    road_name_lower = road_name.lower().strip()

    # Find all speed bands matching the road name
    candidates = [
        band for band in all_speed_bands
        if band.get("RoadName", "").lower() == road_name_lower
    ]

    if not candidates:
        logger.debug(f"No speed bands found for road: {road_name}")
        return None

    # Find the closest candidate to the given coordinates
    best_match = None
    best_distance = float('inf')

    for band in candidates:
        start_lat = float(band.get("StartLat", 0))
        start_lon = float(band.get("StartLon", 0))
        end_lat = float(band.get("EndLat", 0))
        end_lon = float(band.get("EndLon", 0))

        # Check distance to segment
        dist_to_start = haversine_distance(lat, lon, start_lat, start_lon)
        dist_to_end = haversine_distance(lat, lon, end_lat, end_lon)
        min_dist = min(dist_to_start, dist_to_end)

        if min_dist < threshold_m and min_dist < best_distance:
            best_distance = min_dist
            best_match = band

    if best_match:
        logger.debug(f"Found speed band for {road_name} at distance {best_distance:.1f}m")

    return best_match


def calculate_traffic_summary(all_speed_bands: List[Dict]) -> Dict:
    """
    Calculate overall traffic summary from all speed bands.

    Returns:
        Dict with summary statistics: {
            "status": "ok",
            "total_roads": 1234,
            "average_speed": 56.3,
            "congestion": {"LOW": 800, "MEDIUM": 300, "HIGH": 100, "SEVERE": 34},
            "overall_level": "MEDIUM"
        }
    """
    if not all_speed_bands:
        return {
            "status": "no_data",
            "total_roads": 0,
            "average_speed": 0.0,
            "congestion": {"low": 0, "medium": 0, "high": 0, "severe": 0},
            "overall_level": "unknown"
        }

    congestion_counts = {"low": 0, "medium": 0, "high": 0, "severe": 0}
    total_speed = 0.0

    for band in all_speed_bands:
        factor = calculate_speed_factor(band)
        congestion_counts[factor.congestion_level.value] += 1
        total_speed += factor.current_speed

    total_roads = len(all_speed_bands)
    avg_speed = total_speed / total_roads if total_roads > 0 else 0.0

    # Determine overall congestion level
    overall_level = _determine_overall_congestion(congestion_counts, total_roads)

    return {
        "status": "ok",
        "total_roads": total_roads,
        "average_speed": round(avg_speed, 1),
        "congestion": congestion_counts,
        "overall_level": overall_level
    }


def _determine_overall_congestion(counts: Dict[str, int], total: int) -> str:
    """
    Determine overall congestion level based on distribution.

    Logic:
    - If >20% severe → overall severe
    - If >30% high → overall high
    - If >40% medium → overall medium
    - Otherwise → overall low
    """
    if total == 0:
        return "unknown"

    severe_pct = counts["severe"] / total
    high_pct = counts["high"] / total
    medium_pct = counts["medium"] / total

    if severe_pct > 0.20:
        return "severe"
    elif high_pct > 0.30:
        return "high"
    elif medium_pct > 0.40:
        return "medium"
    else:
        return "low"

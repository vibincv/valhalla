"""
Travel Times Analyzer — Expressway ETA analysis using LTA EstTravelTimes data.

LTA provides 192 expressway segments across 8 expressways:
  AYE, BKE, CTE, ECP, KJE, PIE, SLE, TPE

Each segment has:
  - Name: Expressway identifier
  - Direction: 1 (E→W or S→N) or 2 (W→E or N→S)
  - StartPoint / EndPoint: Text segment boundaries
  - EstTime: Current travel time in minutes for that segment

Usage:
  segments = get_segments_for_expressway("PIE", travel_times)
  congested = find_congested_segments(travel_times, threshold_minutes=5)
  delay = estimate_delay_for_expressways([{"name": "PIE", "direction": 1}], travel_times)
"""
import logging
from typing import List, Dict, Optional

from src.enums import ExpresswayCode

logger = logging.getLogger(__name__)

# Derived from ExpresswayCode enum — single source of truth
KNOWN_EXPRESSWAYS = {e.value for e in ExpresswayCode}

# Approximate free-flow travel time (minutes) per segment.
# EstTravelTimes typically gives 1–4 min per segment under normal conditions.
# Segments with EstTime significantly above baseline are congested.
SEGMENT_CONGESTION_THRESHOLD_MINUTES = 5  # >5 min per segment = congested


def get_segments_for_expressway(
    name: str,
    travel_times: List[Dict],
    direction: Optional[int] = None
) -> List[Dict]:
    """
    Filter travel time segments by expressway name and optionally direction.

    Args:
        name: Expressway code, e.g. "PIE" (case-insensitive)
        travel_times: Full list from LTA EstTravelTimes cache
        direction: 1 or 2 (None returns both directions)

    Returns:
        Matching segment dicts, preserving LTA field names
    """
    name_upper = name.strip().upper()
    result = [
        seg for seg in travel_times
        if seg.get("Name", "").upper() == name_upper
        and (direction is None or seg.get("Direction") == direction)
    ]
    # Order by segment position (LTA returns them in road order)
    return result


def find_congested_segments(
    travel_times: List[Dict],
    threshold_minutes: int = SEGMENT_CONGESTION_THRESHOLD_MINUTES
) -> List[Dict]:
    """
    Return segments where estimated time exceeds the congestion threshold.

    Args:
        travel_times: Full list from LTA EstTravelTimes cache
        threshold_minutes: Segments with EstTime >= this are flagged

    Returns:
        List of congested segment dicts, sorted by EstTime descending
    """
    congested = [
        seg for seg in travel_times
        if int(seg.get("EstTime", 0)) >= threshold_minutes
    ]
    return sorted(congested, key=lambda s: int(s.get("EstTime", 0)), reverse=True)


def estimate_delay_for_expressways(
    requested: List[Dict],
    travel_times: List[Dict]
) -> Dict:
    """
    Calculate total estimated travel time for a set of expressway + direction pairs.

    Args:
        requested: List of {"name": "PIE", "direction": 1} dicts
        travel_times: Full LTA EstTravelTimes cache

    Returns:
        {
          "total_est_minutes": int,
          "segments_found": int,
          "segments_not_found": List[str],
          "breakdown": List[{name, direction, segments, total_minutes}]
        }
    """
    total_minutes = 0
    segments_found = 0
    not_found = []
    breakdown = []

    for req in requested:
        name = req.get("name", "").upper()
        direction = req.get("direction")  # Optional

        matching = get_segments_for_expressway(name, travel_times, direction)

        if not matching:
            not_found.append(f"{name}" + (f" dir={direction}" if direction else ""))
            continue

        exp_total = sum(int(seg.get("EstTime", 0)) for seg in matching)
        total_minutes += exp_total
        segments_found += len(matching)

        breakdown.append({
            "name": name,
            "direction": direction,
            "segment_count": len(matching),
            "total_minutes": exp_total,
            "segments": [
                {
                    "start": seg.get("StartPoint"),
                    "end": seg.get("EndPoint"),
                    "est_time_minutes": int(seg.get("EstTime", 0))
                }
                for seg in matching
            ]
        })

    return {
        "total_est_minutes": total_minutes,
        "segments_found": segments_found,
        "segments_not_found": not_found,
        "breakdown": breakdown
    }


def summarize_expressway_conditions(travel_times: List[Dict]) -> Dict:
    """
    Build a per-expressway congestion summary from the full travel times list.

    Returns:
        {
          "expressways": {
            "PIE": {"total_minutes": 45, "segment_count": 20, "status": "SLOW"},
            ...
          },
          "most_congested": "PIE",
          "total_segments": 192
        }
    """
    expressway_map: Dict[str, Dict] = {}

    for seg in travel_times:
        name = seg.get("Name", "UNKNOWN")
        est = int(seg.get("EstTime", 0))

        if name not in expressway_map:
            expressway_map[name] = {"total_minutes": 0, "segment_count": 0}

        expressway_map[name]["total_minutes"] += est
        expressway_map[name]["segment_count"] += 1

    # Tag each expressway with a status
    for name, data in expressway_map.items():
        avg = data["total_minutes"] / data["segment_count"] if data["segment_count"] else 0
        if avg >= SEGMENT_CONGESTION_THRESHOLD_MINUTES:
            status = "CONGESTED"
        elif avg >= 3:
            status = "SLOW"
        else:
            status = "FREE_FLOW"
        data["avg_minutes_per_segment"] = round(avg, 2)
        data["status"] = status

    # Most congested = highest total_minutes
    most_congested = max(
        expressway_map, key=lambda k: expressway_map[k]["total_minutes"]
    ) if expressway_map else None

    return {
        "expressways": expressway_map,
        "most_congested": most_congested,
        "total_segments": len(travel_times)
    }

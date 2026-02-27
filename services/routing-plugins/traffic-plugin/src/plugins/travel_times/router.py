"""
Travel Times sub-plugin — Estimated Travel Times API (LTA EstTravelTimes)

Endpoints:
  GET  /api/v1/traffic/travel-times                  — all expressway segments
  GET  /api/v1/traffic/travel-times/{name}           — one expressway (e.g. PIE)
  GET  /api/v1/traffic/travel-times/congested        — slow/congested segments
  GET  /api/v1/traffic/travel-times/overview         — per-expressway summary
  POST /api/v1/traffic/travel-times/estimate         — ETA for a list of expressways
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional

from src import cache
from src.models import (
    ExpresswayTravelTime,
    TravelTimeListResponse,
    ExpresswayResponse,
    TravelTimeEstimateRequest,
    TravelTimeEstimateResponse,
)
from src.enums import ExpresswayCode
from src.plugins.travel_times.analyzer import (
    get_segments_for_expressway,
    find_congested_segments,
    estimate_delay_for_expressways,
    summarize_expressway_conditions,
)

router = APIRouter(tags=["travel_times"])


def _to_model(seg: dict) -> ExpresswayTravelTime:
    return ExpresswayTravelTime(
        name=seg.get("Name", ""),
        direction=int(seg.get("Direction", 0)),
        far_end_point=seg.get("FarEndPoint", ""),
        start_point=seg.get("StartPoint", ""),
        end_point=seg.get("EndPoint", ""),
        est_time=int(seg.get("EstTime", 0)),
        fetched_at=cache.get_last_travel_fetch()
    )


@router.get("/api/v1/traffic/travel-times", response_model=TravelTimeListResponse)
def get_all_travel_times():
    """
    Return all 192 expressway travel time segments from cache.

    Updates every ~4 minutes from LTA (batch-synchronized).
    """
    raw = cache.get_travel_times()
    return TravelTimeListResponse(
        total=len(raw),
        last_updated=cache.get_last_travel_fetch(),
        travel_times=[_to_model(s) for s in raw]
    )


@router.get("/api/v1/traffic/travel-times/congested")
def get_congested_segments(
    threshold: int = Query(5, ge=1, le=30, description="Minutes per segment to flag as congested")
):
    """
    Return expressway segments where estimated travel time exceeds the threshold.

    Useful for identifying bottlenecks on specific expressway stretches.
    """
    raw = cache.get_travel_times()
    if not raw:
        return {"total": 0, "threshold_minutes": threshold, "segments": []}

    congested = find_congested_segments(raw, threshold_minutes=threshold)
    return {
        "total": len(congested),
        "threshold_minutes": threshold,
        "last_updated": cache.get_last_travel_fetch(),
        "segments": [_to_model(s) for s in congested]
    }


@router.get("/api/v1/traffic/travel-times/overview")
def get_expressway_overview():
    """
    Per-expressway congestion summary across all 8 expressways.

    Returns status (FREE_FLOW / SLOW / CONGESTED) and total estimated
    travel time for each expressway.
    """
    raw = cache.get_travel_times()
    if not raw:
        return {
            "total_segments": 0,
            "expressways": {},
            "most_congested": None,
            "last_updated": cache.get_last_travel_fetch()
        }

    summary = summarize_expressway_conditions(raw)
    summary["last_updated"] = cache.get_last_travel_fetch()
    return summary


@router.get("/api/v1/traffic/travel-times/{name}", response_model=ExpresswayResponse)
def get_expressway_travel_times(
    name: str,
    direction: Optional[int] = Query(None, ge=1, le=2, description="1 or 2 (omit for both)")
):
    """
    Return travel time segments for a specific expressway.

    - **name**: Expressway code — AYE, BKE, CTE, ECP, KJE, PIE, SLE, TPE
    - **direction**: 1 (E→W / S→N) or 2 (W→E / N→S). Omit for both directions.
    """
    try:
        expressway = ExpresswayCode(name.strip().upper())
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown expressway '{name}'. Valid: {[e.value for e in ExpresswayCode]}"
        )
    name_upper = expressway.value

    raw = cache.get_travel_times()
    segments = get_segments_for_expressway(name_upper, raw, direction)

    return ExpresswayResponse(
        name=name_upper,
        total_segments=len(segments),
        last_updated=cache.get_last_travel_fetch(),
        segments=[_to_model(s) for s in segments]
    )


@router.post("/api/v1/traffic/travel-times/estimate", response_model=TravelTimeEstimateResponse)
def estimate_travel_time(request: TravelTimeEstimateRequest):
    """
    Estimate total travel time across a list of expressway segments.

    Useful when a Valhalla route passes through known expressways — submit
    the expressway names/directions and get the current LTA estimated time.

    Input example:
    ```json
    {
      "segments": [
        {"name": "PIE", "direction": 1},
        {"name": "CTE", "direction": 2}
      ]
    }
    ```
    """
    if not request.segments:
        raise HTTPException(status_code=400, detail="At least one segment required")

    raw = cache.get_travel_times()
    if not raw:
        raise HTTPException(status_code=503, detail="Travel time data not yet available")

    result = estimate_delay_for_expressways(
        [s.model_dump() for s in request.segments], raw
    )

    # Build typed segment list for the response
    all_matched: list[ExpresswayTravelTime] = []
    for exp in result["breakdown"]:
        name = exp["name"]
        direction = exp.get("direction")
        matched = get_segments_for_expressway(name, raw, direction)
        all_matched.extend([_to_model(s) for s in matched])

    return TravelTimeEstimateResponse(
        total_est_minutes=result["total_est_minutes"],
        segments_found=result["segments_found"],
        segments_not_found=result["segments_not_found"],
        breakdown=result["breakdown"],
        segment_details=all_matched,
        last_updated=cache.get_last_travel_fetch()
    )

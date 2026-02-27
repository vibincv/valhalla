"""
Speed Bands sub-plugin — Traffic Speed Bands API (LTA v4/TrafficSpeedBands)

Endpoints:
  GET  /api/v1/traffic/speed-bands    — all current speed bands
  POST /api/v1/traffic/speed-factor   — speed factor for a road segment
  GET  /api/v1/traffic/summary        — overall congestion summary
"""
from fastapi import APIRouter

from src import cache
from src.models import (
    TrafficSpeedBand, SpeedBandLocation,
    RoadSpeedRequest, RoadSpeedResponse,
    SpeedBandListResponse, TrafficSummaryResponse
)
from src.services.speed_analyzer import (
    calculate_speed_factor,
    find_speed_band_for_road,
    calculate_traffic_summary
)

router = APIRouter(tags=["speed_bands"])


@router.get("/api/v1/traffic/speed-bands", response_model=SpeedBandListResponse)
def get_speed_bands():
    """Return all current traffic speed bands from cache."""
    raw = cache.get_speed_bands()
    speed_bands = [
        TrafficSpeedBand(
            link_id=band.get("LinkID", ""),
            road_name=band.get("RoadName", ""),
            road_category=band.get("RoadCategory", ""),
            speed_band=int(band.get("SpeedBand", 0)),
            min_speed=float(band.get("MinimumSpeed", 0)),
            max_speed=float(band.get("MaximumSpeed", 0)),
            location=SpeedBandLocation(
                start_lat=float(band.get("StartLat", 0)),
                start_lon=float(band.get("StartLon", 0)),
                end_lat=float(band.get("EndLat", 0)),
                end_lon=float(band.get("EndLon", 0))
            ),
            fetched_at=cache.get_last_speed_fetch()
        )
        for band in raw
    ]
    return SpeedBandListResponse(
        total=len(speed_bands),
        last_updated=cache.get_last_speed_fetch(),
        speed_bands=speed_bands
    )


@router.post("/api/v1/traffic/speed-factor", response_model=RoadSpeedResponse)
def get_road_speed_factor(request: RoadSpeedRequest):
    """
    Get speed factor for a specific road at given coordinates.

    Input:
      - road_name: Road name (e.g., "Pan Island Expressway")
      - latitude, longitude: Point on the road

    Output:
      - found: True if speed data found
      - speed_factor: SpeedFactor with congestion info (if found)
    """
    all_speed_bands = cache.get_speed_bands()

    if not all_speed_bands:
        return RoadSpeedResponse(found=False)

    match = find_speed_band_for_road(
        request.road_name,
        request.latitude,
        request.longitude,
        all_speed_bands,
        threshold_m=100.0
    )

    if not match:
        return RoadSpeedResponse(found=False)

    factor = calculate_speed_factor(match)
    return RoadSpeedResponse(found=True, speed_factor=factor)


@router.get("/api/v1/traffic/summary", response_model=TrafficSummaryResponse)
def get_traffic_summary():
    """
    Get overall traffic summary with congestion statistics.

    Returns:
      - total_roads: Number of road segments monitored
      - average_speed: Average speed across all roads (km/h)
      - congestion: Distribution of congestion levels
      - overall_level: Overall congestion (LOW, MEDIUM, HIGH, SEVERE)
    """
    all_speed_bands = cache.get_speed_bands()
    summary = calculate_traffic_summary(all_speed_bands)

    return TrafficSummaryResponse(
        status=summary["status"],
        total_roads=summary["total_roads"],
        average_speed=summary["average_speed"],
        congestion=summary["congestion"],
        overall_level=summary["overall_level"],
        last_updated=cache.get_last_speed_fetch()
    )
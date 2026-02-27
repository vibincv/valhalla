"""
Incidents sub-plugin — Traffic Incidents API (LTA TrafficIncidents)

Endpoints:
  GET  /api/v1/traffic/incidents         — all current incidents
  GET  /api/v1/traffic/incidents/nearby  — incidents near a coordinate
  POST /api/v1/traffic/impact            — ETA impact for a route polyline
"""
from fastapi import APIRouter, HTTPException, Query

from src import cache
from src.models import (
    ImpactRequest, ImpactResponse,
    IncidentListResponse, TrafficIncident,
)
from src.services.incident_detector import decode_polyline, find_incidents_near_route
from src.services.eta_adjuster import adjust_eta

router = APIRouter(tags=["incidents"])


@router.get("/api/v1/traffic/incidents", response_model=IncidentListResponse)
def get_incidents():
    """Return all current traffic incidents from cache."""
    raw = cache.get_incidents()
    incidents = [
        TrafficIncident(
            type=i.get("Type", "Unknown"),
            Latitude=i.get("Latitude", 0),
            Longitude=i.get("Longitude", 0),
            Message=i.get("Message", ""),
            fetched_at=cache.get_last_fetch()
        )
        for i in raw
    ]
    return IncidentListResponse(
        total=len(incidents),
        last_updated=cache.get_last_fetch(),
        incidents=incidents
    )


@router.get("/api/v1/traffic/incidents/nearby")
def get_incidents_nearby(
    lat: float = Query(..., description="Latitude"),
    lon: float = Query(..., description="Longitude"),
    radius: float = Query(500.0, description="Search radius in meters")
):
    """Return incidents near a specific coordinate."""
    from src.services.incident_detector import haversine_distance

    raw = cache.get_incidents()
    nearby = []

    for i in raw:
        dist = haversine_distance(lat, lon, i.get("Latitude", 0), i.get("Longitude", 0))
        if dist <= radius:
            nearby.append({
                "type": i.get("Type"),
                "latitude": i.get("Latitude"),
                "longitude": i.get("Longitude"),
                "message": i.get("Message"),
                "distance_meters": round(dist, 1)
            })

    nearby.sort(key=lambda x: x["distance_meters"])
    return {"total": len(nearby), "radius_meters": radius, "incidents": nearby}


@router.post("/api/v1/traffic/impact", response_model=ImpactResponse)
def get_traffic_impact(request: ImpactRequest):
    """
    Calculate traffic impact on ETA for a given route.

    Input:
      - polyline: encoded polyline from Valhalla /route response
      - original_duration_seconds: ETA from Valhalla summary.time

    Output:
      - adjusted_duration_seconds: ETA with traffic penalties applied
      - incidents_found: number of incidents near the route
      - incidents: list with distance and penalty per incident
    """
    try:
        route_coords = decode_polyline(request.polyline)
    except (ValueError, IndexError, TypeError) as e:
        raise HTTPException(status_code=400, detail=f"Invalid polyline encoding: {e}")

    if not route_coords:
        raise HTTPException(status_code=400, detail="Polyline decoded to empty route")

    raw_incidents = cache.get_incidents()
    nearby = find_incidents_near_route(raw_incidents, route_coords)
    eta_result = adjust_eta(request.original_duration_seconds, nearby)

    return ImpactResponse(
        **eta_result,
        incidents_found=len(nearby),
        incidents=nearby,
        last_updated=cache.get_last_fetch()
    )

"""Pydantic models for Valhalla-Traffic Bridge."""

from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


# ── Request Models ────────────────────────────────────────────────────────────


class Location(BaseModel):
    """Location point for routing."""

    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lon: float = Field(..., ge=-180, le=180, description="Longitude")


class RouteRequest(BaseModel):
    """Request for route calculation."""

    locations: List[Location] = Field(..., min_length=2, description="Origin and destination(s)")
    costing: str = Field("auto", description="Costing model (auto, bicycle, pedestrian, etc.)")
    costing_options: Optional[Dict[str, Any]] = Field(None, description="Costing model options")
    units: str = Field("kilometers", description="Distance units")
    with_traffic: bool = Field(True, description="Enable/disable traffic adjustments (default: True)")


# ── Response Models ───────────────────────────────────────────────────────────


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    service: str
    version: str
    valhalla_connected: bool
    traffic_plugin_connected: bool
    circuit_breaker_state: Optional[str] = Field(None, description="Circuit breaker state (closed/open/half_open)")
    timestamp: str


class TrafficInfo(BaseModel):
    """Traffic information for a route."""

    base_eta_seconds: float = Field(..., description="ETA without traffic")
    adjusted_eta_seconds: float = Field(..., description="ETA with traffic")
    delay_seconds: float = Field(..., description="Additional delay due to traffic")
    delay_percent: float = Field(..., description="Delay as percentage of base time")
    incidents_count: int = Field(..., description="Number of incidents along route")
    avg_speed_factor: float = Field(..., description="Average speed factor (1.0 = normal)")
    congestion_level: str = Field(..., description="Overall congestion (low/medium/high/severe)")
    confidence: float = Field(..., description="Confidence in traffic data (0.0-1.0)")
    data_sources: Optional[Dict[str, bool]] = Field(
        None,
        description="Which LTA APIs were used (incidents, speed_bands, travel_times)"
    )


class NearbyIncident(BaseModel):
    """Incident near the route."""

    type: str
    latitude: float
    longitude: float
    message: str
    distance_meters: float
    eta_penalty: float


class TrafficRouteResponse(BaseModel):
    """Route response with traffic information."""

    trip: Dict[str, Any] = Field(..., description="Valhalla route response")
    traffic_adjusted: bool = Field(True, description="Whether traffic was applied")
    traffic_info: TrafficInfo
    nearby_incidents: List[NearbyIncident] = Field(default_factory=list)
    avoided_incidents: Optional[int] = Field(None, description="Number of incidents avoided")
    timestamp: str


class RouteComparison(BaseModel):
    """Comparison between multiple routes."""

    route_id: str
    eta_seconds: float
    distance_meters: float
    incidents_count: int
    congestion_level: str
    is_recommended: bool


class AlternativeRoutesResponse(BaseModel):
    """Response with multiple alternative routes."""

    recommended: TrafficRouteResponse
    alternatives: List[TrafficRouteResponse]
    comparison: List[RouteComparison]
    time_savings_seconds: float = Field(
        ..., description="Time saved by recommended route vs slowest"
    )
    timestamp: str


# ── Internal Models ───────────────────────────────────────────────────────────


class EdgeCost(BaseModel):
    """Cost information for a road edge."""

    edge_id: str
    base_time_seconds: float
    live_time_seconds: float
    speed_factor: float
    congestion_level: str
    has_incident: bool
    incident_penalty: float
    confidence: float


class OSMLTAMapping(BaseModel):
    """Mapping between OSM way and LTA link."""

    osm_way_id: str
    lta_link_id: str
    lta_road_name: str
    confidence: float
    overlap_ratio: float

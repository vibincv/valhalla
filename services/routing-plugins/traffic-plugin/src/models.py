"""
Traffic Plugin Data Models
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime

from src.enums import IncidentType, RoadCategory, CongestionLevel, ExpresswayCode


# ETA impact multiplier per incident type (how much extra time to add)
INCIDENT_ETA_PENALTY = {
    IncidentType.HEAVY_TRAFFIC:     0.30,   # +30% time
    IncidentType.ACCIDENT:          0.25,   # +25% time
    IncidentType.ROADWORK:          0.15,   # +15% time
    IncidentType.ROAD_WORKS:        0.15,   # +15% time
    IncidentType.VEHICLE_BREAKDOWN: 0.10,   # +10% time
}


# ─── Incident Models ──────────────────────────────────────────────────────────

class TrafficIncident(BaseModel):
    type: str  # raw from LTA — may include types not in IncidentType enum
    latitude: float = Field(..., alias="Latitude", ge=-90, le=90)
    longitude: float = Field(..., alias="Longitude", ge=-180, le=180)
    message: str = Field(..., alias="Message")
    fetched_at: Optional[datetime] = None

    class Config:
        populate_by_name = True


class NearbyIncident(BaseModel):
    type: str
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    message: str
    distance_meters: float = Field(..., ge=0, description="Distance in meters")
    eta_penalty: float = Field(..., ge=0, le=2.0, description="ETA penalty multiplier")


class ImpactRequest(BaseModel):
    polyline: str = Field(..., min_length=1, description="Encoded polyline from Valhalla route")
    original_duration_seconds: float = Field(..., gt=0, description="Original ETA from Valhalla in seconds")


class ImpactResponse(BaseModel):
    original_duration_seconds: float
    adjusted_duration_seconds: float
    adjustment_factor: float
    incidents_found: int
    incidents: List[NearbyIncident]
    last_updated: Optional[datetime]


class IncidentListResponse(BaseModel):
    total: int
    last_updated: Optional[datetime]
    incidents: List[TrafficIncident]


# ─── Health Model ─────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    plugin: str
    version: str
    redis_connected: bool
    last_fetch: Optional[datetime]
    incident_count: int
    speed_band_count: Optional[int] = 0
    travel_time_count: Optional[int] = 0


# ─── Speed Band Models ────────────────────────────────────────────────────────

class SpeedBandLocation(BaseModel):
    start_lat: float = Field(..., ge=-90, le=90)
    start_lon: float = Field(..., ge=-180, le=180)
    end_lat: float = Field(..., ge=-90, le=90)
    end_lon: float = Field(..., ge=-180, le=180)


class TrafficSpeedBand(BaseModel):
    """Traffic speed band from LTA DataMall."""
    link_id: str = Field(..., min_length=1)
    road_name: str = Field(..., min_length=1)
    road_category: str = Field(..., min_length=1, max_length=1, description="A=Expressway, B=Major, etc.")
    speed_band: int = Field(..., ge=1, le=8, description="1-2=fast, 7-8=very slow")
    min_speed: float = Field(..., ge=0, le=1000, description="Minimum speed km/h (999=no limit)")
    max_speed: float = Field(..., ge=0, le=1000, description="Maximum speed km/h (999=no limit)")
    location: SpeedBandLocation
    fetched_at: Optional[datetime] = None


class SpeedFactor(BaseModel):
    """Speed adjustment factor for routing."""
    link_id: str = Field(..., min_length=1)
    road_name: str = Field(..., min_length=1)
    factor: float = Field(..., ge=0.0, le=1.0, description="Speed multiplier (0.0–1.0)")
    current_speed: float = Field(..., ge=0, le=200, description="Current speed km/h")
    free_flow_speed: float = Field(..., ge=0, le=200, description="Free-flow speed km/h")
    congestion_level: CongestionLevel
    speed_band: int = Field(..., ge=1, le=8)


class RoadSpeedRequest(BaseModel):
    """Request to get speed factor for a road segment."""
    road_name: str = Field(..., min_length=1, max_length=200, description="Road name e.g. 'Pan Island Expressway'")
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)


class RoadSpeedResponse(BaseModel):
    found: bool
    speed_factor: Optional[SpeedFactor] = None


class SpeedBandListResponse(BaseModel):
    total: int
    last_updated: Optional[datetime]
    speed_bands: List[TrafficSpeedBand]


class TrafficSummaryResponse(BaseModel):
    """Overall traffic summary."""
    status: str
    total_roads: int
    average_speed: float
    congestion: Dict[str, int]
    overall_level: CongestionLevel
    last_updated: Optional[datetime]


# ─── Travel Times Models ──────────────────────────────────────────────────────

class ExpresswayTravelTime(BaseModel):
    """Single expressway segment from LTA EstTravelTimes API."""
    name: str = Field(..., description="Expressway code: AYE, BKE, CTE, ECP, KJE, PIE, SLE, TPE")
    direction: int = Field(..., ge=1, le=2, description="1=E→W/S→N  2=W→E/N→S")
    far_end_point: str = Field(..., description="Far terminus of the expressway")
    start_point: str = Field(..., description="Start of this segment")
    end_point: str = Field(..., description="End of this segment")
    est_time: int = Field(..., ge=0, description="Estimated travel time in minutes")
    fetched_at: Optional[datetime] = None


class TravelTimeListResponse(BaseModel):
    """Full list of all expressway travel time segments."""
    total: int
    last_updated: Optional[datetime]
    travel_times: List[ExpresswayTravelTime]


class ExpresswayResponse(BaseModel):
    """Travel times for a single expressway."""
    name: ExpresswayCode
    total_segments: int
    last_updated: Optional[datetime]
    segments: List[ExpresswayTravelTime]


class TravelTimeSegmentRequest(BaseModel):
    """A single expressway + direction pair for estimation."""
    name: ExpresswayCode = Field(..., description="Expressway code e.g. 'PIE'")
    direction: Optional[int] = Field(None, ge=1, le=2, description="1 or 2 (omit for both)")


class TravelTimeEstimateRequest(BaseModel):
    """Request to estimate total travel time across expressways."""
    segments: List[TravelTimeSegmentRequest] = Field(
        ..., min_length=1, description="Expressways the route passes through"
    )


class TravelTimeBreakdown(BaseModel):
    """Per-expressway breakdown in an estimate response."""
    name: str
    direction: Optional[int]
    segment_count: int
    total_minutes: int
    segments: List[Dict]


class TravelTimeEstimateResponse(BaseModel):
    """Estimated travel time response for a multi-expressway route."""
    total_est_minutes: int
    segments_found: int
    segments_not_found: List[str]
    breakdown: List[TravelTimeBreakdown]
    segment_details: List[ExpresswayTravelTime]
    last_updated: Optional[datetime]

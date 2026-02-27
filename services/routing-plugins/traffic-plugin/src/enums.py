"""
Traffic Plugin — Shared Enumerations

All enums are defined here and imported by models, services, and routers.
"""
from enum import Enum


class IncidentType(str, Enum):
    """Traffic incident types from LTA TrafficIncidents API."""
    ACCIDENT = "Accident"
    HEAVY_TRAFFIC = "Heavy Traffic"
    VEHICLE_BREAKDOWN = "Vehicle breakdown"
    ROADWORK = "Roadwork"
    ROAD_WORKS = "Road Works"


class RoadCategory(str, Enum):
    """LTA road classification used in TrafficSpeedBands API."""
    EXPRESSWAY = "A"
    MAJOR_ARTERIAL = "B"
    MINOR_ARTERIAL = "C"
    COLLECTOR = "D"
    LOCAL = "E"
    SLIP_ROAD = "F"
    TUNNEL = "G"


class CongestionLevel(str, Enum):
    """Traffic congestion levels (internal classification)."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    SEVERE = "severe"


class ExpresswayCode(str, Enum):
    """Singapore expressways covered by LTA EstTravelTimes API."""
    AYE = "AYE"
    BKE = "BKE"
    CTE = "CTE"
    ECP = "ECP"
    KJE = "KJE"
    PIE = "PIE"
    SLE = "SLE"
    TPE = "TPE"

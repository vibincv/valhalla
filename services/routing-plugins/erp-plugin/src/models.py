"""
Database models for ERP Plugin
"""

from datetime import datetime, date, time
from enum import Enum
from typing import List, Optional
from sqlalchemy import (
    Column, Integer, String, Numeric, Boolean,
    DateTime, Date, Time, Text, ARRAY
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.dialects.postgresql import JSONB, UUID
from geoalchemy2 import Geography
from pydantic import BaseModel, Field


# Enums for type validation

class VehicleType(str, Enum):
    """
    Supported vehicle types for ERP toll calculation.

    Maps to vehicle_type integers in database:
      1 = CAR, TAXI, LIGHT_GOODS
      2 = MOTORCYCLE
      3 = HEAVY_GOODS, BUS, BIG_BUS
    """
    CAR = "car"
    TAXI = "taxi"
    LIGHT_GOODS = "light_goods"
    MOTORCYCLE = "motorcycle"
    HEAVY_GOODS = "heavy_goods"
    BUS = "bus"
    BIG_BUS = "big_bus"


Base = declarative_base()


class TollGantry(Base):
    """Toll gantry locations"""
    __tablename__ = "toll_gantries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    zone_id = Column(String(10), nullable=False, index=True)
    gantry_name = Column(String(100), nullable=False)
    latitude = Column(Numeric(10, 8), nullable=False)
    longitude = Column(Numeric(11, 8), nullable=False)
    location = Column(Geography("POINT", srid=4326))
    direction = Column(String(50))
    gantry_type = Column(String(20), default="ERP")
    osm_way_ids = Column(ARRAY(Integer))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TollTimeTable(Base):
    """
    Time-based toll pricing — GraphHopper toll_time_table_entity pattern.

    time_prices: JSONB with 2-minute slots for full 24h day.
      Keys:   "HH:MM" every 2 minutes (720 total slots)
      Values: SGD rate (0 = free)
      Example: {"08:00": 2.50, "08:02": 2.50, ..., "09:30": 0.00}

    vehicle_type integers:
      1 = Passenger Cars / Light Goods Vehicles / Taxis
      2 = Motorcycles
      3 = Heavy Goods Vehicles / Buses

    day_of_week:
      1=Monday ... 5=Friday, 6=Saturday, 7=Sunday, 0=Holiday
    """
    __tablename__ = "toll_time_table"

    id                = Column(Integer, primary_key=True, autoincrement=True)
    zone_id           = Column(String(10), nullable=False, index=True)
    vehicle_type      = Column(Integer, nullable=False)        # 1=car, 2=moto, 3=HGV
    day_of_week       = Column(Integer, nullable=False)        # 0=holiday, 1-7=Mon-Sun
    is_public_holiday = Column(Boolean, default=False)
    time_prices       = Column(JSONB, nullable=False)          # {"HH:MM": rate, ...}
    effective_from    = Column(Date, nullable=False)
    version_id        = Column(Integer, index=True)            # FK to erp_rate_versions
    created_at        = Column(DateTime, default=datetime.utcnow)
    updated_at        = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TollFreeDate(Base):
    """Public holidays (toll-free dates)"""
    __tablename__ = "toll_free_dates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    holiday_date = Column(Date, nullable=False, unique=True, index=True)
    holiday_name = Column(String(100), nullable=False)
    is_recurring = Column(Boolean, default=False)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class TollCalculationLog(Base):
    """Audit log for toll calculations"""
    __tablename__ = "toll_calculation_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    calculation_id = Column(UUID, nullable=False)
    polyline_hash = Column(String(64), index=True)
    total_toll = Column(Numeric(7, 2), nullable=False)
    gantry_count = Column(Integer, nullable=False)
    vehicle_type = Column(String(50))
    departure_time = Column(DateTime(timezone=True))
    is_holiday = Column(Boolean)
    gantries_crossed = Column(JSONB)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class LTASyncLog(Base):
    """LTA DataMall sync operations log (DEPRECATED - API removed)"""
    __tablename__ = "lta_sync_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sync_type = Column(String(20), nullable=False)
    sync_status = Column(String(20), nullable=False, index=True)
    records_fetched = Column(Integer, default=0)
    records_updated = Column(Integer, default=0)
    records_inserted = Column(Integer, default=0)
    error_message = Column(Text)
    sync_started_at = Column(DateTime, nullable=False, index=True)
    sync_completed_at = Column(DateTime)
    duration_seconds = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)


class ERPRateVersion(Base):
    """
    ERP rate version tracking for audit trail.

    Tracks each rate update imported from LTA notifications.
    Replaces automatic sync with manual, auditable process.
    """
    __tablename__ = "erp_rate_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    version_name = Column(String(50), nullable=False, unique=True, index=True)
    effective_date = Column(Date, nullable=False, index=True)
    lta_notification_ref = Column(String(50), index=True)  # e.g., "LTA-2026-001"
    lta_announcement_url = Column(String(500))
    source_file = Column(String(200))  # Original LTA PDF or JSON filename
    description = Column(Text)
    imported_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    imported_by = Column(String(100))  # Username or "manual_import"
    is_active = Column(Boolean, default=True)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


# Pydantic models for API requests/responses

class LocationModel(BaseModel):
    """Geographic location (GraphHopper format)"""
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)


class TollDetailDto(BaseModel):
    """Toll gantry detail (GraphHopper format)"""
    gantryName: str
    location: LocationModel
    originEdgePoint: LocationModel
    estimatedToll: float
    estimatedTime: int  # epoch milliseconds
    gantryCode: str
    gantryType: str = "ERP"


class TollCalculationRequest(BaseModel):
    """Request for toll calculation"""
    polyline: str = Field(..., description="Encoded polyline of the route")
    departure_time: Optional[str] = Field(
        default=None,
        description="Departure time in ISO format (e.g., 2025-01-15T08:30:00+08:00)"
    )
    vehicle_type: VehicleType = Field(
        default=VehicleType.CAR,
        description="Vehicle type (validated enum): car, taxi, motorcycle, light_goods, heavy_goods, bus, big_bus"
    )


class TollCalculationResponse(BaseModel):
    """Response for toll calculation (GraphHopper format)"""
    tollAmount: float
    tollDetails: List[TollDetailDto]


# Legacy models for internal calculation (not exposed in API)
class GantryDetail(BaseModel):
    """Internal toll gantry detail (for calculator)"""
    zone_id: str
    name: str
    toll: float
    crossing_time: str
    location: "LegacyLocation"


class LegacyLocation(BaseModel):
    """Legacy location format for internal use"""
    lat: float
    lng: float


class GantryInfo(BaseModel):
    """Gantry information"""
    zone_id: str
    name: str
    location: LocationModel
    direction: Optional[str]
    gantry_type: str
    is_active: bool


class GantriesResponse(BaseModel):
    """Response for gantries list"""
    count: int
    gantries: List[GantryInfo]


class RateInfo(BaseModel):
    """Rate information"""
    day_type: str
    start_time: str
    end_time: str
    rate: float
    vehicle_type: str
    effective_from: str


class RatesResponse(BaseModel):
    """Response for rates query"""
    zone_id: str
    rates: List[RateInfo]


class HealthCheckResponse(BaseModel):
    """Health check response"""
    status: str
    plugin: str
    version: str
    database: str
    lta_sync: dict
    cache_stats: Optional[dict] = None

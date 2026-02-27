"""
Traffic Plugin Database Module
PostgreSQL connection and ORM models for historical traffic data
"""
from sqlalchemy import (
    create_engine, Column, BigInteger, String, SmallInteger,
    Numeric, DateTime, Integer, Text, CheckConstraint, Index, text
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.sql import func
from geoalchemy2 import Geography
from typing import Generator
import logging
from datetime import datetime

from src.config import settings

logger = logging.getLogger(__name__)

# SQLAlchemy Base
Base = declarative_base()

# ============================================================================
# ORM Models
# ============================================================================

class TrafficSpeedBandHistory(Base):
    """Historical speed band data from LTA"""
    __tablename__ = "traffic_speed_bands_history"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    link_id = Column(String(50), nullable=False, index=True)
    road_name = Column(String(200), nullable=False, index=True)
    road_category = Column(String(1))
    speed_band = Column(SmallInteger, nullable=False)
    min_speed = Column(Numeric(5, 2))
    max_speed = Column(Numeric(5, 2))
    start_location = Column(Geography(geometry_type='POINT', srid=4326))
    end_location = Column(Geography(geometry_type='POINT', srid=4326))
    fetched_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint('speed_band >= 1 AND speed_band <= 8', name='valid_speed_band'),
    )


class TrafficIncidentHistory(Base):
    """Historical incident data from LTA"""
    __tablename__ = "traffic_incidents_history"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    incident_type = Column(String(50), nullable=False, index=True)
    latitude = Column(Numeric(10, 7), nullable=False)
    longitude = Column(Numeric(11, 7), nullable=False)
    location = Column(Geography(geometry_type='POINT', srid=4326))
    message = Column(Text)
    fetched_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint('latitude >= -90 AND latitude <= 90', name='valid_latitude'),
        CheckConstraint('longitude >= -180 AND longitude <= 180', name='valid_longitude'),
    )


class TravelTimeHistory(Base):
    """Historical expressway travel time data from LTA EstTravelTimes"""
    __tablename__ = "travel_time_history"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(10), nullable=False, index=True)       # AYE, CTE, PIE ...
    direction = Column(SmallInteger, nullable=False)             # 1 or 2
    far_end_point = Column(String(100))
    start_point = Column(String(100), nullable=False)
    end_point = Column(String(100), nullable=False)
    est_time = Column(SmallInteger, nullable=False)              # minutes
    fetched_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint('direction IN (1, 2)', name='valid_direction'),
        CheckConstraint('est_time >= 0', name='valid_est_time'),
        Index('ix_travel_time_name_dir', 'name', 'direction'),
    )


class DataFetchLog(Base):
    """Log of LTA API fetch operations"""
    __tablename__ = "data_fetch_log"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    fetch_type = Column(String(20), nullable=False, index=True)
    fetch_status = Column(String(20), nullable=False, index=True)
    records_fetched = Column(Integer, default=0)
    records_stored = Column(Integer, default=0)
    error_message = Column(Text)
    fetch_started_at = Column(DateTime(timezone=True), nullable=False, index=True)
    fetch_completed_at = Column(DateTime(timezone=True))
    duration_seconds = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# ============================================================================
# Database Connection
# ============================================================================

def get_database_url() -> str:
    """Construct PostgreSQL connection URL"""
    return (
        f"postgresql://{settings.postgres_user}:{settings.postgres_password}"
        f"@{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_database}"
    )


# Create engine (singleton)
_engine = None

def get_engine():
    """Get or create SQLAlchemy engine"""
    global _engine
    if _engine is None:
        _engine = create_engine(
            get_database_url(),
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,  # Verify connections before use
            echo=False  # Set to True for SQL query logging
        )
        logger.info(f"Database engine created: {settings.postgres_host}:{settings.postgres_port}")
    return _engine


# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=get_engine())


def get_db_session() -> Generator[Session, None, None]:
    """
    Get database session with proper cleanup (FastAPI dependency pattern).

    Usage:
        @app.get("/endpoint")
        def endpoint(db: Session = Depends(get_db_session)):
            # Use db here
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> bool:
    """Check if database connection is working"""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("✓ Database connection successful")
        return True
    except Exception as e:
        logger.error(f"✗ Database connection failed: {e}")
        return False


def init_db():
    """Initialize database (create tables if not exist)"""
    try:
        engine = get_engine()
        Base.metadata.create_all(bind=engine)
        logger.info("✓ Database tables initialized")
    except Exception as e:
        logger.error(f"✗ Database initialization failed: {e}")
        raise
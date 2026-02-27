"""
Database models and connection for OSM-LTA road mapping.
"""

from sqlalchemy import create_engine, Column, String, Float, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime

from src.config import settings

# Database URL
DATABASE_URL = (
    f"postgresql://{settings.postgres_user}:{settings.postgres_password}"
    f"@{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_db}"
)

# SQLAlchemy setup
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ── Models ────────────────────────────────────────────────────────────────────


class OSMLTARoadMapping(Base):
    """
    Mapping between OpenStreetMap ways and LTA LinkIDs.

    This table enables us to apply LTA traffic speeds to specific Valhalla edges.
    """

    __tablename__ = "osm_lta_road_mapping"

    osm_way_id = Column(String, primary_key=True, index=True)
    lta_link_id = Column(String, nullable=False, index=True)
    lta_road_name = Column(String, nullable=True)
    lta_road_category = Column(String, nullable=True)  # A, B, C, etc.

    # Matching quality metrics
    confidence = Column(Float, nullable=False)  # 0.0 to 1.0
    overlap_ratio = Column(Float, nullable=False)  # Spatial overlap

    # Geometry (stored as WKT for simplicity)
    osm_geometry = Column(Text, nullable=True)
    lta_geometry = Column(Text, nullable=True)

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class MappingStatistics(Base):
    """Track mapping rebuild statistics."""

    __tablename__ = "mapping_statistics"

    id = Column(String, primary_key=True)
    total_osm_ways = Column(Float, nullable=False)
    total_lta_links = Column(Float, nullable=False)
    mapped_ways = Column(Float, nullable=False)
    avg_confidence = Column(Float, nullable=False)
    min_confidence = Column(Float, nullable=False)
    max_confidence = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


# ── Database functions ────────────────────────────────────────────────────────


def init_db():
    """Initialize database tables."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> bool:
    """Check if database is accessible."""
    try:
        with engine.connect() as connection:
            connection.execute("SELECT 1")
        return True
    except Exception:
        return False

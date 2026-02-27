"""
Historical Data Service
Stores traffic data to PostgreSQL for historical analytics
"""
import logging
from datetime import datetime
from typing import List, Dict
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert
from geoalchemy2.elements import WKTElement

from src.database import (
    TrafficSpeedBandHistory,
    TrafficIncidentHistory,
    TravelTimeHistory,
    DataFetchLog
)

logger = logging.getLogger(__name__)


def store_speed_bands_history(
    db: Session,
    speed_bands: List[Dict],
    fetched_at: datetime
) -> int:
    """
    Store speed bands to PostgreSQL historical table.

    Args:
        db: Database session
        speed_bands: List of speed band dicts from LTA API
        fetched_at: Timestamp when data was fetched

    Returns:
        Number of records inserted
    """
    if not speed_bands:
        return 0

    try:
        records = []
        for band in speed_bands:
            # Convert coordinates to PostGIS POINT
            start_lat = float(band.get("StartLat", 0))
            start_lon = float(band.get("StartLon", 0))
            end_lat = float(band.get("EndLat", 0))
            end_lon = float(band.get("EndLon", 0))

            record = TrafficSpeedBandHistory(
                link_id=band.get("LinkID", ""),
                road_name=band.get("RoadName", ""),
                road_category=band.get("RoadCategory", ""),
                speed_band=int(band.get("SpeedBand", 0)),
                min_speed=float(band.get("MinimumSpeed", 0)),
                max_speed=float(band.get("MaximumSpeed", 0)),
                start_location=f'SRID=4326;POINT({start_lon} {start_lat})',
                end_location=f'SRID=4326;POINT({end_lon} {end_lat})',
                fetched_at=fetched_at
            )
            records.append(record)

        # Bulk insert
        db.bulk_save_objects(records)
        db.commit()

        logger.info(f"✓ Stored {len(records)} speed bands to history")
        return len(records)

    except Exception as e:
        db.rollback()
        logger.error(f"✗ Failed to store speed bands history: {e}")
        return 0


def store_incidents_history(
    db: Session,
    incidents: List[Dict],
    fetched_at: datetime
) -> int:
    """
    Store incidents to PostgreSQL historical table.

    Args:
        db: Database session
        incidents: List of incident dicts from LTA API
        fetched_at: Timestamp when data was fetched

    Returns:
        Number of records inserted
    """
    if not incidents:
        return 0

    try:
        records = []
        for incident in incidents:
            lat = float(incident.get("Latitude", 0))
            lon = float(incident.get("Longitude", 0))

            record = TrafficIncidentHistory(
                incident_type=incident.get("Type", "Unknown"),
                latitude=lat,
                longitude=lon,
                location=f'SRID=4326;POINT({lon} {lat})',
                message=incident.get("Message", ""),
                fetched_at=fetched_at
            )
            records.append(record)

        # Bulk insert
        db.bulk_save_objects(records)
        db.commit()

        logger.info(f"✓ Stored {len(records)} incidents to history")
        return len(records)

    except Exception as e:
        db.rollback()
        logger.error(f"✗ Failed to store incidents history: {e}")
        return 0


def store_travel_times_history(
    db: Session,
    travel_times: List[Dict],
    fetched_at: datetime
) -> int:
    """
    Store expressway travel time segments to PostgreSQL historical table.

    Args:
        db: Database session
        travel_times: List of segment dicts from LTA EstTravelTimes API
        fetched_at: Timestamp when data was fetched

    Returns:
        Number of records inserted
    """
    if not travel_times:
        return 0

    try:
        records = [
            TravelTimeHistory(
                name=seg.get("Name", ""),
                direction=int(seg.get("Direction", 1)),
                far_end_point=seg.get("FarEndPoint", ""),
                start_point=seg.get("StartPoint", ""),
                end_point=seg.get("EndPoint", ""),
                est_time=int(seg.get("EstTime", 0)),
                fetched_at=fetched_at
            )
            for seg in travel_times
        ]

        db.bulk_save_objects(records)
        db.commit()

        logger.info(f"✓ Stored {len(records)} travel time segments to history")
        return len(records)

    except Exception as e:
        db.rollback()
        logger.error(f"✗ Failed to store travel times history: {e}")
        return 0


def log_fetch_operation(
    db: Session,
    fetch_type: str,
    fetch_status: str,
    records_fetched: int,
    records_stored: int,
    fetch_started_at: datetime,
    fetch_completed_at: datetime,
    error_message: str = None
) -> None:
    """
    Log LTA API fetch operation to database.

    Args:
        db: Database session
        fetch_type: 'speed_bands' or 'incidents'
        fetch_status: 'success' or 'error'
        records_fetched: Number of records from API
        records_stored: Number of records stored to DB
        fetch_started_at: Start timestamp
        fetch_completed_at: End timestamp
        error_message: Optional error message
    """
    try:
        duration = int((fetch_completed_at - fetch_started_at).total_seconds())

        log_entry = DataFetchLog(
            fetch_type=fetch_type,
            fetch_status=fetch_status,
            records_fetched=records_fetched,
            records_stored=records_stored,
            error_message=error_message,
            fetch_started_at=fetch_started_at,
            fetch_completed_at=fetch_completed_at,
            duration_seconds=duration
        )

        db.add(log_entry)
        db.commit()

    except Exception as e:
        db.rollback()
        logger.error(f"✗ Failed to log fetch operation: {e}")
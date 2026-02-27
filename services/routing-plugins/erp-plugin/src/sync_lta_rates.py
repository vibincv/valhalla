"""
LTA DataMall Rate Sync Script
Fetches latest ERP rates from LTA and updates database
"""

import sys
import logging
from datetime import datetime, date, time
from sqlalchemy.orm import Session

from src.config import settings
from src.database import get_db, init_db
from src.models import TollRate, LTASyncLog
from src.lta_client import LTADataMallSyncClient

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def parse_time(time_str: str) -> time:
    """Parse time string from LTA format (HH:MM)"""
    try:
        hour, minute = map(int, time_str.split(':'))
        return time(hour=hour, minute=minute)
    except Exception as e:
        logger.error(f"Failed to parse time '{time_str}': {e}")
        return time(0, 0)


def sync_rates_from_lta(db: Session) -> dict:
    """
    Sync ERP rates from LTA DataMall.

    Args:
        db: Database session

    Returns:
        Dict with sync statistics
    """
    sync_start = datetime.now()
    stats = {
        "fetched": 0,
        "inserted": 0,
        "updated": 0,
        "errors": 0
    }

    try:
        # Create LTA client
        lta_client = LTADataMallSyncClient()
        logger.info("Fetching ERP rates from LTA DataMall...")

        # Fetch all rates
        rates = lta_client.get_latest_rates()
        stats["fetched"] = len(rates)
        logger.info(f"Fetched {len(rates)} rate records from LTA")

        # Process each rate
        for rate_data in rates:
            try:
                zone_id = rate_data["zone_id"]
                vehicle_type = rate_data["vehicle_type"]
                day_type = rate_data["day_type"]
                start_time = parse_time(rate_data["start_time"])
                end_time = parse_time(rate_data["end_time"])
                rate_value = rate_data["rate"]
                effective_from = datetime.strptime(
                    rate_data["effective_from"],
                    "%Y-%m-%d"
                ).date() if rate_data["effective_from"] else date.today()

                # Check if rate already exists
                existing_rate = db.query(TollRate).filter(
                    TollRate.zone_id == zone_id,
                    TollRate.day_type == day_type,
                    TollRate.start_time == start_time,
                    TollRate.end_time == end_time,
                    TollRate.vehicle_type == vehicle_type,
                    TollRate.effective_from == effective_from
                ).first()

                if existing_rate:
                    # Update if rate changed
                    if existing_rate.rate != rate_value:
                        existing_rate.rate = rate_value
                        existing_rate.is_current = True
                        stats["updated"] += 1
                        logger.info(
                            f"Updated rate for {zone_id} {day_type} "
                            f"{start_time}-{end_time}: {rate_value} SGD"
                        )
                else:
                    # Insert new rate
                    new_rate = TollRate(
                        zone_id=zone_id,
                        day_type=day_type,
                        start_time=start_time,
                        end_time=end_time,
                        vehicle_type=vehicle_type,
                        rate=rate_value,
                        effective_from=effective_from,
                        is_current=True
                    )
                    db.add(new_rate)
                    stats["inserted"] += 1

            except Exception as e:
                logger.error(f"Failed to process rate: {e}")
                stats["errors"] += 1
                continue

        # Commit changes
        db.commit()
        logger.info(
            f"Sync completed: {stats['inserted']} inserted, "
            f"{stats['updated']} updated, {stats['errors']} errors"
        )

        # Log sync operation
        sync_duration = (datetime.now() - sync_start).total_seconds()
        sync_log = LTASyncLog(
            sync_type="erp_rates",
            sync_status="success" if stats["errors"] == 0 else "partial",
            records_fetched=stats["fetched"],
            records_updated=stats["updated"],
            records_inserted=stats["inserted"],
            sync_started_at=sync_start,
            sync_completed_at=datetime.now(),
            duration_seconds=int(sync_duration)
        )
        db.add(sync_log)
        db.commit()

        return stats

    except Exception as e:
        logger.error(f"Sync failed: {e}")
        sync_duration = (datetime.now() - sync_start).total_seconds()

        # Log failed sync
        sync_log = LTASyncLog(
            sync_type="erp_rates",
            sync_status="failed",
            records_fetched=stats["fetched"],
            records_updated=stats["updated"],
            records_inserted=stats["inserted"],
            error_message=str(e),
            sync_started_at=sync_start,
            sync_completed_at=datetime.now(),
            duration_seconds=int(sync_duration)
        )
        db.add(sync_log)
        db.commit()

        raise


def main():
    """Main entry point"""
    logger.info("Starting LTA ERP Rates Sync...")

    try:
        # Initialize database
        init_db()

        # Sync rates
        with get_db() as db:
            stats = sync_rates_from_lta(db)

        logger.info("="*60)
        logger.info("SYNC SUMMARY")
        logger.info("="*60)
        logger.info(f"Records Fetched: {stats['fetched']}")
        logger.info(f"Records Inserted: {stats['inserted']}")
        logger.info(f"Records Updated: {stats['updated']}")
        logger.info(f"Errors: {stats['errors']}")
        logger.info("="*60)

        return 0

    except Exception as e:
        logger.error(f"Sync failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

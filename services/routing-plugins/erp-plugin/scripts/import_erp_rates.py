#!/usr/bin/env python3
"""
Manual ERP Rates Import Script

This script imports ERP rates from JSON files (converted from LTA PDFs)
into the database, replacing the deprecated automatic sync.

Usage:
    python scripts/import_erp_rates.py --file data/erp_rates_2026-01-02.json --notification "LTA-2026-001"

Requirements:
    - JSON file format matching LTA DataMall schema
    - LTA notification reference for audit trail
    - Effective date for the rate changes
"""

import sys
import os
import json
import argparse
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Dict, List, Optional

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.orm import Session
from src.database import SessionLocal, init_db
from src.models import TollTimeTable, ERPRateVersion
from src.cache_manager import refresh_cache

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ERPRateImporter:
    """Import ERP rates from JSON files"""

    def __init__(self, db: Session):
        self.db = db
        self.vehicle_type_mapping = {
            "Passenger Cars": 1,
            "car": 1,
            "Motorcycles": 2,
            "motorcycle": 2,
            "Light Goods Vehicles": 1,
            "Heavy Goods Vehicles": 3,
            "heavy_goods": 3,
            "Taxis": 1,
            "Buses": 3,
        }
        self.day_type_mapping = {
            "Public Holiday": 0,
            "holiday": 0,
            "Saturday": 6,
            "sunday": 7,
            "Sunday": 7,
            "Weekdays": 1,
            "weekdays": 1,
            "Monday": 1,
            "Tuesday": 2,
            "Wednesday": 3,
            "Thursday": 4,
            "Friday": 5,
        }

    def load_json_file(self, file_path: str) -> Dict:
        """Load and validate JSON file"""
        logger.info(f"Loading ERP rates from {file_path}")

        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Validate structure
        if "metadata" not in data or "rates" not in data:
            raise ValueError("Invalid JSON format. Expected: {metadata: {...}, rates: [...]}")

        logger.info(f"Loaded {len(data['rates'])} rate records")
        return data

    def create_version_record(
        self,
        effective_date: date,
        lta_notification: Optional[str],
        source_file: str,
        description: Optional[str] = None
    ) -> ERPRateVersion:
        """Create version tracking record"""
        version = ERPRateVersion(
            version_name=f"ERP_RATES_{effective_date.strftime('%Y%m%d')}",
            effective_date=effective_date,
            lta_notification_ref=lta_notification,
            source_file=source_file,
            imported_at=datetime.utcnow(),
            imported_by="manual_import",
            description=description or f"ERP rates effective from {effective_date}"
        )
        self.db.add(version)
        self.db.flush()  # Get ID without committing

        logger.info(f"Created version record: {version.version_name}")
        return version

    def generate_time_prices_jsonb(self, rate_list: List[Dict]) -> Dict[str, float]:
        """
        Generate JSONB time_prices dict with 2-minute slots.

        Example: {"08:00": 2.0, "08:02": 2.0, ..., "09:28": 2.0, "09:30": 0.0}
        """
        # Initialize all slots to 0.0
        time_prices = {}
        for hour in range(24):
            for minute in range(0, 60, 2):
                slot_key = f"{hour:02d}:{minute:02d}"
                time_prices[slot_key] = 0.0

        # Fill in charged slots
        for rate in rate_list:
            start_time = rate["start_time"]  # "08:00"
            end_time = rate["end_time"]      # "09:30"
            charge = rate["charge"]

            start_hour, start_min = map(int, start_time.split(":"))
            end_hour, end_min = map(int, end_time.split(":"))

            # Convert to minutes from midnight
            start_minutes = start_hour * 60 + start_min
            end_minutes = end_hour * 60 + end_min

            # Fill 2-minute slots
            current_minutes = (start_minutes // 2) * 2  # Round down to 2-min boundary
            while current_minutes < end_minutes:
                hour = current_minutes // 60
                minute = current_minutes % 60
                slot_key = f"{hour:02d}:{minute:02d}"
                time_prices[slot_key] = charge
                current_minutes += 2

        return time_prices

    def import_rates(
        self,
        data: Dict,
        effective_date: date,
        lta_notification: Optional[str] = None,
        dry_run: bool = False
    ) -> Dict:
        """Import rates into database"""

        metadata = data.get("metadata", {})
        rates = data.get("rates", [])

        logger.info(f"Importing {len(rates)} rate records")
        logger.info(f"Effective date: {effective_date}")
        logger.info(f"LTA notification: {lta_notification or 'Not specified'}")
        logger.info(f"Dry run: {dry_run}")

        stats = {
            "inserted": 0,
            "updated": 0,
            "skipped": 0,
            "errors": 0,
            "total_processed": 0
        }

        # Create version record
        version = self.create_version_record(
            effective_date=effective_date,
            lta_notification=lta_notification,
            source_file=metadata.get("source_file", "unknown"),
            description=metadata.get("description")
        )

        # Group rates by zone_id, vehicle_type, day_of_week
        grouped_rates: Dict[tuple, List[Dict]] = {}

        for rate in rates:
            try:
                zone_id = rate.get("zone_id") or rate.get("ZoneID")
                vehicle_type_str = rate.get("vehicle_type") or rate.get("VehicleType", "car")
                day_type = rate.get("day_type") or rate.get("DayType", "Weekdays")
                start_time = rate.get("start_time") or rate.get("StartTime")
                end_time = rate.get("end_time") or rate.get("EndTime")
                charge = float(rate.get("charge") or rate.get("ChargeAmount", 0))

                if not zone_id or not start_time or not end_time:
                    logger.warning(f"Skipping invalid rate: {rate}")
                    stats["skipped"] += 1
                    continue

                # Map types
                vehicle_type = self.vehicle_type_mapping.get(vehicle_type_str, 1)
                day_of_week = self.day_type_mapping.get(day_type, 1)

                # Group key
                key = (zone_id, vehicle_type, day_of_week, effective_date)

                if key not in grouped_rates:
                    grouped_rates[key] = []

                grouped_rates[key].append({
                    "start_time": start_time,
                    "end_time": end_time,
                    "charge": charge
                })

                stats["total_processed"] += 1

            except Exception as e:
                logger.error(f"Error parsing rate: {e}")
                stats["errors"] += 1

        # Convert grouped rates to JSONB and insert/update
        for (zone_id, vehicle_type, day_of_week, eff_date), rate_list in grouped_rates.items():
            try:
                # Generate JSONB time_prices
                time_prices = self.generate_time_prices_jsonb(rate_list)

                if dry_run:
                    logger.info(f"[DRY RUN] Would insert/update: {zone_id} vehicle={vehicle_type} day={day_of_week}")
                    stats["inserted"] += 1
                    continue

                # Check if record exists
                existing = self.db.query(TollTimeTable).filter(
                    TollTimeTable.zone_id == zone_id,
                    TollTimeTable.vehicle_type == vehicle_type,
                    TollTimeTable.day_of_week == day_of_week,
                    TollTimeTable.effective_from == eff_date
                ).first()

                if existing:
                    # Update existing
                    existing.time_prices = time_prices
                    existing.updated_at = datetime.utcnow()
                    existing.version_id = version.id
                    stats["updated"] += 1
                    logger.debug(f"Updated: {zone_id} vehicle={vehicle_type} day={day_of_week}")
                else:
                    # Insert new
                    new_record = TollTimeTable(
                        zone_id=zone_id,
                        vehicle_type=vehicle_type,
                        day_of_week=day_of_week,
                        time_prices=time_prices,
                        effective_from=eff_date,
                        is_public_holiday=(day_of_week == 0),
                        version_id=version.id
                    )
                    self.db.add(new_record)
                    stats["inserted"] += 1
                    logger.debug(f"Inserted: {zone_id} vehicle={vehicle_type} day={day_of_week}")

            except Exception as e:
                logger.error(f"Error updating rate for {zone_id}: {e}")
                stats["errors"] += 1

        if not dry_run:
            self.db.commit()
            logger.info("✓ Database commit successful")

            # Refresh cache
            refresh_cache()
            logger.info("✓ Cache refreshed")
        else:
            self.db.rollback()
            logger.info("[DRY RUN] Changes rolled back")

        return stats


def main():
    parser = argparse.ArgumentParser(
        description="Import ERP rates from JSON file",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Import with LTA notification reference
  python scripts/import_erp_rates.py \\
    --file data/erp_rates_2026-01-02.json \\
    --notification "LTA-2026-001" \\
    --effective-date 2026-01-02

  # Dry run (no database changes)
  python scripts/import_erp_rates.py \\
    --file data/erp_rates_2026-01-02.json \\
    --dry-run

  # Import without notification (not recommended)
  python scripts/import_erp_rates.py \\
    --file data/erp_rates_2026-01-02.json \\
    --effective-date 2026-01-02
        """
    )

    parser.add_argument(
        "--file", "-f",
        required=True,
        help="Path to JSON file containing ERP rates"
    )
    parser.add_argument(
        "--effective-date", "-d",
        help="Effective date (YYYY-MM-DD). Defaults to date in metadata."
    )
    parser.add_argument(
        "--notification", "-n",
        help="LTA notification reference (e.g., 'LTA-2026-001')"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without modifying database"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Initialize database
    try:
        init_db()
        logger.info("✓ Database initialized")
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")
        return 1

    # Load JSON file
    try:
        importer = ERPRateImporter(SessionLocal())
        data = importer.load_json_file(args.file)
    except Exception as e:
        logger.error(f"❌ Failed to load JSON file: {e}")
        return 1

    # Get effective date
    if args.effective_date:
        try:
            effective_date = datetime.strptime(args.effective_date, "%Y-%m-%d").date()
        except ValueError:
            logger.error(f"❌ Invalid date format: {args.effective_date}. Use YYYY-MM-DD")
            return 1
    else:
        effective_date_str = data.get("metadata", {}).get("effective_date")
        if not effective_date_str:
            logger.error("❌ No effective date specified. Use --effective-date or add to metadata")
            return 1
        effective_date = datetime.strptime(effective_date_str, "%Y-%m-%d").date()

    # Import rates
    try:
        logger.info("=" * 60)
        logger.info("Starting ERP rates import")
        logger.info("=" * 60)

        stats = importer.import_rates(
            data=data,
            effective_date=effective_date,
            lta_notification=args.notification,
            dry_run=args.dry_run
        )

        logger.info("=" * 60)
        logger.info("Import Summary:")
        logger.info(f"  Total processed: {stats['total_processed']}")
        logger.info(f"  Inserted: {stats['inserted']}")
        logger.info(f"  Updated: {stats['updated']}")
        logger.info(f"  Skipped: {stats['skipped']}")
        logger.info(f"  Errors: {stats['errors']}")
        logger.info("=" * 60)

        if args.dry_run:
            logger.info("✓ DRY RUN completed - no changes made")
        else:
            logger.info("✓ Import completed successfully")

        return 0

    except Exception as e:
        logger.error(f"❌ Import failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())

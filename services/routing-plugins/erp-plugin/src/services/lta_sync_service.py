"""
LTA DataMall ERP Rates Sync Service
Fetches toll rates from Singapore LTA DataMall and updates database
"""
import logging
import httpx
from datetime import datetime, date
from typing import List, Dict, Optional
from sqlalchemy.orm import Session

from src.config import settings
from src.models import TollTimeTable, LTASyncLog
from src.cache_manager import refresh_cache

logger = logging.getLogger(__name__)


class LTAERPRatesSync:
    """
    Syncs ERP toll rates from LTA DataMall /ERPRates endpoint.

    Similar to GraphHopper's UpdateTollTimeTableUc.
    """

    def __init__(self):
        self.base_url = settings.lta_base_url
        self.api_key = settings.lta_api_key
        self.timeout = 30

    async def fetch_erp_rates(self) -> List[Dict]:
        """
        Fetch ERP rates from LTA DataMall.

        LTA Response format:
        {
          "value": [
            {
              "ZoneID": "CT1",
              "StartTime": "00:00",
              "EndTime": "23:59",
              "ChargeAmount": 2.0,
              "VehicleType": "Passenger Cars",
              "DayType": "Weekdays",
              "EffectiveDate": "2024-01-01"
            }
          ]
        }
        """
        url = f"{self.base_url}/ERPRates"
        headers = {
            "AccountKey": self.api_key,
            "accept": "application/json"
        }

        logger.info("[LTAERPRatesSync] Fetching ERP rates from LTA DataMall...")

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, headers=headers, timeout=self.timeout)
                response.raise_for_status()
                data = response.json()
                rates = data.get("value", [])
                logger.info(f"[LTAERPRatesSync] Fetched {len(rates)} ERP rate records")
                return rates

        except httpx.HTTPStatusError as e:
            logger.error(f"[LTAERPRatesSync] HTTP error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"[LTAERPRatesSync] Failed to fetch ERP rates: {e}")
            raise

    def parse_and_update_rates(self, db: Session, rates: List[Dict]) -> Dict[str, int]:
        """
        Parse LTA rates and update toll_time_table with JSONB 2-minute slots.

        Returns:
            Dict with statistics: {inserted: X, updated: Y, errors: Z}
        """
        logger.info("[LTAERPRatesSync] Parsing and updating rates...")

        stats = {"inserted": 0, "updated": 0, "errors": 0}

        # Group rates by zone_id, vehicle_type, day_of_week
        grouped_rates: Dict[tuple, List[Dict]] = {}

        for rate in rates:
            try:
                zone_id = rate.get("ZoneID")
                vehicle_type_str = rate.get("VehicleType", "Passenger Cars")
                day_type = rate.get("DayType", "Weekdays")
                start_time = rate.get("StartTime")
                end_time = rate.get("EndTime")
                charge = float(rate.get("ChargeAmount", 0))
                effective_date_str = rate.get("EffectiveDate")

                if not zone_id or not start_time or not end_time:
                    logger.warning(f"[LTAERPRatesSync] Skipping invalid rate: {rate}")
                    stats["errors"] += 1
                    continue

                # Map vehicle type string to integer
                vehicle_type = self._map_vehicle_type(vehicle_type_str)

                # Map day type to day_of_week
                day_of_week = self._map_day_type(day_type)

                # Parse effective date
                try:
                    effective_from = datetime.strptime(effective_date_str, "%Y-%m-%d").date()
                except (ValueError, TypeError) as e:
                    logger.warning(f"Invalid effective date '{effective_date_str}': {e}. Using today's date.")
                    effective_from = date.today()

                # Group key: (zone_id, vehicle_type, day_of_week, effective_from)
                key = (zone_id, vehicle_type, day_of_week, effective_from)

                if key not in grouped_rates:
                    grouped_rates[key] = []

                grouped_rates[key].append({
                    "start_time": start_time,
                    "end_time": end_time,
                    "charge": charge
                })

            except Exception as e:
                logger.error(f"[LTAERPRatesSync] Error parsing rate: {e}")
                stats["errors"] += 1

        # Convert grouped rates to JSONB time_prices format
        for (zone_id, vehicle_type, day_of_week, effective_from), rate_list in grouped_rates.items():
            try:
                # Generate JSONB time_prices with 2-minute slots
                time_prices = self._generate_time_prices_jsonb(rate_list)

                # Check if record exists
                existing = db.query(TollTimeTable).filter(
                    TollTimeTable.zone_id == zone_id,
                    TollTimeTable.vehicle_type == vehicle_type,
                    TollTimeTable.day_of_week == day_of_week,
                    TollTimeTable.effective_from == effective_from
                ).first()

                if existing:
                    # Update existing
                    existing.time_prices = time_prices
                    existing.updated_at = datetime.utcnow()
                    stats["updated"] += 1
                else:
                    # Insert new
                    new_record = TollTimeTable(
                        zone_id=zone_id,
                        vehicle_type=vehicle_type,
                        day_of_week=day_of_week,
                        time_prices=time_prices,
                        effective_from=effective_from,
                        is_public_holiday=(day_of_week == 0)
                    )
                    db.add(new_record)
                    stats["inserted"] += 1

            except Exception as e:
                logger.error(f"[LTAERPRatesSync] Error updating rate for {zone_id}: {e}")
                stats["errors"] += 1

        db.commit()
        logger.info(f"[LTAERPRatesSync] Update complete: {stats}")
        return stats

    def _generate_time_prices_jsonb(self, rate_list: List[Dict]) -> Dict[str, float]:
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

    def _map_vehicle_type(self, vehicle_type_str: str) -> int:
        """Map LTA vehicle type string to integer"""
        mapping = {
            "Passenger Cars": 1,
            "Motorcycles": 2,
            "Light Goods Vehicles": 1,
            "Heavy Goods Vehicles": 3,
            "Taxis": 1,
            "Buses": 3,
        }
        return mapping.get(vehicle_type_str, 1)

    def _map_day_type(self, day_type: str) -> int:
        """
        Map LTA day type to day_of_week integer.

        LTA format: "Weekdays", "Saturday", "Sunday/Public Holiday"
        Our format: 0=Holiday, 1-5=Mon-Fri, 6=Sat, 7=Sun
        """
        if "Public Holiday" in day_type or day_type == "Public Holiday":
            return 0
        elif day_type == "Saturday":
            return 6
        elif day_type == "Sunday":
            return 7
        else:  # Weekdays
            # Return 1-5 for Monday-Friday (LTA doesn't distinguish)
            # We'll create entries for all weekdays
            return 1  # Default to Monday

    async def sync_from_lta(self, db: Session) -> Dict:
        """
        Main sync function: fetch from LTA and update database.

        Returns:
            Sync statistics and status
        """
        sync_started = datetime.utcnow()

        # Create sync log entry
        sync_log = LTASyncLog(
            sync_type="erp_rates",
            sync_status="running",
            sync_started_at=sync_started
        )
        db.add(sync_log)
        db.commit()

        try:
            # Fetch rates
            rates = await self.fetch_erp_rates()

            # Update database
            stats = self.parse_and_update_rates(db, rates)

            # Trigger in-memory cache refresh
            refresh_cache()

            # Update sync log
            sync_log.sync_status = "success"
            sync_log.records_fetched = len(rates)
            sync_log.records_inserted = stats["inserted"]
            sync_log.records_updated = stats["updated"]
            sync_log.sync_completed_at = datetime.utcnow()
            sync_log.duration_seconds = int((sync_log.sync_completed_at - sync_started).total_seconds())
            db.commit()

            logger.info(f"[LTAERPRatesSync] Sync completed successfully: {stats}")

            return {
                "status": "success",
                "records_fetched": len(rates),
                "records_inserted": stats["inserted"],
                "records_updated": stats["updated"],
                "errors": stats["errors"],
                "duration_seconds": sync_log.duration_seconds
            }

        except Exception as e:
            # Update sync log with error
            sync_log.sync_status = "failed"
            sync_log.error_message = str(e)
            sync_log.sync_completed_at = datetime.utcnow()
            sync_log.duration_seconds = int((sync_log.sync_completed_at - sync_started).total_seconds())
            db.commit()

            logger.error(f"[LTAERPRatesSync] Sync failed: {e}")

            return {
                "status": "failed",
                "error": str(e),
                "duration_seconds": sync_log.duration_seconds
            }

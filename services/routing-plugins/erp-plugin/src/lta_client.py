"""
LTA DataMall API Client for fetching ERP rates
"""

import httpx
from typing import List, Dict, Optional
from datetime import datetime
from src.config import settings


class LTADataMallClient:
    """Client for LTA DataMall API"""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.lta.api_key
        self.base_url = settings.lta.base_url
        self.timeout = settings.lta.timeout

        if not self.api_key:
            raise ValueError("LTA API Key is required")

        self.headers = {
            "AccountKey": self.api_key,
            "accept": "application/json"
        }

    async def fetch_erp_rates(self, skip: int = 0) -> Dict:
        """
        Fetch ERP rates from LTA DataMall.

        Args:
            skip: Number of records to skip (for pagination)

        Returns:
            Dict with 'value' containing list of ERP rate records

        LTA API Response Format:
        {
            "value": [
                {
                    "VehicleType": "Passenger Cars/Light Goods Vehicles/Taxis",
                    "DayType": "Weekdays",
                    "StartTime": "07:30",
                    "EndTime": "08:00",
                    "ZoneID": "CT1",
                    "ChargeAmount": 2.00,
                    "EffectiveDate": "2024-01-01"
                }
            ]
        }
        """
        url = f"{self.base_url}/ERPRates"
        params = {"$skip": skip} if skip > 0 else None

        async with httpx.AsyncClient() as client:
            response = await client.get(
                url,
                headers=self.headers,
                params=params,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()

    async def fetch_all_erp_rates(self) -> List[Dict]:
        """
        Fetch all ERP rates with pagination.

        Returns:
            List of all ERP rate records
        """
        all_rates = []
        skip = 0
        batch_size = 500  # LTA returns max 500 records per request

        while True:
            data = await self.fetch_erp_rates(skip=skip)
            records = data.get("value", [])

            if not records:
                break

            all_rates.extend(records)

            # If we got less than batch_size, we've reached the end
            if len(records) < batch_size:
                break

            skip += batch_size

        return all_rates

    def parse_erp_rate(self, record: Dict) -> Dict:
        """
        Parse LTA ERP rate record into standardized format.

        Args:
            record: LTA API record

        Returns:
            Parsed record with standardized field names
        """
        return {
            "zone_id": record.get("ZoneID"),
            "vehicle_type": record.get("VehicleType"),
            "day_type": record.get("DayType"),
            "start_time": record.get("StartTime"),
            "end_time": record.get("EndTime"),
            "rate": float(record.get("ChargeAmount", 0)),
            "effective_from": record.get("EffectiveDate")
        }

    async def get_latest_rates(self) -> List[Dict]:
        """
        Get latest ERP rates from LTA DataMall.

        Returns:
            List of parsed ERP rates
        """
        raw_rates = await self.fetch_all_erp_rates()
        return [self.parse_erp_rate(record) for record in raw_rates]


# Sync client (non-async) for use in schedulers
class LTADataMallSyncClient:
    """Synchronous client for LTA DataMall API"""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.lta.api_key
        self.base_url = settings.lta.base_url
        self.timeout = settings.lta.timeout

        if not self.api_key:
            raise ValueError("LTA API Key is required")

        self.headers = {
            "AccountKey": self.api_key,
            "accept": "application/json"
        }

    def fetch_erp_rates(self, skip: int = 0) -> Dict:
        """Fetch ERP rates (synchronous)"""
        import requests

        url = f"{self.base_url}/ERPRates"
        params = {"$skip": skip} if skip > 0 else None

        response = requests.get(
            url,
            headers=self.headers,
            params=params,
            timeout=self.timeout
        )
        response.raise_for_status()
        return response.json()

    def fetch_all_erp_rates(self) -> List[Dict]:
        """Fetch all ERP rates with pagination (synchronous)"""
        all_rates = []
        skip = 0
        batch_size = 500

        while True:
            data = self.fetch_erp_rates(skip=skip)
            records = data.get("value", [])

            if not records:
                break

            all_rates.extend(records)

            if len(records) < batch_size:
                break

            skip += batch_size

        return all_rates

    def parse_erp_rate(self, record: Dict) -> Dict:
        """Parse LTA ERP rate record"""
        return {
            "zone_id": record.get("ZoneID"),
            "vehicle_type": record.get("VehicleType"),
            "day_type": record.get("DayType"),
            "start_time": record.get("StartTime"),
            "end_time": record.get("EndTime"),
            "rate": float(record.get("ChargeAmount", 0)),
            "effective_from": record.get("EffectiveDate")
        }

    def get_latest_rates(self) -> List[Dict]:
        """Get latest ERP rates (synchronous)"""
        raw_rates = self.fetch_all_erp_rates()
        return [self.parse_erp_rate(record) for record in raw_rates]
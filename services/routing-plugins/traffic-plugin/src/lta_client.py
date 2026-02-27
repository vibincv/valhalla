"""
LTA DataMall API Client - Traffic Incidents
"""
import httpx
import logging
from typing import List, Dict
from src.config import settings

logger = logging.getLogger(__name__)


class LTATrafficClient:
    """Fetches live traffic data from LTA DataMall"""

    def __init__(self):
        self.api_key = settings.lta_api_key
        self.base_url = settings.lta_base_url
        self.timeout = settings.lta_timeout
        self.headers = {
            "AccountKey": self.api_key,
            "accept": "application/json"
        }

    async def fetch_incidents(self) -> List[Dict]:
        """
        Fetch live traffic incidents from LTA.

        LTA Response format:
        {
          "value": [
            {
              "Type": "Accident",
              "Latitude": 1.360,
              "Longitude": 103.96,
              "Message": "(16/2)12:23 Accident on TPE..."
            }
          ]
        }
        """
        url = f"{self.base_url}/TrafficIncidents"

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    headers=self.headers,
                    timeout=self.timeout
                )
                response.raise_for_status()
                data = response.json()
                incidents = data.get("value", [])
                logger.info(f"Fetched {len(incidents)} incidents from LTA")
                return incidents

        except httpx.HTTPStatusError as e:
            logger.error(f"LTA API HTTP error: {e.response.status_code} - {e.response.text}")
            raise
        except httpx.ConnectError as e:
            logger.error(f"LTA API connection failed: {e}")
            raise
        except httpx.TimeoutException as e:
            logger.error(f"LTA API timeout: {e}")
            raise
        except (ValueError, KeyError) as e:
            logger.error(f"LTA API response parsing failed: {e}")
            raise

    async def fetch_speed_bands(self) -> List[Dict]:
        """
        Fetch real-time traffic speed bands from LTA.

        LTA Response format:
        {
          "value": [
            {
              "LinkID": "103001801",
              "RoadName": "Pan Island Expressway",
              "RoadCategory": "A",
              "SpeedBand": 3,
              "MinimumSpeed": 40,
              "MaximumSpeed": 60,
              "StartLat": 1.32743,
              "StartLon": 103.87234,
              "EndLat": 1.32801,
              "EndLon": 103.87456
            }
          ]
        }

        Speed Bands (1-8):
        - 1-2: Very fast (>60 km/h) - Free flow
        - 3-4: Fast (40-60 km/h) - Light traffic
        - 5-6: Slow (20-40 km/h) - Heavy traffic
        - 7-8: Very slow (<20 km/h) - Congestion
        """
        url = f"{self.base_url}/v4/TrafficSpeedBands"

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    headers=self.headers,
                    timeout=self.timeout
                )
                response.raise_for_status()
                data = response.json()
                speed_bands = data.get("value", [])
                logger.info(f"Fetched {len(speed_bands)} speed bands from LTA")
                return speed_bands

        except httpx.HTTPStatusError as e:
            logger.error(f"LTA SpeedBands API HTTP error: {e.response.status_code} - {e.response.text}")
            raise
        except httpx.ConnectError as e:
            logger.error(f"LTA SpeedBands API connection failed: {e}")
            raise
        except httpx.TimeoutException as e:
            logger.error(f"LTA SpeedBands API timeout: {e}")
            raise
        except (ValueError, KeyError) as e:
            logger.error(f"LTA SpeedBands API response parsing failed: {e}")
            raise

    async def fetch_travel_times(self) -> list:
        """
        Fetch estimated travel times for expressway segments from LTA.

        LTA Response format:
        {
          "value": [
            {
              "Name": "AYE",
              "Direction": 2,
              "FarEndPoint": "CITY",
              "StartPoint": "PIONEER CIRCUS",
              "EndPoint": "JALAN BOON LAY",
              "EstTime": 1
            }
          ]
        }

        Coverage: 192 segments across AYE, BKE, CTE, ECP, KJE, PIE, SLE, TPE
        Update frequency: ~4-5 minutes (batch-synchronized)
        """
        url = f"{self.base_url}/EstTravelTimes"

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    headers=self.headers,
                    timeout=self.timeout
                )
                response.raise_for_status()
                data = response.json()
                travel_times = data.get("value", [])
                logger.info(f"Fetched {len(travel_times)} travel time segments from LTA")
                return travel_times

        except httpx.HTTPStatusError as e:
            logger.error(f"LTA TravelTimes API HTTP error: {e.response.status_code} - {e.response.text}")
            raise
        except httpx.ConnectError as e:
            logger.error(f"LTA TravelTimes API connection failed: {e}")
            raise
        except httpx.TimeoutException as e:
            logger.error(f"LTA TravelTimes API timeout: {e}")
            raise
        except (ValueError, KeyError) as e:
            logger.error(f"LTA TravelTimes API response parsing failed: {e}")
            raise

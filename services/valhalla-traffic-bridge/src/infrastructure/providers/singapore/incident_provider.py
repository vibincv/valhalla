"""
Singapore LTA Traffic Incident Provider

Implements: TrafficIncidentProvider (abstract base)
API: LTA TrafficIncidents
"""

import logging
from typing import Dict, List
import httpx

from src.domain.interfaces import TrafficIncidentProvider

logger = logging.getLogger(__name__)


class LTAIncidentProvider(TrafficIncidentProvider):
    """
    Singapore LTA incident provider.

    Single Responsibility: Only fetches incidents from LTA API.
    """

    def __init__(self, traffic_api_url: str):
        """
        Initialize Singapore incident provider.

        Args:
            traffic_api_url: URL of traffic-plugin service (e.g., http://traffic-plugin:8000)
        """
        self.traffic_api_url = traffic_api_url
        self._client = httpx.AsyncClient(timeout=10.0)

    async def get_incidents(self, polyline: str) -> List[Dict]:
        """
        Fetch traffic incidents from LTA API.

        Args:
            polyline: Encoded route polyline

        Returns:
            List of incidents in standardized format
        """
        try:
            response = await self._client.post(
                f"{self.traffic_api_url}/traffic/incidents/along-route",
                json={"polyline": polyline, "buffer_meters": 500}
            )
            response.raise_for_status()
            data = response.json()

            # Standardize format
            incidents = []
            for incident in data.get("incidents", []):
                incidents.append({
                    "type": incident.get("Type", "Unknown"),
                    "message": incident.get("Message", ""),
                    "lat": incident.get("Latitude", 0.0),
                    "lon": incident.get("Longitude", 0.0),
                    "severity": self._map_severity(incident.get("Type", "Unknown"))
                })

            logger.info(f"Fetched {len(incidents)} incidents from LTA")
            return incidents

        except Exception as e:
            logger.error(f"Error fetching incidents: {e}")
            return []

    def _map_severity(self, incident_type: str) -> int:
        """
        Map LTA incident type to severity (1-5).

        Args:
            incident_type: LTA incident type

        Returns:
            Severity level (1=minor, 5=severe)
        """
        severity_map = {
            "Accident": 5,
            "Road Block": 5,
            "Heavy Traffic": 3,
            "Roadwork": 2,
            "Vehicle breakdown": 2,
            "Obstacle": 3,
        }
        return severity_map.get(incident_type, 1)

    async def close(self):
        """Close HTTP client."""
        await self._client.aclose()

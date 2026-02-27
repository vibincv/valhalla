"""
Domain Interfaces (SOLID Principles)

Following:
- Interface Segregation Principle: Small, focused interfaces
- Dependency Inversion Principle: Abstractions, not concretions
- Liskov Substitution Principle: Any implementation can be swapped
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional


class TrafficIncidentProvider(ABC):
    """
    Interface for fetching traffic incidents.

    Implementations: LTA (Singapore), NYC DOT, Google Traffic, etc.
    """

    @abstractmethod
    async def get_incidents(self, polyline: str) -> List[Dict]:
        """
        Get traffic incidents along a route.

        Args:
            polyline: Encoded route polyline

        Returns:
            List of incidents with standardized format:
            [
                {
                    "type": "Accident" | "Roadwork" | "Road Block",
                    "message": str,
                    "lat": float,
                    "lon": float,
                    "severity": int  # 1-5
                }
            ]
        """
        pass


class TrafficSpeedProvider(ABC):
    """
    Interface for fetching real-time traffic speeds.

    Implementations: LTA SpeedBands, Google Traffic, HERE, TomTom, etc.
    """

    @abstractmethod
    async def get_speeds(self, route_data: Dict) -> Dict:
        """
        Get real-time speeds for roads in route.

        Args:
            route_data: Route information with road names/IDs

        Returns:
            {
                "matched_roads": int,
                "total_roads": int,
                "average_speed_kmh": float,
                "speed_factor": float,  # 0.0-1.0
                "data_available": bool
            }
        """
        pass


class TrafficEstimateProvider(ABC):
    """
    Interface for fetching travel time estimates.

    Implementations: LTA EstTravelTimes, Google Directions, etc.

    Note: Providers handle expressway/highway detection internally.
    This keeps detection logic close to the data source.
    """

    @abstractmethod
    async def get_estimates(self, route_data: Dict) -> Dict:
        """
        Get travel time estimates for route.

        Provider detects relevant segments (expressways, highways, etc.)
        and returns estimates.

        Args:
            route_data: Route information with road names from Valhalla
            {
                "trip": {
                    "legs": [
                        {
                            "maneuvers": [
                                {
                                    "street_names": ["Pan Island Expressway"],
                                    "length": 5.2,
                                    "time": 300
                                }
                            ]
                        }
                    ]
                }
            }

        Returns:
            {
                "matched_segments": int,
                "total_segments": int,
                "total_time_minutes": float,
                "data_available": bool,
                "expressway_count": int  # optional, for tracking
            }
        """
        pass


class CostCalculator(ABC):
    """
    Interface for calculating traffic-adjusted costs.

    Single Responsibility: Only calculates costs from traffic data.
    Does NOT fetch data (that's the providers' job).
    """

    @abstractmethod
    def calculate_cost(
        self,
        base_time: float,
        incidents: List[Dict],
        speed_info: Dict,
        estimate_info: Optional[Dict] = None
    ) -> Dict:
        """
        Calculate traffic-adjusted cost from traffic data.

        Args:
            base_time: Base travel time (seconds)
            incidents: List of incidents from ITrafficIncidentProvider
            speed_info: Speed data from ITrafficSpeedProvider
            estimate_info: Optional estimates from ITrafficEstimateProvider

        Returns:
            {
                "adjusted_time": float,
                "delay": float,
                "speed_factor": float,
                "congestion_level": str,
                "confidence": float
            }
        """
        pass


class TrafficDataCombiner(ABC):
    """
    Interface for combining multiple traffic data sources.

    Single Responsibility: Combines data from different providers.
    Strategy Pattern: Different regions may combine differently.
    """

    @abstractmethod
    def combine_sources(
        self,
        expressway_info: Optional[Dict],
        speed_info: Optional[Dict],
        route_data: Dict
    ) -> Dict:
        """
        Combine expressway estimates with speed band data.

        Args:
            expressway_info: Data from ITrafficEstimateProvider
            speed_info: Data from ITrafficSpeedProvider
            route_data: Original route data for distance weighting

        Returns:
            Combined speed information with confidence score
        """
        pass

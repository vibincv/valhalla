"""
Traffic Provider Factory (SOLID - Open/Closed Principle)

Makes it EASY to add new regions!

To add New York:
1. Create infrastructure/providers/newyork/ directory
2. Implement the 4 interfaces for NYC (IncidentProvider, SpeedProvider, EstimateProvider, DataCombiner)
3. Add "newyork" entry to PROVIDERS dict below
4. Done! No other code changes needed!

Note: Expressway/highway detection is handled internally by EstimateProvider (simpler architecture).
"""

import logging
from typing import Dict

from src.application.traffic_service import TrafficService

# Import Singapore providers (LTA implementations)
from src.infrastructure.providers.singapore import (
    LTAIncidentProvider,
    LTASpeedProvider,
    LTAEstimateProvider,
    LTADataCombiner,
)

# When you add New York, import here:
# from src.infrastructure.providers.newyork import (
#     NewYorkIncidentProvider,
#     NewYorkSpeedProvider,
#     ...
# )

logger = logging.getLogger(__name__)


class TrafficProviderFactory:
    """
    Factory to create region-specific traffic services.

    SOLID Principles:
    - Open/Closed: Add new regions without modifying existing code
    - Dependency Inversion: Returns abstractions, not concrete types
    - Single Responsibility: Only creates and wires dependencies
    """

    # Registry of available providers by region
    PROVIDERS = {
        "singapore": {
            "incident": LTAIncidentProvider,
            "speed": LTASpeedProvider,
            "estimate": LTAEstimateProvider,
            "data_combiner": LTADataCombiner,
        },
        # To add New York, implement 4 providers:
        # "newyork": {
        #     "incident": NYCIncidentProvider,
        #     "speed": NYCSpeedProvider,
        #     "estimate": NYCEstimateProvider,
        #     "data_combiner": NYCDataCombiner,
        # },
    }

    @classmethod
    def create_traffic_service(
        cls,
        region: str,
        traffic_api_url: str
    ) -> TrafficService:
        """
        Create a traffic service for the specified region.

        This is dependency injection in action!
        The service doesn't know about concrete implementations.

        Args:
            region: Region name ("singapore", "newyork", etc.)
            traffic_api_url: URL of traffic-plugin service

        Returns:
            TrafficService configured for the region

        Raises:
            ValueError: If region not supported

        Example:
            # Create Singapore service
            service = TrafficProviderFactory.create_traffic_service(
                region="singapore",
                traffic_api_url="http://traffic-plugin:8000"
            )

            # To add New York support:
            # service = TrafficProviderFactory.create_traffic_service(
            #     region="newyork",
            #     traffic_api_url="http://traffic-plugin-newyork:8000"
            # )
        """
        region_lower = region.lower()

        if region_lower not in cls.PROVIDERS:
            raise ValueError(
                f"Unsupported region: {region}. "
                f"Available: {list(cls.PROVIDERS.keys())}"
            )

        providers = cls.PROVIDERS[region_lower]

        logger.info(f"Creating traffic service for region: {region}")

        # Create concrete implementations
        incident_provider = providers["incident"](traffic_api_url)
        speed_provider = providers["speed"](traffic_api_url)
        estimate_provider = providers["estimate"](traffic_api_url)
        data_combiner = providers["data_combiner"]()

        # Inject all dependencies into service
        # Note: Expressway detection is now handled internally by estimate_provider
        return TrafficService(
            incident_provider=incident_provider,
            speed_provider=speed_provider,
            estimate_provider=estimate_provider,
            data_combiner=data_combiner,
        )

    @classmethod
    def supported_regions(cls) -> list:
        """Get list of supported regions."""
        return list(cls.PROVIDERS.keys())

    @classmethod
    def is_region_supported(cls, region: str) -> bool:
        """Check if a region is supported."""
        return region.lower() in cls.PROVIDERS


# Convenience function for default region
def create_default_traffic_service(traffic_api_url: str) -> TrafficService:
    """
    Create traffic service for default region (Singapore).

    Args:
        traffic_api_url: URL of traffic-plugin service

    Returns:
        TrafficService for Singapore
    """
    return TrafficProviderFactory.create_traffic_service(
        region="singapore",
        traffic_api_url=traffic_api_url
    )

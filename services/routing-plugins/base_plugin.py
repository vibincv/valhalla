"""
Base Plugin Interface for Routing Plugins

All routing plugins (ERP, Traffic, etc.) must implement this interface.
"""

from abc import ABC, abstractmethod
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class PluginInfo:
    """Plugin metadata"""
    name: str
    version: str
    description: str
    endpoints: List[str]


@dataclass
class PluginHealth:
    """Plugin health status"""
    status: str  # 'healthy', 'degraded', 'unhealthy'
    plugin_name: str
    version: str
    checks: Dict[str, bool]
    message: str = ""


class RoutingPlugin(ABC):
    """
    Base interface for all routing plugins.

    Each plugin is an independent microservice that enhances routing
    with additional data (tolls, traffic, parking, etc.)
    """

    @abstractmethod
    def get_info(self) -> PluginInfo:
        """
        Get plugin metadata.

        Returns:
            PluginInfo with name, version, description, and endpoints
        """
        pass

    @abstractmethod
    def initialize(self, config: Dict) -> bool:
        """
        Initialize plugin with configuration.

        Args:
            config: Plugin configuration dictionary

        Returns:
            True if initialization successful, False otherwise
        """
        pass

    @abstractmethod
    def health_check(self) -> PluginHealth:
        """
        Check plugin health status.

        Returns:
            PluginHealth with status and component checks
        """
        pass

    @abstractmethod
    def shutdown(self):
        """
        Gracefully shutdown plugin and cleanup resources.
        """
        pass


class DataFetcherPlugin(RoutingPlugin):
    """
    Base class for plugins that fetch external data (LTA DataMall, etc.)
    """

    @abstractmethod
    def fetch_data(self) -> bool:
        """
        Fetch latest data from external source.

        Returns:
            True if fetch successful, False otherwise
        """
        pass

    @abstractmethod
    def get_last_sync(self) -> Dict:
        """
        Get last sync information.

        Returns:
            Dict with last_sync_time, next_sync_time, status
        """
        pass


class CalculationPlugin(RoutingPlugin):
    """
    Base class for plugins that perform calculations (toll, cost, etc.)
    """

    @abstractmethod
    def calculate(self, input_data: Dict) -> Dict:
        """
        Perform plugin-specific calculation.

        Args:
            input_data: Input data for calculation

        Returns:
            Calculation result as dictionary
        """
        pass

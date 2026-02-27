"""
Singapore traffic providers using LTA DataMall APIs

Pythonic naming: No "I" prefix for interfaces, "LTA" prefix for implementations.
Note: Expressway detection is handled internally by EstimateProvider.
"""

from .incident_provider import LTAIncidentProvider
from .speed_provider import LTASpeedProvider
from .estimate_provider import LTAEstimateProvider
from .data_combiner import LTADataCombiner

__all__ = [
    'LTAIncidentProvider',
    'LTASpeedProvider',
    'LTAEstimateProvider',
    'LTADataCombiner',
]

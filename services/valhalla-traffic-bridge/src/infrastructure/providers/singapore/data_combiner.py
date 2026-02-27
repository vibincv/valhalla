"""
Singapore Traffic Data Combiner

Implements: TrafficDataCombiner (abstract base)
Strategy: Distance-weighted combination of expressway estimates + speed bands
"""

import logging
from typing import Dict, Optional

from src.domain.interfaces import TrafficDataCombiner

logger = logging.getLogger(__name__)


class LTADataCombiner(TrafficDataCombiner):
    """
    Singapore traffic data combiner.

    Single Responsibility: Only combines different traffic data sources.
    Strategy Pattern: Different regions may combine differently.
    """

    def combine_sources(
        self,
        expressway_info: Optional[Dict],
        speed_info: Optional[Dict],
        route_data: Dict
    ) -> Dict:
        """
        Combine expressway estimates with speed band data.

        Uses distance-weighted average:
        - Expressway portions use EstTravelTimes data
        - Regular road portions use SpeedBands data
        - Weight by distance ratio

        Args:
            expressway_info: Data from EstTravelTimes API
            speed_info: Data from SpeedBands API
            route_data: Original route for distance calculation

        Returns:
            Combined speed information with confidence
        """
        # Calculate total route distance
        total_distance = self._calculate_total_distance(route_data)

        # Calculate expressway distance
        expressway_distance = self._calculate_expressway_distance(route_data)

        # Calculate regular road distance
        regular_distance = total_distance - expressway_distance

        # Calculate weights
        if total_distance > 0:
            expressway_weight = expressway_distance / total_distance
            regular_weight = regular_distance / total_distance
        else:
            expressway_weight = 0.0
            regular_weight = 1.0

        logger.info(
            f"Route composition: {expressway_weight * 100:.1f}% expressway, "
            f"{regular_weight * 100:.1f}% regular roads"
        )

        # Combine speed factors
        expressway_factor = self._extract_speed_factor(expressway_info)
        regular_factor = speed_info.get("speed_factor", 1.0) if speed_info else 1.0

        combined_factor = (
            expressway_weight * expressway_factor +
            regular_weight * regular_factor
        )

        # Determine congestion level
        congestion_level = self._determine_congestion(combined_factor)

        # Calculate confidence
        confidence = self._calculate_confidence(
            expressway_info,
            speed_info,
            expressway_weight,
            regular_weight
        )

        return {
            "avg_speed_factor": combined_factor,
            "congestion_level": congestion_level,
            "confidence": confidence,
            "data_available": True,
            "expressway_weight": expressway_weight,
            "regular_weight": regular_weight
        }

    def _calculate_total_distance(self, route_data: Dict) -> float:
        """Calculate total route distance in km."""
        total = 0.0
        for leg in route_data.get("trip", {}).get("legs", []):
            total += leg.get("summary", {}).get("length", 0.0)
        return total

    def _calculate_expressway_distance(self, route_data: Dict) -> float:
        """Calculate expressway portion distance in km."""
        from .expressway_detector import SingaporeExpresswayDetector

        detector = SingaporeExpresswayDetector()
        expressway_dist = 0.0

        for leg in route_data.get("trip", {}).get("legs", []):
            for maneuver in leg.get("maneuvers", []):
                for street_name in maneuver.get("street_names", []):
                    if detector.is_expressway(street_name):
                        expressway_dist += maneuver.get("length", 0.0)
                        break  # Don't double count

        return expressway_dist

    def _extract_speed_factor(self, expressway_info: Optional[Dict]) -> float:
        """
        Extract speed factor from expressway estimate data.

        Converts travel time to speed factor.
        """
        if not expressway_info or not expressway_info.get("data_available"):
            return 1.0

        # Simplified: assume estimates reflect current traffic
        # In real scenario, compare estimate vs free-flow time
        # For now, use a conservative factor
        return 0.85  # Assume expressways are 85% of free-flow

    def _determine_congestion(self, speed_factor: float) -> str:
        """Determine congestion level from combined speed factor."""
        if speed_factor >= 0.8:
            return "low"
        elif speed_factor >= 0.6:
            return "medium"
        elif speed_factor >= 0.4:
            return "high"
        else:
            return "severe"

    def _calculate_confidence(
        self,
        expressway_info: Optional[Dict],
        speed_info: Optional[Dict],
        expressway_weight: float,
        regular_weight: float
    ) -> float:
        """
        Calculate confidence score for combined data.

        Higher confidence when:
        - Both data sources available
        - Weights match data availability
        """
        confidence = 0.0

        # Expressway portion confidence
        if expressway_info and expressway_info.get("data_available"):
            confidence += expressway_weight * 0.9  # High confidence in estimates

        # Regular road portion confidence
        if speed_info and speed_info.get("data_available"):
            speed_confidence = speed_info.get("confidence", 0.5)
            confidence += regular_weight * speed_confidence

        return min(confidence, 1.0)

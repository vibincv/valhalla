"""
ETA Adjuster — calculates adjusted ETA based on nearby incidents
"""
import logging
from typing import List
from src.models import NearbyIncident

logger = logging.getLogger(__name__)

# Max total ETA adjustment cap (don't increase ETA by more than 80%)
MAX_ADJUSTMENT = 0.80


def calculate_adjustment_factor(incidents: List[NearbyIncident]) -> float:
    """
    Calculate total ETA adjustment factor from nearby incidents.

    Logic:
    - Each incident adds its penalty to the multiplier
    - Multiple incidents of same type don't stack fully (diminishing returns)
    - Total capped at MAX_ADJUSTMENT (80%)

    Returns:
        float: adjustment factor e.g. 0.25 means +25% time
    """
    if not incidents:
        return 0.0

    # Group by incident type — only take the worst of each type (no full stacking)
    type_penalties = {}
    for inc in incidents:
        inc_type = inc.type
        if inc_type not in type_penalties or inc.eta_penalty > type_penalties[inc_type]:
            type_penalties[inc_type] = inc.eta_penalty

    # Sum unique type penalties with diminishing returns
    total = 0.0
    sorted_penalties = sorted(type_penalties.values(), reverse=True)

    for i, penalty in enumerate(sorted_penalties):
        # First incident: full penalty, subsequent ones: 50% each
        if i == 0:
            total += penalty
        else:
            total += penalty * 0.5

    total = min(total, MAX_ADJUSTMENT)

    logger.info(
        f"ETA adjustment: {len(incidents)} incidents → "
        f"+{total*100:.1f}% ({len(type_penalties)} unique types)"
    )
    return round(total, 4)


def adjust_eta(original_seconds: float, incidents: List[NearbyIncident]) -> dict:
    """
    Apply traffic incident penalties to ETA.

    Args:
        original_seconds: Original ETA from Valhalla in seconds
        incidents: List of nearby incidents

    Returns:
        dict with original, adjusted duration and factor
    """
    factor = calculate_adjustment_factor(incidents)
    adjusted = original_seconds * (1 + factor)

    return {
        "original_duration_seconds": round(original_seconds, 1),
        "adjusted_duration_seconds": round(adjusted, 1),
        "adjustment_factor": factor,
    }

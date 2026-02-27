"""
Incident Detector — finds traffic incidents near a route
"""
import math
import logging
from typing import List, Tuple
from src.models import TrafficIncident, NearbyIncident, INCIDENT_ETA_PENALTY
from src.config import settings

logger = logging.getLogger(__name__)


def decode_polyline(encoded: str) -> List[Tuple[float, float]]:
    """
    Decode a Google-encoded polyline into list of (lat, lon) tuples.
    Valhalla uses the same encoding format.
    """
    coords = []
    index = 0
    lat = 0
    lon = 0

    while index < len(encoded):
        # Decode latitude
        b, shift, result = 0, 0, 0
        while True:
            b = ord(encoded[index]) - 63
            index += 1
            result |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        dlat = ~(result >> 1) if result & 1 else result >> 1
        lat += dlat

        # Decode longitude
        b, shift, result = 0, 0, 0
        while True:
            b = ord(encoded[index]) - 63
            index += 1
            result |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        dlon = ~(result >> 1) if result & 1 else result >> 1
        lon += dlon

        coords.append((lat / 1e6, lon / 1e6))

    return coords


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate distance in meters between two coordinates using Haversine formula.
    """
    R = 6371000  # Earth radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def min_distance_to_route(incident_lat: float, incident_lon: float,
                           route_coords: List[Tuple[float, float]]) -> float:
    """
    Find the minimum distance from an incident point to any point on the route.
    Samples every 5th point for performance on long routes.
    """
    min_dist = float("inf")
    step = max(1, len(route_coords) // 200)  # sample at most ~200 points

    for i in range(0, len(route_coords), step):
        lat, lon = route_coords[i]
        dist = haversine_distance(incident_lat, incident_lon, lat, lon)
        if dist < min_dist:
            min_dist = dist

    return min_dist


def find_incidents_near_route(
    incidents: List[dict],
    route_coords: List[Tuple[float, float]],
    radius_meters: float = None
) -> List[NearbyIncident]:
    """
    Find all incidents within radius_meters of the route.
    Returns list of NearbyIncident with distance and ETA penalty.
    """
    if radius_meters is None:
        radius_meters = settings.incident_search_radius_meters  # type: ignore

    nearby = []

    for raw in incidents:
        inc_lat = raw.get("Latitude", 0)
        inc_lon = raw.get("Longitude", 0)
        inc_type = raw.get("Type", "Unknown")
        message = raw.get("Message", "")

        dist = min_distance_to_route(inc_lat, inc_lon, route_coords)

        if dist <= radius_meters:
            # Look up ETA penalty for this incident type
            penalty = 0.0
            for known_type, known_penalty in INCIDENT_ETA_PENALTY.items():
                if known_type.value.lower() in inc_type.lower():
                    penalty = known_penalty
                    break

            nearby.append(NearbyIncident(
                type=inc_type,
                latitude=inc_lat,
                longitude=inc_lon,
                message=message,
                distance_meters=round(dist, 1),
                eta_penalty=penalty
            ))
            logger.debug(f"Incident near route: {inc_type} at {dist:.0f}m — penalty {penalty*100:.0f}%")

    nearby.sort(key=lambda x: x.distance_meters)
    return nearby

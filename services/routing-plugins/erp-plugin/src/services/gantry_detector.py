"""
Gantry Detector Service - Find gantries along route
"""

from typing import List, Tuple, Optional
from sqlalchemy.orm import Session
from shapely.geometry import Point, LineString
from shapely import wkt
import polyline as polyline_lib

from src.models import TollGantry
from src.database import get_db


class GantryDetector:
    """Detect ERP gantries along a route"""

    def __init__(self, db: Session):
        self.db = db
        self.tolerance_meters = 50  # Distance tolerance for gantry detection

    def decode_polyline(self, encoded_polyline: str) -> List[Tuple[float, float]]:
        """
        Decode polyline string to list of coordinates.

        Args:
            encoded_polyline: Encoded polyline string

        Returns:
            List of (lat, lng) tuples
        """
        try:
            # Valhalla uses 6 decimal precision (not Google's 5)
            return polyline_lib.decode(encoded_polyline, 6)
        except Exception as e:
            raise ValueError(f"Failed to decode polyline: {e}")

    def get_all_active_gantries(self) -> List[TollGantry]:
        """
        Get all active toll gantries from database.

        Returns:
            List of active TollGantry objects
        """
        return self.db.query(TollGantry).filter(
            TollGantry.is_active == True
        ).all()

    def create_route_linestring(self, coordinates: List[Tuple[float, float]]) -> LineString:
        """
        Create Shapely LineString from coordinates.

        Args:
            coordinates: List of (lat, lng) tuples

        Returns:
            Shapely LineString object
        """
        # Convert lat/lng to lng/lat for Shapely (x, y order)
        points = [(lng, lat) for lat, lng in coordinates]
        return LineString(points)

    def is_gantry_on_route(
        self,
        gantry: TollGantry,
        route_line: LineString,
        tolerance_meters: float = 15
    ) -> bool:
        """
        Check if gantry is close to the route.

        Args:
            gantry: TollGantry object
            route_line: Shapely LineString of route
            tolerance_meters: Distance tolerance in meters

        Returns:
            True if gantry is within tolerance of route
        """
        # Create point for gantry (lng/lat order for Shapely)
        gantry_point = Point(float(gantry.longitude), float(gantry.latitude))

        # Calculate distance in degrees (approximate)
        # 1 degree = ~111km at equator
        tolerance_degrees = tolerance_meters / 111000

        # Check if point is within tolerance of route
        distance = route_line.distance(gantry_point)
        return distance <= tolerance_degrees

    def get_gantry_position_on_route(
        self,
        gantry: TollGantry,
        route_line: LineString
    ) -> float:
        """
        Get position of gantry along route (0.0 to 1.0).

        Args:
            gantry: TollGantry object
            route_line: Shapely LineString of route

        Returns:
            Position as fraction of route length (0.0 = start, 1.0 = end)
        """
        gantry_point = Point(float(gantry.longitude), float(gantry.latitude))

        # Project point onto line to find closest point
        projected_distance = route_line.project(gantry_point)

        # Normalize to 0.0-1.0
        total_length = route_line.length
        if total_length == 0:
            return 0.0

        return projected_distance / total_length

    def detect_gantries(self, encoded_polyline: str) -> List[Tuple[TollGantry, float]]:
        """
        Detect all gantries along the route in order.

        Args:
            encoded_polyline: Encoded polyline string

        Returns:
            List of (TollGantry, position) tuples sorted by position
        """
        # Decode polyline
        coordinates = self.decode_polyline(encoded_polyline)

        if len(coordinates) < 2:
            return []

        # Create route linestring
        route_line = self.create_route_linestring(coordinates)

        # Get all active gantries
        gantries = self.get_all_active_gantries()

        # Find gantries on route
        gantries_on_route = []
        for gantry in gantries:
            if self.is_gantry_on_route(gantry, route_line, self.tolerance_meters):
                position = self.get_gantry_position_on_route(gantry, route_line)
                gantries_on_route.append((gantry, position))

        # Sort by position along route
        gantries_on_route.sort(key=lambda x: x[1])

        return gantries_on_route

    def detect_gantries_simple(
        self,
        encoded_polyline: str
    ) -> List[TollGantry]:
        """
        Detect gantries and return simple list (no position info).

        Args:
            encoded_polyline: Encoded polyline string

        Returns:
            List of TollGantry objects in route order
        """
        gantries_with_position = self.detect_gantries(encoded_polyline)
        return [gantry for gantry, _ in gantries_with_position]

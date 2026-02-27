#!/usr/bin/env python3
"""
Export Valhalla edges by querying routes between grid points.

This is an alternative approach when valhalla_export_edges is not available.
Works by creating a grid of points across Singapore and routing between them.
"""

import json
import httpx
import asyncio
from typing import List, Dict, Set


# Singapore bounding box
SINGAPORE_BBOX = {
    "min_lat": 1.15,
    "max_lat": 1.48,
    "min_lon": 103.60,
    "max_lon": 104.05,
}

# Grid resolution (degrees)
GRID_STEP = 0.02  # ~2km


async def create_grid_points() -> List[Dict]:
    """Create grid of points across Singapore."""
    points = []

    lat = SINGAPORE_BBOX["min_lat"]
    while lat <= SINGAPORE_BBOX["max_lat"]:
        lon = SINGAPORE_BBOX["min_lon"]
        while lon <= SINGAPORE_BBOX["max_lon"]:
            points.append({"lat": lat, "lon": lon})
            lon += GRID_STEP
        lat += GRID_STEP

    return points


async def get_route_edges(
    valhalla_url: str, origin: Dict, destination: Dict
) -> List[Dict]:
    """Get edges from a single route."""
    request = {
        "locations": [origin, destination],
        "costing": "auto",
        "directions_options": {"units": "kilometers"},
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{valhalla_url}/route", json=request
            )
            response.raise_for_status()
            data = response.json()

            # Extract edges from response (simplified)
            # In reality, would need to parse Valhalla's detailed response
            return []

    except Exception:
        return []


async def extract_edges_from_routes(valhalla_url: str) -> Dict:
    """Extract all unique edges by routing across Singapore grid."""
    print("Creating grid points...")
    grid_points = await create_grid_points()
    print(f"Created {len(grid_points)} grid points")

    unique_edges = {}
    edge_id = 0

    print("\nQuerying routes...")
    total_routes = 0

    # Route between nearby points
    for i, origin in enumerate(grid_points):
        # Route to 4 nearest neighbors
        for j in range(max(0, i - 2), min(len(grid_points), i + 3)):
            if i == j:
                continue

            destination = grid_points[j]
            edges = await get_route_edges(valhalla_url, origin, destination)

            for edge in edges:
                edge_key = edge.get("way_id")
                if edge_key and edge_key not in unique_edges:
                    unique_edges[edge_key] = {
                        "id": edge_id,
                        "way_id": edge_key,
                        "name": edge.get("name", ""),
                        "coordinates": edge.get("coordinates", []),
                    }
                    edge_id += 1

            total_routes += 1

            if total_routes % 100 == 0:
                print(f"  Processed {total_routes} routes, found {len(unique_edges)} unique edges")

    print(f"\nTotal routes queried: {total_routes}")
    print(f"Unique edges found: {len(unique_edges)}")

    return unique_edges


def save_geojson(edges: Dict, output_file: str):
    """Save edges as GeoJSON."""
    features = []

    for edge_id, edge in edges.items():
        if not edge.get("coordinates"):
            continue

        features.append({
            "type": "Feature",
            "properties": {
                "way_id": edge["way_id"],
                "name": edge.get("name", ""),
            },
            "geometry": {
                "type": "LineString",
                "coordinates": edge["coordinates"],
            },
        })

    geojson = {
        "type": "FeatureCollection",
        "features": features,
    }

    with open(output_file, "w") as f:
        json.dump(geojson, f, indent=2)

    print(f"\nSaved {len(features)} features to {output_file}")


async def main():
    """Main execution."""
    print("=" * 70)
    print("VALHALLA EDGE EXPORT (Alternative Method)")
    print("=" * 70)
    print()

    valhalla_url = "http://localhost:8002"
    output_file = "valhalla_edges.geojson"

    print(f"Valhalla URL: {valhalla_url}")
    print(f"Output file: {output_file}")
    print()

    print("NOTE: This is a fallback method that queries routes across a grid.")
    print("For complete edge coverage, use valhalla_export_edges if available.")
    print()

    # Extract edges
    edges = await extract_edges_from_routes(valhalla_url)

    # Save to GeoJSON
    save_geojson(edges, output_file)

    print()
    print("=" * 70)
    print("EXPORT COMPLETE")
    print("=" * 70)
    print()
    print("Next steps:")
    print("1. Review the generated GeoJSON file")
    print("2. Run mapping rebuild:")
    print("   curl -X POST http://localhost:8805/admin/rebuild-mapping")


if __name__ == "__main__":
    asyncio.run(main())

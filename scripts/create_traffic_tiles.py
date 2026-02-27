#!/usr/bin/env python3
"""
Create Valhalla Traffic Tiles from OSM-LTA Mappings

This script:
1. Uses trace_attributes to get Valhalla edge IDs for our mapped roads
2. Creates traffic CSV files in the correct format
3. Organizes them in tile hierarchy for valhalla_add_predicted_traffic
"""

import requests
import csv
import random
from pathlib import Path
from collections import defaultdict

VALHALLA_URL = "http://localhost:8802"
OUTPUT_DIR = "../data/traffic_tiles"

def decode_edge_id(edge_id):
    """
    Decode Valhalla's packed edge ID into level/tile_id/local_id format.

    Valhalla packs the ID as: (tile_id << 22) | (level << 20) | local_id
    But we can also just use the raw ID in some cases.
    """
    level = (edge_id >> 20) & 0x3  # 2 bits for level
    tile_id = edge_id >> 22        # Upper bits for tile ID
    local_id = edge_id & 0xFFFFF   # Lower 20 bits for local ID

    return level, tile_id, local_id

def format_edge_id(edge_id):
    """Format edge ID as level/tile_id/local_id string."""
    level, tile_id, local_id = decode_edge_id(edge_id)
    return f"{level}/{tile_id}/{local_id}"

def get_edge_info_for_way(osm_way_id, lat, lon):
    """
    Use trace_attributes to get Valhalla edge info for an OSM way.

    Args:
        osm_way_id: OSM way ID
        lat, lon: A point on this way

    Returns:
        Dict with edge_id, way_id, speed, names or None
    """
    # Create a trace with just one point (simplified)
    payload = {
        "shape": [
            {"lat": lat, "lon": lon},
            {"lat": lat + 0.0001, "lon": lon + 0.0001}  # Tiny offset
        ],
        "costing": "auto",
        "shape_match": "map_snap",
        "filters": {
            "attributes": ["edge.id", "edge.way_id", "edge.speed", "edge.names"],
            "action": "include"
        }
    }

    try:
        response = requests.post(f"{VALHALLA_URL}/trace_attributes", json=payload, timeout=5)
        response.raise_for_status()
        data = response.json()

        edges = data.get("edges", [])
        for edge in edges:
            if edge.get("way_id") == osm_way_id:
                return edge

        # If not exact match, return first edge (might be part of the way)
        if edges:
            return edges[0]

    except Exception as e:
        print(f"  ⚠ Error getting edge info for way {osm_way_id}: {e}")
        return None

def create_traffic_csvs(osm_lta_mappings):
    """
    Create traffic CSV files organized by tile.

    Args:
        osm_lta_mappings: List of tuples (osm_way_id, lta_link_id, lat, lon, speed)
    """
    print("\n" + "="*70)
    print("Creating Valhalla Traffic CSV Files")
    print("="*70)

    # Group edges by tile for CSV organization
    tiles = defaultdict(list)
    edges_processed = 0
    edges_failed = 0

    for osm_way_id, lta_link_id, lat, lon, freeflow, constrained in osm_lta_mappings:
        print(f"\n[{edges_processed + 1}/{len(osm_lta_mappings)}] Processing way {osm_way_id}...")

        # Get Valhalla edge info
        edge_info = get_edge_info_for_way(osm_way_id, lat, lon)

        if not edge_info:
            print(f"  ✗ Could not get edge info")
            edges_failed += 1
            continue

        edge_id = edge_info.get("id")
        if not edge_id:
            print(f"  ✗ No edge ID returned")
            edges_failed += 1
            continue

        # Decode edge ID
        level, tile_id, local_id = decode_edge_id(edge_id)
        formatted_id = f"{level}/{tile_id}/{local_id}"

        print(f"  ✓ Edge ID: {formatted_id} (raw: {edge_id})")
        print(f"    Speed: {freeflow} km/h (free) / {constrained} km/h (constrained)")

        # Add to appropriate tile
        tile_key = f"{level}/{tile_id}"
        tiles[tile_key].append({
            "edge_id": formatted_id,
            "freeflow_speed": freeflow,
            "constrained_speed": constrained,
            "historical_speeds": ""  # Empty for now
        })

        edges_processed += 1

        # Limit for testing
        if edges_processed >= 10:
            print(f"\n  ⓘ Limiting to 10 edges for testing...")
            break

    print(f"\n" + "="*70)
    print(f"✓ Processed {edges_processed} edges")
    print(f"✗ Failed {edges_failed} edges")
    print(f"✓ Created data for {len(tiles)} tiles")

    # Write CSV files
    output_path = Path(OUTPUT_DIR)
    output_path.mkdir(parents=True, exist_ok=True)

    for tile_key, edges in tiles.items():
        # Create directory structure: level/tile_id.csv
        parts = tile_key.split("/")
        level_dir = output_path / parts[0]
        level_dir.mkdir(exist_ok=True)

        csv_file = level_dir / f"{parts[1]}.csv"

        with open(csv_file, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=[
                "edge_id", "freeflow_speed", "constrained_speed", "historical_speeds"
            ])
            writer.writeheader()
            writer.writerows(edges)

        print(f"\n✓ Created {csv_file} with {len(edges)} edges")

    print("\n" + "="*70)
    print("Next Steps:")
    print("="*70)
    print(f"\n1. Copy traffic tiles to Valhalla:")
    print(f"   docker cp {OUTPUT_DIR} valhalla-singapore:/custom_files/traffic_tiles")
    print("\n2. Add traffic to tiles:")
    print("   docker exec valhalla-singapore valhalla_add_predicted_traffic \\")
    print("     -c /custom_files/valhalla.json \\")
    print("     -t /custom_files/traffic_tiles")
    print("\n3. Create traffic.tar:")
    print("   docker exec valhalla-singapore tar cf /custom_files/traffic.tar \\")
    print("     -C /custom_files valhalla_tiles")
    print("\n4. Restart Valhalla:")
    print("   docker-compose restart valhalla-singapore")
    print("\n" + "="*70)

if __name__ == "__main__":
    # Sample test data (replace with actual DB data)
    sample_data = [
        # (osm_way_id, lta_link_id, lat, lon, freeflow, constrained)
        (743278065, 2, 1.29206, 103.838305, 60, 35),
        (480538954, 5, 1.29207, 103.838306, 55, 40),
        # Add more from database...
    ]

    create_traffic_csvs(sample_data)
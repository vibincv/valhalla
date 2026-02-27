#!/usr/bin/env python3
"""
Generate Valhalla Traffic CSV from LTA Data

This script:
1. Loads OSM-LTA mappings from database
2. Fetches current speeds from LTA traffic plugin
3. Generates traffic CSV in Valhalla format
"""

import csv
import sys
import asyncio
import httpx
from typing import Dict

# Add traffic-bridge to path
sys.path.insert(0, '../services/valhalla-traffic-bridge/src')

# Import database models
try:
    from database import SessionLocal, OSMLTARoadMapping
    print("✓ Database modules imported")
except ImportError as e:
    print(f"✗ Failed to import database modules: {e}")
    print("Make sure you're running from the valhalla directory")
    sys.exit(1)


async def fetch_lta_speeds() -> Dict[str, Dict]:
    """Fetch current speeds from traffic plugin."""
    print("\n[1/3] Fetching current traffic speeds from LTA...")

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                "http://localhost:8804/api/v1/traffic/speed-bands"
            )
            response.raise_for_status()
            data = response.json()

            # Build map: LTA link ID → speed info
            speeds = {}
            for band in data.get("speed_bands", []):
                link_id = str(band.get("link_id"))
                min_speed = band.get("min_speed", 30)
                max_speed = band.get("max_speed", 60)
                # Use average of min/max for predicted speed
                avg_speed = (min_speed + max_speed) / 2
                speeds[link_id] = {
                    "speed_kmh": avg_speed,
                    "road_name": band.get("road_name", "Unknown"),
                    "category": band.get("road_category", ""),
                }

            print(f"  ✓ Fetched speeds for {len(speeds)} LTA road segments")
            return speeds

    except Exception as e:
        print(f"  ✗ Failed to fetch LTA speeds: {e}")
        print("  Make sure traffic-plugin is running on port 8804")
        return {}


def load_osm_lta_mappings() -> Dict[str, str]:
    """Load OSM way ID to LTA link ID mappings from database."""
    print("\n[2/3] Loading OSM-LTA mappings from database...")

    db = SessionLocal()
    try:
        mappings = db.query(OSMLTARoadMapping).filter(
            OSMLTARoadMapping.confidence > 0.5
        ).all()

        # Build map: OSM way ID → LTA link ID
        way_to_lta = {}
        for mapping in mappings:
            way_to_lta[str(mapping.osm_way_id)] = str(mapping.lta_link_id)

        print(f"  ✓ Loaded {len(way_to_lta)} OSM-LTA mappings")
        print(f"  ✓ Average confidence: {sum(m.confidence for m in mappings) / len(mappings):.3f}")
        return way_to_lta

    except Exception as e:
        print(f"  ✗ Failed to load mappings: {e}")
        print("  Make sure PostgreSQL is running and database is initialized")
        return {}
    finally:
        db.close()


async def generate_traffic_csv(output_file: str):
    """Generate traffic CSV for Valhalla tiles."""

    print("=" * 70)
    print("Valhalla Traffic CSV Generator")
    print("=" * 70)

    # Fetch current LTA speeds
    lta_speeds = await fetch_lta_speeds()
    if not lta_speeds:
        print("\n✗ No LTA data available, aborting")
        return False

    # Load OSM-LTA mappings
    way_to_lta = load_osm_lta_mappings()
    if not way_to_lta:
        print("\n✗ No OSM-LTA mappings available, aborting")
        return False

    # Generate traffic CSV
    print(f"\n[3/3] Generating traffic CSV...")

    traffic_rows = []
    ways_with_traffic = 0

    for osm_way_id, lta_link_id in way_to_lta.items():
        # Get current speed for this LTA link
        speed_info = lta_speeds.get(lta_link_id)
        if not speed_info:
            continue  # No speed data for this link

        # Add row for this OSM way
        # Valhalla will apply this speed to all edges of this way
        traffic_rows.append({
            'way_id': osm_way_id,
            'predicted_speed': int(speed_info['speed_kmh']),
            'start_time': 0,        # Midnight (seconds since midnight)
            'end_time': 86400       # 24 hours later
        })
        ways_with_traffic += 1

    # Write CSV
    with open(output_file, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'way_id', 'predicted_speed', 'start_time', 'end_time'
        ])
        writer.writeheader()
        writer.writerows(traffic_rows)

    coverage = (ways_with_traffic / len(way_to_lta) * 100) if way_to_lta else 0

    print(f"  ✓ Traffic CSV generated: {output_file}")
    print(f"  ✓ Total OSM ways: {len(way_to_lta)}")
    print(f"  ✓ Ways with traffic: {ways_with_traffic}")
    print(f"  ✓ Coverage: {coverage:.1f}%")

    # Show sample data
    print(f"\n  Sample traffic data (first 5 rows):")
    for i, row in enumerate(traffic_rows[:5]):
        print(f"    {i+1}. Way {row['way_id']}: {row['predicted_speed']} km/h")

    print("\n" + "=" * 70)
    print("Next Steps:")
    print("=" * 70)
    print("\n1. Copy traffic CSV to Valhalla container:")
    print(f"   docker cp {output_file} valhalla-singapore:/custom_files/traffic_speeds.csv")

    print("\n2. Add traffic to tiles:")
    print("   docker exec valhalla-singapore valhalla_add_predicted_traffic \\")
    print("     --config /custom_files/valhalla.json \\")
    print("     --traffic-csv /custom_files/traffic_speeds.csv")

    print("\n3. Restart Valhalla:")
    print("   docker-compose restart valhalla-singapore")

    print("\n4. Test with traffic-aware routing:")
    print('   curl -X POST http://localhost:8802/route -H "Content-Type: application/json" -d \\')
    print('   \'{"locations": [{"lat": 1.29206, "lon": 103.838305}, {"lat": 1.3060184, "lon": 103.8300615}],')
    print('     "costing": "auto", "date_time": {"type": 1, "value": "2026-02-20T14:00"}}\'')

    print("\n" + "=" * 70)

    return True


if __name__ == "__main__":
    output_file = "../data/traffic_speeds.csv"
    success = asyncio.run(generate_traffic_csv(output_file))
    sys.exit(0 if success else 1)

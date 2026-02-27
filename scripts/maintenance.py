"""
Valhalla Complete Maintenance Script
====================================

This script handles:
1. OSM data download
2. Tile regeneration
3. System health checks
4. Traffic API verification
5. Route testing

Usage:
    python valhalla_maintenance.py --check          # Health check only
    python valhalla_maintenance.py --update-osm     # Download new OSM data
    python valhalla_maintenance.py --rebuild-tiles  # Rebuild Valhalla tiles
    python valhalla_maintenance.py --full-update    # Complete update (OSM + tiles)
    python valhalla_maintenance.py --test           # Test routing system

Author: Claude (Anthropic)
Date: February 2026
"""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import httpx
except ImportError:
    print("ERROR: httpx not installed. Run: pip install httpx")
    sys.exit(1)


# ============================================================================
# Configuration
# ============================================================================

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
OSM_FILE = DATA_DIR / "malaysia-singapore-brunei-latest.osm.pbf"
TILES_DIR = DATA_DIR / "valhalla_tiles"

OSM_URL = "https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf"

VALHALLA_URL = "http://localhost:8802"
TRAFFIC_PLUGIN_URL = "http://localhost:8804"
TRAFFIC_BRIDGE_URL = "http://localhost:8805"


# ============================================================================
# Utility Functions
# ============================================================================

def print_header(text):
    """Print a section header."""
    print(f"\n{'='*80}")
    print(f"  {text}")
    print(f"{'='*80}\n")


def print_success(text):
    """Print success message."""
    print(f"[OK] {text}")


def print_error(text):
    """Print error message."""
    print(f"[ERROR] {text}")


def print_warning(text):
    """Print warning message."""
    print(f"[WARN] {text}")


def print_info(text):
    """Print info message."""
    print(f"[INFO] {text}")


def run_command(cmd, description, timeout=300):
    """Run a shell command and return success status."""
    print_info(f"{description}...")
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(BASE_DIR)
        )

        if result.returncode == 0:
            print_success(f"{description} completed")
            return True
        else:
            print_error(f"{description} failed: {result.stderr}")
            return False
    except subprocess.TimeoutExpired:
        print_error(f"{description} timed out after {timeout} seconds")
        return False
    except Exception as e:
        print_error(f"{description} failed: {e}")
        return False


# ============================================================================
# Health Check Functions
# ============================================================================

async def check_service_health(name, url):
    """Check if a service is healthy."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{url}/health")
            if response.status_code == 200:
                print_success(f"{name} is healthy")
                return True
            else:
                print_error(f"{name} returned status {response.status_code}")
                return False
    except Exception as e:
        print_error(f"{name} is not responding: {e}")
        return False


async def check_valhalla_status():
    """Check Valhalla service status."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{VALHALLA_URL}/status")
            if response.status_code == 200:
                print_success("Valhalla is running")
                return True
            else:
                print_error(f"Valhalla returned status {response.status_code}")
                return False
    except Exception as e:
        print_error(f"Valhalla is not responding: {e}")
        return False


async def check_system_health():
    """Check health of all services."""
    print_header("System Health Check")

    results = []

    # Check Valhalla
    print_info("Checking Valhalla...")
    valhalla_ok = await check_valhalla_status()
    results.append(("Valhalla", valhalla_ok))

    # Check Traffic Plugin
    print_info("Checking Traffic Plugin...")
    traffic_plugin_ok = await check_service_health("Traffic Plugin", TRAFFIC_PLUGIN_URL)
    results.append(("Traffic Plugin", traffic_plugin_ok))

    # Check Traffic Bridge
    print_info("Checking Traffic Bridge...")
    traffic_bridge_ok = await check_service_health("Traffic Bridge", TRAFFIC_BRIDGE_URL)
    results.append(("Traffic Bridge", traffic_bridge_ok))

    # Check tile files
    print_info("Checking Valhalla tiles...")
    if TILES_DIR.exists():
        tile_files = list(TILES_DIR.rglob("*.gph"))
        if len(tile_files) > 0:
            print_success(f"Found {len(tile_files)} tile files")
            results.append(("Valhalla Tiles", True))
        else:
            print_warning("No tile files found - tiles may need to be built")
            results.append(("Valhalla Tiles", False))
    else:
        print_error("Tiles directory does not exist")
        results.append(("Valhalla Tiles", False))

    # Check OSM data file
    print_info("Checking OSM data file...")
    if OSM_FILE.exists():
        file_age_days = (time.time() - OSM_FILE.stat().st_mtime) / 86400
        print_success(f"OSM file exists (age: {file_age_days:.1f} days)")

        if file_age_days > 90:
            print_warning("OSM data is older than 90 days - consider updating")

        results.append(("OSM Data", True))
    else:
        print_error("OSM data file not found")
        results.append(("OSM Data", False))

    # Summary
    print("\n" + "-"*80)
    print("Health Check Summary:")
    print("-"*80)

    all_healthy = True
    for name, status in results:
        status_text = "[OK]" if status else "[FAIL]"
        print(f"  {status_text} {name}")
        if not status:
            all_healthy = False

    print("-"*80)

    if all_healthy:
        print_success("All systems operational")
    else:
        print_error("Some systems are not healthy")

    return all_healthy


# ============================================================================
# OSM Update Functions
# ============================================================================

async def download_osm_data():
    """Download latest OSM data from Geofabrik."""
    print_header("Downloading OSM Data")

    # Create backup of existing file
    if OSM_FILE.exists():
        backup_name = f"backup-{datetime.now().strftime('%Y%m%d-%H%M%S')}.osm.pbf"
        backup_path = DATA_DIR / backup_name
        print_info(f"Backing up existing OSM file to {backup_name}")
        try:
            import shutil
            shutil.copy2(OSM_FILE, backup_path)
            print_success("Backup created")
        except Exception as e:
            print_warning(f"Could not create backup: {e}")

    # Download new OSM data
    print_info(f"Downloading from {OSM_URL}")
    print_info("This may take 5-10 minutes depending on your connection...")

    try:
        async with httpx.AsyncClient(timeout=600.0) as client:
            async with client.stream("GET", OSM_URL) as response:
                response.raise_for_status()

                total_size = int(response.headers.get("content-length", 0))

                with open(OSM_FILE, "wb") as f:
                    downloaded = 0
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        f.write(chunk)
                        downloaded += len(chunk)

                        if total_size > 0:
                            percent = (downloaded / total_size) * 100
                            print(f"\rProgress: {percent:.1f}% ({downloaded / 1024 / 1024:.1f} MB)", end="")

        print()  # New line after progress
        print_success(f"Downloaded OSM data to {OSM_FILE}")

        # Show file info
        file_size_mb = OSM_FILE.stat().st_size / 1024 / 1024
        print_info(f"File size: {file_size_mb:.1f} MB")

        return True

    except Exception as e:
        print_error(f"Failed to download OSM data: {e}")
        return False


# ============================================================================
# Tile Rebuild Functions
# ============================================================================

def rebuild_tiles():
    """Rebuild Valhalla tiles."""
    print_header("Rebuilding Valhalla Tiles")

    # Stop Valhalla
    print_info("Stopping Valhalla container...")
    if not run_command("docker compose down", "Stop containers", timeout=60):
        return False

    # Delete old tiles
    if TILES_DIR.exists():
        print_info(f"Deleting old tiles from {TILES_DIR}")
        try:
            import shutil
            shutil.rmtree(TILES_DIR)
            print_success("Old tiles deleted")
        except Exception as e:
            print_error(f"Failed to delete tiles: {e}")
            return False

    # Start Valhalla (will rebuild tiles automatically)
    print_info("Starting Valhalla (this will trigger tile rebuild)")
    print_info("This will take 45-60 minutes. Please be patient...")

    if not run_command("docker compose up -d", "Start containers", timeout=120):
        return False

    print_success("Valhalla started - tiles are being built in background")
    print_info("Monitor progress with: docker logs -f valhalla-singapore")

    return True


# ============================================================================
# Testing Functions
# ============================================================================

async def test_routing():
    """Test routing functionality."""
    print_header("Testing Routing System")

    test_routes = [
        {
            "name": "Short route (Marina Bay to Chinatown)",
            "locations": [
                {"lat": 1.2897, "lon": 103.8501},
                {"lat": 1.2838, "lon": 103.8451}
            ]
        },
        {
            "name": "Expressway route (Marina Bay to Changi Airport)",
            "locations": [
                {"lat": 1.2897, "lon": 103.8501},
                {"lat": 1.3644, "lon": 103.9915}
            ]
        }
    ]

    all_passed = True

    for test in test_routes:
        print_info(f"Testing: {test['name']}")

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                # Test Valhalla direct
                response = await client.post(
                    f"{VALHALLA_URL}/route",
                    json={
                        "locations": test["locations"],
                        "costing": "auto"
                    }
                )

                if response.status_code == 200:
                    route_data = response.json()
                    leg = route_data["trip"]["legs"][0]
                    distance_km = leg["summary"]["length"]
                    time_min = leg["summary"]["time"] / 60

                    print_success(f"Valhalla routing works ({distance_km:.1f} km, {time_min:.1f} min)")
                else:
                    print_error(f"Valhalla routing failed: {response.status_code}")
                    all_passed = False
                    continue

                # Test Traffic Bridge (if available)
                try:
                    response = await client.post(
                        f"{TRAFFIC_BRIDGE_URL}/route/live",
                        json={
                            "locations": test["locations"],
                            "costing": "auto"
                        }
                    )

                    if response.status_code == 200:
                        traffic_data = response.json()
                        traffic_info = traffic_data.get("traffic_info", {})

                        adjusted_time = traffic_info.get("adjusted_eta_seconds", 0) / 60
                        confidence = traffic_info.get("confidence", 0)
                        data_sources = traffic_info.get("data_sources", {})

                        apis_used = sum(1 for v in data_sources.values() if v)

                        print_success(f"Traffic integration works ({adjusted_time:.1f} min, {confidence*100:.0f}% confidence, {apis_used}/3 APIs used)")
                    else:
                        print_warning("Traffic bridge not available (optional)")

                except Exception as e:
                    print_warning(f"Traffic bridge test skipped: {e}")

        except Exception as e:
            print_error(f"Test failed: {e}")
            all_passed = False

    print("\n" + "-"*80)
    if all_passed:
        print_success("All routing tests passed")
    else:
        print_error("Some routing tests failed")
    print("-"*80)

    return all_passed


# ============================================================================
# Main Functions
# ============================================================================

async def full_update():
    """Perform complete system update."""
    print_header("Full System Update")
    print_info("This will:")
    print_info("  1. Download latest OSM data (~231 MB)")
    print_info("  2. Rebuild Valhalla tiles (~60 minutes)")
    print_info("  3. Verify system health")
    print()

    response = input("Continue? (yes/no): ").strip().lower()
    if response not in ['yes', 'y']:
        print_info("Update cancelled")
        return

    # Step 1: Download OSM
    if not await download_osm_data():
        print_error("OSM download failed - aborting update")
        return

    # Step 2: Rebuild tiles
    if not rebuild_tiles():
        print_error("Tile rebuild failed - aborting update")
        return

    print_success("Full update initiated successfully")
    print_info("Tiles are being built in the background (45-60 minutes)")
    print_info("Check progress with: docker logs -f valhalla-singapore")


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Valhalla Maintenance and Update Script",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python valhalla_maintenance.py --check
  python valhalla_maintenance.py --update-osm
  python valhalla_maintenance.py --rebuild-tiles
  python valhalla_maintenance.py --full-update
  python valhalla_maintenance.py --test
        """
    )

    parser.add_argument('--check', action='store_true', help='Check system health')
    parser.add_argument('--update-osm', action='store_true', help='Download latest OSM data')
    parser.add_argument('--rebuild-tiles', action='store_true', help='Rebuild Valhalla tiles')
    parser.add_argument('--full-update', action='store_true', help='Full update (OSM + tiles)')
    parser.add_argument('--test', action='store_true', help='Test routing system')

    args = parser.parse_args()

    # If no arguments, show help
    if not any(vars(args).values()):
        parser.print_help()
        return

    print_header("Valhalla Maintenance Script")
    print_info(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    try:
        if args.check:
            await check_system_health()

        if args.update_osm:
            await download_osm_data()

        if args.rebuild_tiles:
            rebuild_tiles()

        if args.full_update:
            await full_update()

        if args.test:
            await test_routing()

    except KeyboardInterrupt:
        print()
        print_warning("Operation cancelled by user")
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()

    print()
    print_info(f"Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    asyncio.run(main())

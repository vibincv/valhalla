#!/usr/bin/env python3
"""
Valhalla API Testing Script
Tests various routing scenarios and endpoints
"""

import requests
import json
import sys
from typing import Dict, List, Tuple
from datetime import datetime

# Configuration
VALHALLA_URL = "http://localhost:8002"

# Color codes for terminal output
class Colors:
    GREEN = '\033[0;32m'
    RED = '\033[0;31m'
    YELLOW = '\033[1;33m'
    CYAN = '\033[0;36m'
    RESET = '\033[0m'

def print_colored(message: str, color: str):
    """Print colored message to terminal"""
    print(f"{color}{message}{Colors.RESET}")

def test_service_status() -> bool:
    """Test if Valhalla service is running"""
    print_colored("\n[TEST 1] Checking service status...", Colors.YELLOW)
    try:
        response = requests.get(f"{VALHALLA_URL}/status", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print_colored("✓ Service is running", Colors.GREEN)
            print(f"  Version: {data.get('version', 'Unknown')}")
            print(f"  Available actions: {len(data.get('available_actions', []))}")
            return True
        else:
            print_colored("✗ Service returned error", Colors.RED)
            return False
    except requests.exceptions.RequestException as e:
        print_colored(f"✗ Service is not available: {e}", Colors.RED)
        return False

def test_route(start: Tuple[float, float], end: Tuple[float, float],
               costing: str, name: str) -> bool:
    """Test route calculation"""
    print_colored(f"\n[TEST] {name}", Colors.YELLOW)

    payload = {
        "locations": [
            {"lat": start[0], "lon": start[1]},
            {"lat": end[0], "lon": end[1]}
        ],
        "costing": costing,
        "directions_options": {
            "units": "kilometers"
        }
    }

    try:
        response = requests.post(
            f"{VALHALLA_URL}/route",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )

        if response.status_code == 200:
            data = response.json()
            summary = data['trip']['summary']
            distance = round(summary['length'], 2)
            time_min = round(summary['time'] / 60, 1)

            print_colored("✓ Route calculated successfully", Colors.GREEN)
            print(f"  Distance: {distance} km")
            print(f"  Time: {time_min} minutes")

            # Print first few maneuvers
            legs = data['trip']['legs'][0]
            maneuvers = legs['maneuvers'][:3]
            print("  First maneuvers:")
            for m in maneuvers:
                instruction = m.get('instruction', 'N/A')
                print(f"    - {instruction}")

            return True
        else:
            print_colored(f"✗ Route calculation failed: {response.status_code}", Colors.RED)
            print(f"  Response: {response.text[:200]}")
            return False

    except requests.exceptions.RequestException as e:
        print_colored(f"✗ Request failed: {e}", Colors.RED)
        return False

def test_isochrone(location: Tuple[float, float], time_minutes: int, name: str) -> bool:
    """Test isochrone calculation"""
    print_colored(f"\n[TEST] {name}", Colors.YELLOW)

    payload = {
        "locations": [
            {"lat": location[0], "lon": location[1]}
        ],
        "costing": "auto",
        "contours": [
            {"time": time_minutes}
        ],
        "polygons": True
    }

    try:
        response = requests.post(
            f"{VALHALLA_URL}/isochrone",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )

        if response.status_code == 200:
            data = response.json()
            features = data.get('features', [])
            print_colored("✓ Isochrone calculated", Colors.GREEN)
            print(f"  {time_minutes}-minute reachability polygon generated")
            print(f"  Features: {len(features)}")
            return True
        else:
            print_colored(f"✗ Isochrone calculation failed: {response.status_code}", Colors.RED)
            return False

    except requests.exceptions.RequestException as e:
        print_colored(f"✗ Request failed: {e}", Colors.RED)
        return False

def test_matrix(sources: List[Tuple[float, float]],
                targets: List[Tuple[float, float]], name: str) -> bool:
    """Test distance matrix calculation"""
    print_colored(f"\n[TEST] {name}", Colors.YELLOW)

    payload = {
        "sources": [{"lat": s[0], "lon": s[1]} for s in sources],
        "targets": [{"lat": t[0], "lon": t[1]} for t in targets],
        "costing": "auto"
    }

    try:
        response = requests.post(
            f"{VALHALLA_URL}/sources_to_targets",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )

        if response.status_code == 200:
            data = response.json()
            matrix = data.get('sources_to_targets', [])
            print_colored("✓ Distance matrix calculated", Colors.GREEN)
            print(f"  Matrix size: {len(sources)}x{len(targets)}")

            # Print sample results
            if matrix:
                print("  Sample distances (km):")
                for i, row in enumerate(matrix[:2]):
                    for j, cell in enumerate(row[:2]):
                        dist = round(cell.get('distance', 0), 2)
                        time = round(cell.get('time', 0) / 60, 1)
                        print(f"    [{i},{j}]: {dist}km, {time}min")

            return True
        else:
            print_colored(f"✗ Matrix calculation failed: {response.status_code}", Colors.RED)
            return False

    except requests.exceptions.RequestException as e:
        print_colored(f"✗ Request failed: {e}", Colors.RED)
        return False

def test_optimized_route(locations: List[Tuple[float, float]], name: str) -> bool:
    """Test optimized route (TSP)"""
    print_colored(f"\n[TEST] {name}", Colors.YELLOW)

    payload = {
        "locations": [{"lat": loc[0], "lon": loc[1]} for loc in locations],
        "costing": "auto",
        "directions_options": {
            "units": "kilometers"
        }
    }

    try:
        response = requests.post(
            f"{VALHALLA_URL}/optimized_route",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )

        if response.status_code == 200:
            data = response.json()
            summary = data['trip']['summary']
            distance = round(summary['length'], 2)
            time_min = round(summary['time'] / 60, 1)

            print_colored("✓ Optimized route calculated", Colors.GREEN)
            print(f"  Total distance: {distance} km")
            print(f"  Total time: {time_min} minutes")
            print(f"  Locations visited: {len(locations)}")

            return True
        else:
            print_colored(f"✗ Optimization failed: {response.status_code}", Colors.RED)
            return False

    except requests.exceptions.RequestException as e:
        print_colored(f"✗ Request failed: {e}", Colors.RED)
        return False

def main():
    """Run all tests"""
    print_colored("=" * 60, Colors.CYAN)
    print_colored("Valhalla Routing Engine - API Tests", Colors.CYAN)
    print_colored("=" * 60, Colors.CYAN)
    print(f"Testing service at: {VALHALLA_URL}")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    results = []

    # Test 1: Service Status
    results.append(("Service Status", test_service_status()))

    if not results[0][1]:
        print_colored("\n✗ Service is not running. Exiting.", Colors.RED)
        sys.exit(1)

    # Test 2: Auto Route - Marina Bay to Changi Airport
    results.append(("Auto Route (Marina Bay → Changi Airport)",
                   test_route((1.3521, 103.8198), (1.3644, 103.9915), "auto",
                             "Auto Route (Marina Bay → Changi Airport)")))

    # Test 3: Bicycle Route - Singapore Flyer to Gardens by the Bay
    results.append(("Bicycle Route",
                   test_route((1.2894, 103.8631), (1.2816, 103.8636), "bicycle",
                             "Bicycle Route (Singapore Flyer → Gardens)")))

    # Test 4: Pedestrian Route - Clarke Quay to Raffles Place
    results.append(("Pedestrian Route",
                   test_route((1.2897, 103.8467), (1.2839, 103.8510), "pedestrian",
                             "Pedestrian Route (Clarke Quay → Raffles Place)")))

    # Test 5: Isochrone - 30-minute reach from City Hall
    results.append(("Isochrone (30-min from City Hall)",
                   test_isochrone((1.2930, 103.8558), 30,
                                 "Isochrone (30-min from City Hall)")))

    # Test 6: Distance Matrix
    sources = [(1.3521, 103.8198), (1.2897, 103.8467)]
    targets = [(1.3644, 103.9915), (1.3044, 103.8318)]
    results.append(("Distance Matrix",
                   test_matrix(sources, targets, "Distance Matrix")))

    # Test 7: Optimized Route (TSP)
    waypoints = [
        (1.3521, 103.8198),  # Marina Bay
        (1.2897, 103.8467),  # Clarke Quay
        (1.3044, 103.8318),  # Sentosa
        (1.3644, 103.9915)   # Changi
    ]
    results.append(("Optimized Route (TSP)",
                   test_optimized_route(waypoints, "Optimized Route (TSP)")))

    # Summary
    print_colored("\n" + "=" * 60, Colors.CYAN)
    print_colored("Test Summary", Colors.CYAN)
    print_colored("=" * 60, Colors.CYAN)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        color = Colors.GREEN if result else Colors.RED
        print_colored(f"{status}: {name}", color)

    print()
    print(f"Total: {passed}/{total} tests passed")

    if passed == total:
        print_colored("\n🎉 All tests passed!", Colors.GREEN)
        sys.exit(0)
    else:
        print_colored(f"\n⚠ {total - passed} test(s) failed", Colors.RED)
        sys.exit(1)

if __name__ == "__main__":
    main()

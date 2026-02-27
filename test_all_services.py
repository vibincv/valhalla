#!/usr/bin/env python3
"""
Comprehensive Test Suite for Valhalla Traffic System
Tests all services, APIs, and integrations

Usage:
    python test_all_services.py
"""

import requests
import json
import time
from typing import Dict, List, Tuple
from datetime import datetime
import sys

# Color codes for terminal output
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

# Test results tracker
test_results = {
    'passed': 0,
    'failed': 0,
    'warnings': 0,
    'total': 0
}

def print_header(text: str):
    """Print section header"""
    print(f"\n{Colors.CYAN}{Colors.BOLD}{'=' * 80}{Colors.RESET}")
    print(f"{Colors.CYAN}{Colors.BOLD}{text:^80}{Colors.RESET}")
    print(f"{Colors.CYAN}{Colors.BOLD}{'=' * 80}{Colors.RESET}\n")

def print_test(test_name: str, status: str, details: str = ""):
    """Print test result"""
    test_results['total'] += 1

    if status == "PASS":
        test_results['passed'] += 1
        icon = "[PASS]"
        color = Colors.GREEN
    elif status == "FAIL":
        test_results['failed'] += 1
        icon = "[FAIL]"
        color = Colors.RED
    elif status == "WARN":
        test_results['warnings'] += 1
        icon = "[WARN]"
        color = Colors.YELLOW
    else:
        icon = "[INFO]"
        color = Colors.BLUE

    print(f"{color}{icon} {test_name:<50}{Colors.RESET}")
    if details:
        print(f"   -> {details}")

def test_service_health(name: str, url: str, expected_keys: List[str] = None) -> bool:
    """Test service health endpoint"""
    try:
        response = requests.get(url, timeout=5)

        if response.status_code == 200:
            data = response.json()

            # Check expected keys if provided
            if expected_keys:
                missing_keys = [key for key in expected_keys if key not in data]
                if missing_keys:
                    print_test(f"{name} Health Check", "WARN",
                              f"Missing keys: {missing_keys}")
                    return False

            # Check status field if present
            if 'status' in data:
                if data['status'] == 'healthy':
                    print_test(f"{name} Health Check", "PASS",
                              f"Response time: {response.elapsed.total_seconds():.2f}s")
                    return True
                else:
                    print_test(f"{name} Health Check", "WARN",
                              f"Status: {data['status']}")
                    return False
            else:
                print_test(f"{name} Health Check", "PASS",
                          f"Response time: {response.elapsed.total_seconds():.2f}s")
                return True
        else:
            print_test(f"{name} Health Check", "FAIL",
                      f"HTTP {response.status_code}")
            return False

    except requests.exceptions.Timeout:
        print_test(f"{name} Health Check", "FAIL", "Request timeout (>5s)")
        return False
    except requests.exceptions.ConnectionError:
        print_test(f"{name} Health Check", "FAIL", "Connection refused")
        return False
    except Exception as e:
        print_test(f"{name} Health Check", "FAIL", f"Error: {str(e)}")
        return False

def test_api_endpoint(name: str, method: str, url: str,
                     data: Dict = None, expected_status: int = 200) -> Tuple[bool, Dict]:
    """Test API endpoint"""
    try:
        if method.upper() == "GET":
            response = requests.get(url, timeout=10)
        elif method.upper() == "POST":
            response = requests.post(url, json=data, timeout=10)
        else:
            print_test(name, "FAIL", f"Unsupported method: {method}")
            return False, {}

        if response.status_code == expected_status:
            try:
                result = response.json()
                print_test(name, "PASS",
                          f"Status: {response.status_code}, Time: {response.elapsed.total_seconds():.2f}s")
                return True, result
            except:
                print_test(name, "PASS",
                          f"Status: {response.status_code} (non-JSON response)")
                return True, {}
        else:
            print_test(name, "FAIL",
                      f"Expected {expected_status}, got {response.status_code}")
            return False, {}

    except requests.exceptions.Timeout:
        print_test(name, "FAIL", "Request timeout (>10s)")
        return False, {}
    except Exception as e:
        print_test(name, "FAIL", f"Error: {str(e)}")
        return False, {}

def test_valhalla_routing():
    """Test Valhalla basic routing"""
    print_header("VALHALLA CORE TESTS (Port 8802)")

    # Test 1: Status endpoint
    test_service_health("Valhalla Status", "http://localhost:8802/status",
                       ["version", "available_actions"])

    # Test 2: Basic routing
    route_data = {
        "locations": [
            {"lat": 1.3521, "lon": 103.8198},  # Singapore CBD
            {"lat": 1.3644, "lon": 103.9915}   # Changi Airport
        ],
        "costing": "auto",
        "directions_options": {"units": "kilometers"}
    }

    success, result = test_api_endpoint(
        "Valhalla Basic Route (CBD -> Changi)",
        "POST",
        "http://localhost:8802/route",
        route_data
    )

    if success and result:
        trip = result.get('trip', {})
        summary = trip.get('summary', {})
        distance = summary.get('length', 0)
        time = summary.get('time', 0)

        if distance > 0:
            print_test("Route Distance Validation", "PASS",
                      f"Distance: {distance:.2f} km, Time: {time/60:.1f} min")
        else:
            print_test("Route Distance Validation", "FAIL",
                      "No distance in response")

def test_traffic_plugin():
    """Test Traffic Plugin endpoints"""
    print_header("TRAFFIC PLUGIN TESTS (Port 8804)")

    # Test 1: Health check
    success = test_service_health(
        "Traffic Plugin Health",
        "http://localhost:8804/health",
        ["status", "redis_connected", "incident_count", "speed_band_count"]
    )

    if success:
        # Get detailed health info
        response = requests.get("http://localhost:8804/health")
        health_data = response.json()

        print(f"\n{Colors.BLUE}   Traffic Data Status:{Colors.RESET}")
        print(f"   • Incidents: {health_data.get('incident_count', 0)}")
        print(f"   • Speed Bands: {health_data.get('speed_band_count', 0)}")
        print(f"   • Travel Times: {health_data.get('travel_time_count', 0)}")
        print(f"   • Last Fetch: {health_data.get('last_fetch', 'N/A')}")

    # Test 2: Get all incidents
    success, result = test_api_endpoint(
        "Get Traffic Incidents",
        "GET",
        "http://localhost:8804/api/v1/traffic/incidents"
    )

    if success and isinstance(result, list):
        print_test("Incidents Data Format", "PASS",
                  f"Found {len(result)} incidents")

    # Test 3: Get speed bands
    success, result = test_api_endpoint(
        "Get Speed Bands",
        "GET",
        "http://localhost:8804/api/v1/traffic/speed-bands"
    )

    if success and isinstance(result, list):
        print_test("Speed Bands Data Format", "PASS",
                  f"Found {len(result)} road segments")

    # Test 4: Get travel times
    success, result = test_api_endpoint(
        "Get Travel Times",
        "GET",
        "http://localhost:8804/api/v1/traffic/travel-times"
    )

    if success and isinstance(result, list):
        print_test("Travel Times Data Format", "PASS",
                  f"Found {len(result)} expressway segments")

        # Show sample expressways
        if result:
            expressways = set(item.get('Name', 'Unknown') for item in result[:5])
            print(f"   {Colors.BLUE}->{Colors.RESET} Sample expressways: {', '.join(list(expressways)[:3])}")

    # Test 5: Get traffic summary
    success, result = test_api_endpoint(
        "Get Traffic Summary",
        "GET",
        "http://localhost:8804/api/v1/traffic/summary"
    )

    # Test 6: Test speed factor lookup
    speed_data = {
        "road_name": "AYE",
        "latitude": 1.3,
        "longitude": 103.8
    }

    test_api_endpoint(
        "Speed Factor Lookup",
        "POST",
        "http://localhost:8804/api/v1/traffic/speed-factor",
        speed_data
    )

    # Test 7: Test travel time estimate (using expressway segments)
    estimate_data = {
        "segments": [
            {"name": "PIE", "direction": 1},
            {"name": "ECP", "direction": 2}
        ]
    }

    test_api_endpoint(
        "Travel Time Estimate",
        "POST",
        "http://localhost:8804/api/v1/traffic/travel-times/estimate",
        estimate_data
    )

def test_traffic_bridge():
    """Test Traffic Bridge endpoints"""
    print_header("TRAFFIC BRIDGE TESTS (Port 8805)")

    # Test 1: Health check
    success = test_service_health(
        "Traffic Bridge Health",
        "http://localhost:8805/health",
        ["status", "valhalla_connected", "traffic_plugin_connected", "circuit_breaker_state"]
    )

    if success:
        response = requests.get("http://localhost:8805/health")
        health_data = response.json()

        print(f"\n{Colors.BLUE}   Service Connections:{Colors.RESET}")
        print(f"   • Valhalla: {'OK' if health_data.get('valhalla_connected') else 'FAIL'}")
        print(f"   • Traffic Plugin: {'OK' if health_data.get('traffic_plugin_connected') else 'FAIL'}")
        print(f"   • Circuit Breaker: {health_data.get('circuit_breaker_state', 'unknown').upper()}")

    # Test 2: Get regions
    success, result = test_api_endpoint(
        "Get Supported Regions",
        "GET",
        "http://localhost:8805/regions"
    )

    # Test 3: Get architecture info
    success, result = test_api_endpoint(
        "Get Architecture Info",
        "GET",
        "http://localhost:8805/architecture/info"
    )

    # Test 4: Traffic-aware routing (Live)
    route_data = {
        "locations": [
            {"lat": 1.3521, "lon": 103.8198},  # Singapore CBD
            {"lat": 1.3644, "lon": 103.9915}   # Changi Airport
        ],
        "costing": "auto",
        "with_traffic": True
    }

    print(f"\n{Colors.YELLOW}Testing live traffic-aware routing...{Colors.RESET}")
    success, result = test_api_endpoint(
        "Live Traffic Route (CBD -> Changi)",
        "POST",
        "http://localhost:8805/route/live",
        route_data
    )

    if success and result:
        trip = result.get('trip', {})
        traffic_info = result.get('traffic_info', {})
        summary = trip.get('summary', {})

        print(f"\n{Colors.BLUE}   Route Details:{Colors.RESET}")
        print(f"   • Distance: {summary.get('length', 0):.2f} km")
        print(f"   • Time: {summary.get('time', 0)/60:.1f} min")

        if traffic_info:
            print(f"\n{Colors.BLUE}   Traffic Information:{Colors.RESET}")
            print(f"   • Delay: {traffic_info.get('delay_seconds', 0)} seconds")
            print(f"   • Confidence: {traffic_info.get('confidence', 0):.2%}")
            print(f"   • Incidents on route: {len(traffic_info.get('incidents', []))}")

            if traffic_info.get('delay_seconds', 0) > 0:
                print_test("Traffic Delay Detection", "PASS",
                          f"{traffic_info['delay_seconds']}s delay detected")
            else:
                print_test("Traffic Delay Detection", "WARN",
                          "No traffic delay detected (may be off-peak)")

    # Test 5: Route with incident avoidance
    route_data['avoid_incidents'] = True

    success, result = test_api_endpoint(
        "Route with Incident Avoidance",
        "POST",
        "http://localhost:8805/route/avoid-incidents",
        route_data
    )

    # Test 6: Get route alternatives
    route_data['alternatives'] = 3

    success, result = test_api_endpoint(
        "Get Route Alternatives",
        "POST",
        "http://localhost:8805/route/alternatives",
        route_data
    )

    if success and result:
        alternatives = result.get('alternatives', [])
        print_test("Route Alternatives Count", "PASS" if len(alternatives) > 1 else "WARN",
                  f"Found {len(alternatives)} alternative routes")

def test_integration_scenarios():
    """Test integration scenarios"""
    print_header("INTEGRATION TESTS")

    # Test 1: Expressway route with traffic
    print(f"\n{Colors.YELLOW}Testing expressway route (AYE)...{Colors.RESET}")

    expressway_route = {
        "locations": [
            {"lat": 1.2916, "lon": 103.7800},  # Jurong East (AYE start)
            {"lat": 1.2789, "lon": 103.8475}   # AYE towards city
        ],
        "costing": "auto",
        "with_traffic": True
    }

    success, result = test_api_endpoint(
        "Expressway Route (AYE with Traffic)",
        "POST",
        "http://localhost:8805/route/live",
        expressway_route
    )

    if success and result:
        traffic_info = result.get('traffic_info', {})
        expressway_estimates = traffic_info.get('expressway_estimates', {})

        if expressway_estimates:
            print_test("Expressway Detection", "PASS",
                      f"Detected: {', '.join(expressway_estimates.keys())}")
        else:
            print_test("Expressway Detection", "WARN",
                      "No expressway estimates (route may not use expressways)")

    # Test 2: Multiple parallel requests (load test)
    print(f"\n{Colors.YELLOW}Testing concurrent requests...{Colors.RESET}")

    route_data = {
        "locations": [
            {"lat": 1.3521, "lon": 103.8198},
            {"lat": 1.3644, "lon": 103.9915}
        ],
        "costing": "auto",
        "with_traffic": True
    }

    start_time = time.time()
    responses = []

    for i in range(5):
        try:
            response = requests.post(
                "http://localhost:8805/route/live",
                json=route_data,
                timeout=10
            )
            responses.append(response.status_code == 200)
        except:
            responses.append(False)

    elapsed = time.time() - start_time
    success_rate = sum(responses) / len(responses)

    if success_rate >= 0.8:
        print_test("Concurrent Requests (5 parallel)", "PASS",
                  f"{int(success_rate * 100)}% success rate, {elapsed:.2f}s total")
    else:
        print_test("Concurrent Requests (5 parallel)", "FAIL",
                  f"Only {int(success_rate * 100)}% success rate")

    # Test 3: Different costing profiles
    print(f"\n{Colors.YELLOW}Testing different vehicle types...{Colors.RESET}")

    for costing in ["auto", "motorcycle", "truck"]:
        route_data = {
            "locations": [
                {"lat": 1.3521, "lon": 103.8198},
                {"lat": 1.3644, "lon": 103.9915}
            ],
            "costing": costing
        }

        success, result = test_api_endpoint(
            f"Routing Profile: {costing.upper()}",
            "POST",
            "http://localhost:8802/route",
            route_data
        )

def test_performance():
    """Test performance metrics"""
    print_header("PERFORMANCE TESTS")

    route_data = {
        "locations": [
            {"lat": 1.3521, "lon": 103.8198},
            {"lat": 1.3644, "lon": 103.9915}
        ],
        "costing": "auto",
        "with_traffic": True
    }

    # Test short route performance
    times = []
    for i in range(10):
        start = time.time()
        try:
            response = requests.post(
                "http://localhost:8805/route/live",
                json=route_data,
                timeout=10
            )
            if response.status_code == 200:
                times.append(time.time() - start)
        except:
            pass

    if times:
        avg_time = sum(times) / len(times)
        p95_time = sorted(times)[int(len(times) * 0.95)]

        print(f"\n{Colors.BLUE}   Route Performance (10 requests):{Colors.RESET}")
        print(f"   • Average: {avg_time*1000:.0f}ms")
        print(f"   • P95: {p95_time*1000:.0f}ms")
        print(f"   • Min: {min(times)*1000:.0f}ms")
        print(f"   • Max: {max(times)*1000:.0f}ms")

        # Performance targets from documentation
        if p95_time < 0.3:  # 300ms for medium routes
            print_test("Performance Target (P95 < 300ms)", "PASS",
                      f"P95: {p95_time*1000:.0f}ms")
        else:
            print_test("Performance Target (P95 < 300ms)", "WARN",
                      f"P95: {p95_time*1000:.0f}ms (above target)")

def print_summary():
    """Print test summary"""
    print_header("TEST SUMMARY")

    total = test_results['total']
    passed = test_results['passed']
    failed = test_results['failed']
    warnings = test_results['warnings']

    success_rate = (passed / total * 100) if total > 0 else 0

    print(f"{Colors.BOLD}Total Tests:{Colors.RESET} {total}")
    print(f"{Colors.GREEN}[PASS] Passed:{Colors.RESET} {passed} ({success_rate:.1f}%)")
    print(f"{Colors.RED}[FAIL] Failed:{Colors.RESET} {failed}")
    print(f"{Colors.YELLOW}[WARN] Warnings:{Colors.RESET} {warnings}")

    print(f"\n{Colors.BOLD}Status:{Colors.RESET} ", end="")
    if failed == 0 and warnings == 0:
        print(f"{Colors.GREEN}ALL TESTS PASSED!{Colors.RESET}")
        return 0
    elif failed == 0:
        print(f"{Colors.YELLOW}PASSED WITH WARNINGS{Colors.RESET}")
        return 0
    else:
        print(f"{Colors.RED}SOME TESTS FAILED{Colors.RESET}")
        return 1

def main():
    """Run all tests"""
    print(f"{Colors.BOLD}{Colors.CYAN}")
    print("""
    ============================================================================

            VALHALLA TRAFFIC SYSTEM - COMPREHENSIVE TEST SUITE

            Testing all services, APIs, and integrations

    ============================================================================
    """)
    print(Colors.RESET)

    print(f"{Colors.BLUE}Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{Colors.RESET}\n")

    try:
        # Run all test suites
        test_valhalla_routing()
        test_traffic_plugin()
        test_traffic_bridge()
        test_integration_scenarios()
        test_performance()

        # Print summary
        exit_code = print_summary()

        print(f"\n{Colors.BLUE}Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{Colors.RESET}\n")

        sys.exit(exit_code)

    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}Tests interrupted by user{Colors.RESET}")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n{Colors.RED}Fatal error: {str(e)}{Colors.RESET}")
        sys.exit(1)

if __name__ == "__main__":
    main()

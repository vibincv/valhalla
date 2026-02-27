#!/usr/bin/env python3
"""
Quick Health Check for Valhalla Traffic System
Tests basic connectivity to all 5 services

Usage: python quick_test.py
"""

import requests
import json

print("\n" + "="*70)
print("  VALHALLA TRAFFIC SYSTEM - QUICK HEALTH CHECK")
print("="*70 + "\n")

services = [
    {
        "name": "Valhalla Core",
        "url": "http://localhost:8802/status",
        "port": 8802,
        "check": lambda r: "version" in r
    },
    {
        "name": "PostgreSQL Traffic",
        "desc": "Database (indirect check via traffic-plugin)",
        "skip": True
    },
    {
        "name": "Redis Traffic",
        "desc": "Cache (indirect check via traffic-plugin)",
        "skip": True
    },
    {
        "name": "Traffic Plugin",
        "url": "http://localhost:8804/health",
        "port": 8804,
        "check": lambda r: r.get("status") == "healthy"
    },
    {
        "name": "Traffic Bridge",
        "url": "http://localhost:8805/health",
        "port": 8805,
        "check": lambda r: r.get("status") == "healthy"
    }
]

passed = 0
failed = 0

for i, service in enumerate(services, 1):
    print(f"{i}. {service['name']:<25}", end=" ")

    if service.get('skip'):
        print("[SKIP] " + service.get('desc', ''))
        continue

    try:
        response = requests.get(service['url'], timeout=5)

        if response.status_code == 200:
            data = response.json()

            if service['check'](data):
                print(f"[PASS] Port {service['port']} responding")
                passed += 1

                # Show additional info
                if 'version' in data:
                    print(f"   -> Version: {data['version']}")
                if 'incident_count' in data:
                    print(f"   -> Incidents: {data['incident_count']}, " +
                          f"Speed Bands: {data['speed_band_count']}, " +
                          f"Travel Times: {data['travel_time_count']}")
                if 'circuit_breaker_state' in data:
                    print(f"   -> Circuit Breaker: {data['circuit_breaker_state'].upper()}")
                    print(f"   -> Valhalla: {'OK' if data.get('valhalla_connected') else 'FAIL'}")
                    print(f"   -> Traffic Plugin: {'OK' if data.get('traffic_plugin_connected') else 'FAIL'}")
            else:
                print(f"[FAIL] Service unhealthy")
                failed += 1
        else:
            print(f"[FAIL] HTTP {response.status_code}")
            failed += 1

    except requests.exceptions.ConnectionError:
        print(f"[FAIL] Connection refused (service not running?)")
        failed += 1
    except requests.exceptions.Timeout:
        print(f"[FAIL] Request timeout")
        failed += 1
    except Exception as e:
        print(f"[FAIL] {str(e)}")
        failed += 1

# Test a simple route
print(f"\n{6}. {'Test Route (CBD -> Changi)':<25}", end=" ")

try:
    route_data = {
        "locations": [
            {"lat": 1.3521, "lon": 103.8198},
            {"lat": 1.3644, "lon": 103.9915}
        ],
        "costing": "auto",
        "with_traffic": True
    }

    response = requests.post(
        "http://localhost:8805/route/live",
        json=route_data,
        timeout=10
    )

    if response.status_code == 200:
        result = response.json()
        trip = result.get('trip', {})
        summary = trip.get('summary', {})
        traffic_info = result.get('traffic_info', {})

        distance = summary.get('length', 0)
        time_min = summary.get('time', 0) / 60

        print(f"[PASS] Route calculated")
        print(f"   -> Distance: {distance:.2f} km, Time: {time_min:.1f} min")

        if traffic_info:
            delay = traffic_info.get('delay_seconds', 0)
            confidence = traffic_info.get('confidence', 0)
            print(f"   -> Traffic Delay: {delay}s, Confidence: {confidence:.1%}")
        passed += 1
    else:
        print(f"[FAIL] HTTP {response.status_code}")
        failed += 1

except Exception as e:
    print(f"[FAIL] {str(e)}")
    failed += 1

# Summary
print("\n" + "="*70)
print(f"  SUMMARY: {passed} passed, {failed} failed")

if failed == 0:
    print(f"  STATUS: ALL SERVICES OPERATIONAL")
else:
    print(f"  STATUS: SOME SERVICES FAILED")

print("="*70 + "\n")

# Exit code
exit(0 if failed == 0 else 1)

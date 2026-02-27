"""
Test All 3 LTA APIs Individually
"""
import asyncio
import httpx


async def test_traffic_incidents_api():
    """Test 1: TrafficIncidents API"""
    print("\n" + "="*60)
    print("TEST 1: LTA TrafficIncidents API")
    print("="*60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Check if API is accessible
        response = await client.get("http://localhost:8804/api/v1/traffic/incidents")

        if response.status_code == 200:
            data = response.json()
            incidents = data.get('incidents', [])
            print(f"[OK] TrafficIncidents API works!")
            print(f"  Total incidents: {len(incidents)}")

            if incidents:
                print(f"\n  Sample incidents:")
                for i, incident in enumerate(incidents[:3]):
                    print(f"    {i+1}. Type: {incident.get('Type')}")
                    print(f"       Message: {incident.get('Message', '')[:60]}...")
            else:
                print("  [INFO] No incidents currently (roads are clear!)")

            return True
        else:
            print(f"[FAIL] TrafficIncidents API error: {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return False


async def test_traffic_speed_bands_api():
    """Test 2: TrafficSpeedBands API"""
    print("\n" + "="*60)
    print("TEST 2: LTA TrafficSpeedBands API (500 roads)")
    print("="*60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Check if API is accessible
        response = await client.get("http://localhost:8804/api/v1/traffic/speed-bands")

        if response.status_code == 200:
            data = response.json()
            speed_bands = data.get('speed_bands', [])
            print(f"[OK] TrafficSpeedBands API works!")
            print(f"  Total roads monitored: {len(speed_bands)}")

            if speed_bands:
                # Analyze speed data
                total_speed = 0
                fast_roads = 0
                slow_roads = 0

                print(f"\n  Sample speed bands:")
                for i, band in enumerate(speed_bands[:5]):
                    speed = band.get('SpeedBand', 0)
                    road = band.get('RoadName', 'Unknown')
                    print(f"    {i+1}. {road}: {speed} km/h")

                    total_speed += speed
                    if speed > 50:
                        fast_roads += 1
                    elif speed < 30:
                        slow_roads += 1

                avg_speed = total_speed / len(speed_bands)
                print(f"\n  Overall Statistics:")
                print(f"    Average speed: {avg_speed:.1f} km/h")
                print(f"    Fast roads (>50 km/h): {fast_roads}")
                print(f"    Slow roads (<30 km/h): {slow_roads}")
            else:
                print("  [WARN] No speed band data available")

            return True
        else:
            print(f"[FAIL] TrafficSpeedBands API error: {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return False


async def test_est_travel_times_api():
    """Test 3: EstTravelTimes API"""
    print("\n" + "="*60)
    print("TEST 3: LTA EstTravelTimes API (Expressways)")
    print("="*60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Check if API is accessible (correct endpoint)
        response = await client.get("http://localhost:8804/api/v1/traffic/travel-times")

        if response.status_code == 200:
            data = response.json()
            estimates = data.get('estimates', [])
            print(f"[OK] EstTravelTimes API works!")
            print(f"  Total expressway segments: {len(estimates)}")

            if estimates:
                # Group by expressway
                expressways = {}
                for est in estimates:
                    exp_name = est.get('Name', 'Unknown').split('(')[0].strip()
                    if exp_name not in expressways:
                        expressways[exp_name] = []
                    expressways[exp_name].append(est)

                print(f"\n  Expressways monitored: {len(expressways)}")
                print(f"\n  Sample travel times:")

                for exp_name, segments in list(expressways.items())[:8]:
                    total_time = sum(s.get('EstTime', 0) for s in segments)
                    print(f"    {exp_name}: {len(segments)} segments, ~{total_time} min total")

                # Find slowest segment
                slowest = max(estimates, key=lambda x: x.get('EstTime', 0))
                print(f"\n  Slowest segment right now:")
                print(f"    {slowest.get('Name', 'Unknown')}")
                print(f"    Estimated time: {slowest.get('EstTime', 0)} minutes")
            else:
                print("  [WARN] No travel time data available")

            return True
        else:
            print(f"[FAIL] EstTravelTimes API error: {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return False


async def test_all_3_apis_in_route():
    """Test 4: Verify All 3 APIs Used in Route"""
    print("\n" + "="*60)
    print("TEST 4: All 3 APIs Used Together in Route")
    print("="*60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Test a route with expressways AND regular roads
        response = await client.post(
            "http://localhost:8805/route/live",
            json={
                "locations": [
                    {"lat": 1.3521, "lon": 103.8198},  # Marina Bay
                    {"lat": 1.2897, "lon": 103.8501}   # Changi Airport
                ],
                "costing": "auto",
                "with_traffic": True
            }
        )

        if response.status_code == 200:
            data = response.json()

            if 'traffic_info' in data and 'data_sources' in data['traffic_info']:
                sources = data['traffic_info']['data_sources']

                print(f"[CHECKING] Data sources used in route calculation:")
                print(f"  1. TrafficIncidents: {sources.get('incidents', False)}")
                print(f"  2. TrafficSpeedBands: {sources.get('speed_bands', False)}")
                print(f"  3. EstTravelTimes: {sources.get('travel_times', False)}")

                # Count how many are being used
                used_count = sum([
                    sources.get('incidents', False),
                    sources.get('speed_bands', False),
                    sources.get('travel_times', False)
                ])

                print(f"\n  APIs actively used: {used_count}/3")

                if used_count == 3:
                    print(f"  [OK] All 3 APIs are being used! ✓✓✓")
                    return True
                elif used_count == 2:
                    print(f"  [WARN] Only 2/3 APIs being used")
                    if not sources.get('speed_bands'):
                        print(f"    - SpeedBands not used (route may not have matching roads)")
                    return False
                else:
                    print(f"  [FAIL] Only {used_count}/3 APIs being used")
                    return False
            else:
                print(f"[FAIL] No data_sources field in response")
                return False
        else:
            print(f"[FAIL] Route request error: {response.status_code}")
            return False


async def test_route_with_regular_roads():
    """Test 5: Route with Regular Roads (for SpeedBands)"""
    print("\n" + "="*60)
    print("TEST 5: Route with Regular Roads (SpeedBands Test)")
    print("="*60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Test a route with more regular roads
        # Orchard Road to Marina Bay (should use SpeedBands)
        response = await client.post(
            "http://localhost:8805/route/live",
            json={
                "locations": [
                    {"lat": 1.3048, "lon": 103.8318},  # Orchard Road
                    {"lat": 1.2897, "lon": 103.8501}   # Marina Bay
                ],
                "costing": "auto",
                "with_traffic": True
            }
        )

        if response.status_code == 200:
            data = response.json()

            if 'traffic_info' in data and 'data_sources' in data['traffic_info']:
                sources = data['traffic_info']['data_sources']

                print(f"[CHECKING] Route: Orchard -> Marina Bay")
                print(f"  TrafficIncidents: {sources.get('incidents', False)}")
                print(f"  TrafficSpeedBands: {sources.get('speed_bands', False)}")
                print(f"  EstTravelTimes: {sources.get('travel_times', False)}")

                if sources.get('speed_bands'):
                    print(f"\n  [OK] SpeedBands IS being used on this route!")
                    return True
                else:
                    print(f"\n  [WARN] SpeedBands still not used")
                    print(f"    Route may not have roads in LTA's 500-road coverage")
                    return False
            else:
                print(f"[FAIL] No data_sources field")
                return False
        else:
            print(f"[FAIL] Route error: {response.status_code}")
            return False


async def main():
    """Run all API tests"""
    print("\n")
    print("+==========================================================+")
    print("|              3 LTA APIs VERIFICATION TEST                |")
    print("|       TrafficIncidents + SpeedBands + EstTravelTimes     |")
    print("+==========================================================+")

    results = {
        "incidents": False,
        "speed_bands": False,
        "travel_times": False,
        "all_3_used": False
    }

    try:
        # Test each API individually
        results["incidents"] = await test_traffic_incidents_api()
        results["speed_bands"] = await test_traffic_speed_bands_api()
        results["travel_times"] = await test_est_travel_times_api()

        # Test all 3 together
        results["all_3_used"] = await test_all_3_apis_in_route()

        # Try alternative route
        await test_route_with_regular_roads()

        # Summary
        print("\n" + "="*60)
        print("SUMMARY")
        print("="*60)
        print(f"✓ TrafficIncidents API:  {'[OK]' if results['incidents'] else '[FAIL]'}")
        print(f"✓ TrafficSpeedBands API: {'[OK]' if results['speed_bands'] else '[FAIL]'}")
        print(f"✓ EstTravelTimes API:    {'[OK]' if results['travel_times'] else '[FAIL]'}")
        print(f"\n✓ All 3 APIs used together: {'[OK]' if results['all_3_used'] else '[PARTIAL]'}")

        print("\n" + "="*60)

        if all(results.values()):
            print("ALL 3 APIs WORKING AND USED! ✓✓✓")
        elif results["incidents"] and results["speed_bands"] and results["travel_times"]:
            print("ALL 3 APIs WORKING!")
            print("NOTE: SpeedBands may not match all routes (depends on road coverage)")
        else:
            print("SOME APIS NOT WORKING")

        print("="*60 + "\n")

    except Exception as e:
        print(f"\n[ERROR] Test suite failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())

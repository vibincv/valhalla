"""
Test Expressway Routes with EstTravelTimes API
"""
import asyncio
import httpx
import json


async def test_expressway_route():
    """Test route that definitely uses expressways"""
    print("\n" + "="*60)
    print("EXPRESSWAY ROUTE TEST - EstTravelTimes API")
    print("="*60)

    # Routes known to use expressways
    test_routes = [
        {
            "name": "Marina Bay -> Changi Airport (via CTE/PIE)",
            "start": {"lat": 1.3521, "lon": 103.8198},
            "end": {"lat": 1.2897, "lon": 103.8501},
            "expected_expressways": ["CTE", "PIE"]
        },
        {
            "name": "Jurong -> City (via AYE/ECP)",
            "start": {"lat": 1.3329, "lon": 103.7436},  # Jurong East
            "end": {"lat": 1.2897, "lon": 103.8501},    # Changi
            "expected_expressways": ["AYE", "PIE", "ECP"]
        },
        {
            "name": "Woodlands -> Changi (via BKE/PIE)",
            "start": {"lat": 1.4382, "lon": 103.7891},  # Woodlands
            "end": {"lat": 1.2897, "lon": 103.8501},    # Changi
            "expected_expressways": ["BKE", "PIE"]
        }
    ]

    async with httpx.AsyncClient(timeout=30.0) as client:
        for route_info in test_routes:
            print(f"\n{'='*60}")
            print(f"Route: {route_info['name']}")
            print(f"Expected expressways: {', '.join(route_info['expected_expressways'])}")
            print(f"{'='*60}")

            # Get route with traffic
            response = await client.post(
                "http://localhost:8805/route/live",
                json={
                    "locations": [route_info["start"], route_info["end"]],
                    "costing": "auto",
                    "with_traffic": True
                }
            )

            if response.status_code == 200:
                data = response.json()

                # Check data sources
                if 'traffic_info' in data and 'data_sources' in data['traffic_info']:
                    sources = data['traffic_info']['data_sources']
                    traffic_info = data['traffic_info']

                    print(f"\n[RESULTS]")
                    print(f"  TrafficIncidents:  {sources.get('incidents', False)}")
                    print(f"  TrafficSpeedBands: {sources.get('speed_bands', False)}")
                    print(f"  EstTravelTimes:    {sources.get('travel_times', False)}")

                    print(f"\n[TRAFFIC INFO]")
                    print(f"  Base ETA:     {traffic_info.get('base_eta_seconds', 0)/60:.1f} min")
                    print(f"  Adjusted ETA: {traffic_info.get('adjusted_eta_seconds', 0)/60:.1f} min")
                    print(f"  Delay:        {traffic_info.get('delay_seconds', 0)/60:.1f} min")
                    print(f"  Confidence:   {traffic_info.get('confidence', 0)*100:.0f}%")

                    # Check if EstTravelTimes is being used
                    if sources.get('travel_times'):
                        print(f"\n  [OK] EstTravelTimes API IS BEING USED!")

                        # Extract route details to see expressways
                        if 'trip' in data:
                            trip = data['trip']
                            if 'legs' in trip and len(trip['legs']) > 0:
                                leg = trip['legs'][0]
                                if 'maneuvers' in leg:
                                    expressways_found = set()
                                    for maneuver in leg['maneuvers']:
                                        for street_name in maneuver.get('street_names', []):
                                            street_upper = street_name.upper()
                                            for exp_code in ["AYE", "BKE", "CTE", "ECP", "KJE", "PIE", "SLE", "TPE"]:
                                                if exp_code in street_upper:
                                                    expressways_found.add(exp_code)

                                    if expressways_found:
                                        print(f"  Expressways detected: {', '.join(sorted(expressways_found))}")
                                    else:
                                        print(f"  [WARN] No expressways found in route (unexpected!)")

                        return True
                    else:
                        print(f"\n  [FAIL] EstTravelTimes NOT being used!")
                        print(f"    This route should have expressways!")
                        return False
                else:
                    print(f"[FAIL] No data_sources in response")
                    return False
            else:
                print(f"[FAIL] Route request error: {response.status_code}")
                print(f"  Response: {response.text[:200]}")
                return False


async def check_est_travel_times_cache():
    """Check if EstTravelTimes cache has data"""
    print("\n" + "="*60)
    print("CHECKING EstTravelTimes CACHE")
    print("="*60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get("http://localhost:8804/api/v1/traffic/travel-times")

        if response.status_code == 200:
            data = response.json()
            estimates = data.get('estimates', [])

            print(f"\n[CACHE STATUS]")
            print(f"  Total segments: {len(estimates)}")

            if estimates:
                print(f"  [OK] Cache has data!")

                # Group by expressway
                expressways = {}
                for est in estimates:
                    exp_name = est.get('name', '').split('(')[0].strip()
                    if exp_name not in expressways:
                        expressways[exp_name] = []
                    expressways[exp_name].append(est)

                print(f"\n  Expressways in cache:")
                for exp_name in sorted(expressways.keys()):
                    segments = expressways[exp_name]
                    total_time = sum(s.get('est_time', 0) for s in segments)
                    print(f"    {exp_name}: {len(segments)} segments, ~{total_time} min")

                return True
            else:
                print(f"  [WARN] Cache is EMPTY!")
                print(f"    The LTA API might not be returning data right now")
                print(f"    Or the cache hasn't been populated yet")
                return False
        else:
            print(f"[FAIL] API error: {response.status_code}")
            return False


async def trigger_cache_refresh():
    """Manually trigger cache refresh"""
    print("\n" + "="*60)
    print("TRIGGERING CACHE REFRESH")
    print("="*60)

    async with httpx.AsyncClient(timeout=60.0) as client:
        print("\n[INFO] Requesting manual refresh of all traffic data...")
        response = await client.post("http://localhost:8804/api/v1/traffic/refresh")

        if response.status_code == 200:
            data = response.json()
            print(f"[OK] Refresh successful!")
            print(f"  Status: {data.get('status', 'unknown')}")

            if 'refreshed' in data:
                refreshed = data['refreshed']
                print(f"\n  Data refreshed:")
                print(f"    Incidents:     {refreshed.get('incidents', 0)} items")
                print(f"    Speed Bands:   {refreshed.get('speed_bands', 0)} items")
                print(f"    Travel Times:  {refreshed.get('travel_times', 0)} items")

                if refreshed.get('travel_times', 0) > 0:
                    print(f"\n  [OK] Travel times now cached!")
                    return True
                else:
                    print(f"\n  [WARN] Travel times still empty")
                    print(f"    LTA API might not be providing data")
                    return False
            return True
        else:
            print(f"[FAIL] Refresh error: {response.status_code}")
            return False


async def main():
    """Run all expressway tests"""
    print("\n")
    print("+"+"="*58+"+")
    print("|"+" "*10+"EXPRESSWAY ROUTE TEST - EstTravelTimes"+" "*10+"|")
    print("+"+"="*58+"+")

    try:
        # Step 1: Check cache status
        cache_has_data = await check_est_travel_times_cache()

        if not cache_has_data:
            print("\n[ACTION] Cache empty, triggering refresh...")
            await trigger_cache_refresh()

            # Wait a moment for cache to populate
            print("\n[INFO] Waiting 5 seconds for cache to populate...")
            await asyncio.sleep(5)

            # Check again
            await check_est_travel_times_cache()

        # Step 2: Test expressway routes
        await test_expressway_route()

        print("\n" + "="*60)
        print("TEST COMPLETE")
        print("="*60 + "\n")

    except Exception as e:
        print(f"\n[ERROR] Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())

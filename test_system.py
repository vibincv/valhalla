"""
Test Valhalla System with SOLID Architecture
"""
import asyncio
import httpx


async def test_valhalla_basic():
    """Test 1: Basic Valhalla Routing"""
    print("\n" + "="*60)
    print("TEST 1: Valhalla Basic Routing")
    print("="*60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            "http://localhost:8802/route",
            json={
                "locations": [
                    {"lat": 1.3521, "lon": 103.8198},  # Marina Bay
                    {"lat": 1.2897, "lon": 103.8501}   # Changi Airport
                ],
                "costing": "auto",
                "units": "kilometers"
            }
        )

        if response.status_code == 200:
            data = response.json()
            summary = data['trip']['summary']
            print(f"[OK] Valhalla routing works!")
            print(f"  Distance: {summary['length']:.2f} km")
            print(f"  Time: {summary['time']/60:.1f} minutes")
            print(f"  Highway: {summary['has_highway']}")
            print(f"  Toll: {summary['has_toll']}")
            return True
        else:
            print(f"[FAIL] Valhalla error: {response.status_code}")
            return False


async def test_solid_architecture():
    """Test 2: SOLID Architecture Endpoints"""
    print("\n" + "="*60)
    print("TEST 2: SOLID Architecture Endpoints")
    print("="*60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Test regions endpoint
        print("\n[Testing] GET /regions")
        response = await client.get("http://localhost:8805/regions")

        if response.status_code == 200:
            data = response.json()
            print(f"[OK] Regions endpoint works!")
            print(f"  Supported regions: {data['regions']}")
            print(f"  Default: {data['default']}")
            print(f"  Architecture: {data['architecture']}")
        else:
            print(f"[FAIL] Regions endpoint error: {response.status_code}")

        # Test architecture info
        print("\n[Testing] GET /architecture/info")
        response = await client.get("http://localhost:8805/architecture/info")

        if response.status_code == 200:
            data = response.json()
            print(f"[OK] Architecture info works!")
            print(f"  Architecture: {data['architecture']}")
            print(f"  Principles: {len(data['principles'])} SOLID principles")
            print(f"  Design patterns: {list(data['design_patterns'].keys())}")
        else:
            print(f"[FAIL] Architecture info error: {response.status_code}")


async def test_traffic_integration():
    """Test 3: Traffic Integration (SOLID)"""
    print("\n" + "="*60)
    print("TEST 3: Traffic Integration with SOLID Architecture")
    print("="*60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Test with traffic
        print("\n[Testing] POST /route/live (with traffic)")
        response = await client.post(
            "http://localhost:8805/route/live",
            json={
                "locations": [
                    {"lat": 1.3521, "lon": 103.8198},
                    {"lat": 1.2897, "lon": 103.8501}
                ],
                "costing": "auto",
                "with_traffic": True
            }
        )

        if response.status_code == 200:
            data = response.json()
            print(f"[OK] Traffic integration works!")
            print(f"  Traffic adjusted: {data.get('traffic_adjusted', False)}")

            if 'traffic_info' in data:
                info = data['traffic_info']
                print(f"  Base ETA: {info.get('base_eta_seconds', 0)/60:.1f} min")
                print(f"  Adjusted ETA: {info.get('adjusted_eta_seconds', 0)/60:.1f} min")
                print(f"  Delay: {info.get('delay_seconds', 0)/60:.1f} min")
                print(f"  Confidence: {info.get('confidence', 0)*100:.0f}%")
                print(f"  Congestion: {info.get('congestion_level', 'unknown')}")

                if 'data_sources' in info:
                    sources = info['data_sources']
                    print(f"\n  Data Sources Used:")
                    print(f"    - TrafficIncidents: {sources.get('incidents', False)}")
                    print(f"    - TrafficSpeedBands: {sources.get('speed_bands', False)}")
                    print(f"    - EstTravelTimes: {sources.get('travel_times', False)}")
        else:
            print(f"[FAIL] Traffic integration error: {response.status_code}")
            print(f"  Response: {response.text[:200]}")


async def test_traffic_flag():
    """Test 4: Traffic On/Off Flag"""
    print("\n" + "="*60)
    print("TEST 4: Traffic Feature Flag (with_traffic)")
    print("="*60)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Test WITHOUT traffic
        print("\n[Testing] POST /route/live (with_traffic=false)")
        response = await client.post(
            "http://localhost:8805/route/live",
            json={
                "locations": [
                    {"lat": 1.3521, "lon": 103.8198},
                    {"lat": 1.2897, "lon": 103.8501}
                ],
                "costing": "auto",
                "with_traffic": False
            }
        )

        if response.status_code == 200:
            data = response.json()
            print(f"[OK] Traffic disable flag works!")
            print(f"  Traffic adjusted: {data.get('traffic_adjusted', False)}")

            if 'traffic_info' in data:
                info = data['traffic_info']
                print(f"  Confidence: {info.get('confidence', 0)*100:.0f}% (should be 0%)")
                print(f"  Delay: {info.get('delay_seconds', 0)} seconds (should be 0)")
        else:
            print(f"[FAIL] Traffic flag error: {response.status_code}")


async def test_health():
    """Test 5: Service Health"""
    print("\n" + "="*60)
    print("TEST 5: Service Health Checks")
    print("="*60)

    services = [
        ("Valhalla", "http://localhost:8802/status"),
        ("Traffic Plugin", "http://localhost:8804/health"),
        ("Traffic Bridge", "http://localhost:8805/health"),
    ]

    async with httpx.AsyncClient(timeout=10.0) as client:
        for name, url in services:
            try:
                response = await client.get(url)
                if response.status_code == 200:
                    print(f"[OK] {name}: Healthy")
                else:
                    print(f"[WARN] {name}: Status {response.status_code}")
            except Exception as e:
                print(f"[FAIL] {name}: {str(e)[:50]}")


async def main():
    """Run all tests"""
    print("\n")
    print("+" + "="*58 + "+")
    print("|" + " "*15 + "VALHALLA SYSTEM TEST" + " "*23 + "|")
    print("|" + " "*12 + "SOLID Architecture Validation" + " "*17 + "|")
    print("+" + "="*58 + "+")

    try:
        # Test 1: Basic routing
        await test_valhalla_basic()

        # Test 2: SOLID endpoints
        await test_solid_architecture()

        # Test 3: Traffic integration
        await test_traffic_integration()

        # Test 4: Traffic flag
        await test_traffic_flag()

        # Test 5: Health checks
        await test_health()

        print("\n" + "="*60)
        print("ALL TESTS COMPLETED!")
        print("="*60 + "\n")

    except Exception as e:
        print(f"\n[ERROR] Test suite failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())

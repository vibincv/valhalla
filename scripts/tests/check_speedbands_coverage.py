"""Check if TrafficSpeedBands API includes expressway data"""
import httpx
import asyncio

async def check_coverage():
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get("http://localhost:8804/api/v1/traffic/speed-bands")
        data = response.json()

        total = data.get("total", 0)
        speed_bands = data.get("speed_bands", [])

        # Search for expressways
        expressway_keywords = [
            "EXPRESSWAY", "PIE", "CTE", "AYE", "BKE", "ECP", "KJE", "SLE", "TPE",
            "PAN ISLAND", "CENTRAL", "AYER RAJAH", "BUKIT TIMAH", "EAST COAST",
            "KRANJI", "SELETAR", "TAMPINES"
        ]

        expressways = []
        for road in speed_bands:
            road_name = road.get("road_name", "").upper()
            for keyword in expressway_keywords:
                if keyword in road_name:
                    expressways.append(road)
                    break

        # Count by road category
        categories = {}
        for road in speed_bands:
            cat = road.get("road_category", "unknown")
            categories[cat] = categories.get(cat, 0) + 1

        print(f"TrafficSpeedBands API Coverage Analysis")
        print("="*60)
        print(f"Total roads in SpeedBands API: {total}")
        print(f"Expressway roads found: {len(expressways)}")
        print()

        print("Road Categories:")
        print("-"*60)
        category_names = {
            "1": "Expressway",
            "2": "Major Arterial Road",
            "3": "Arterial Road",
            "4": "Minor Arterial Road",
            "5": "Small Road",
            "6": "Slip Road",
            "7": "Short Tunnel"
        }
        for cat, count in sorted(categories.items()):
            cat_name = category_names.get(cat, f"Unknown ({cat})")
            print(f"  Category {cat} ({cat_name}): {count} roads")

        print()
        print("Sample Expressway Roads Found:")
        print("-"*60)
        if expressways:
            for road in expressways[:15]:
                print(f"  {road['road_name']} (Category: {road['road_category']})")
        else:
            print("  No expressway roads found!")

        print()
        print("Conclusion:")
        print("-"*60)
        if len(expressways) > 0:
            print(f"✓ TrafficSpeedBands DOES include expressways ({len(expressways)} roads)")
        else:
            print(f"✗ TrafficSpeedBands does NOT include expressways")

asyncio.run(check_coverage())

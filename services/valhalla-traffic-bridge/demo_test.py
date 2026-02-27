"""
Mock demonstration of Valhalla-Traffic Bridge functionality
(No dependencies required - pure Python logic demo)
"""

import json
from datetime import datetime


# ── Mock Data ─────────────────────────────────────────────────────────────────

MOCK_VALHALLA_RESPONSE = {
    "trip": {
        "summary": {"time": 1200, "length": 25.3},  # 20 minutes, 25.3 km
        "legs": [{
            "shape": "encoded_polyline_data_here",
            "summary": {"time": 1200, "length": 25.3},
            "maneuvers": []
        }]
    }
}

MOCK_INCIDENTS = [
    {
        "type": "Accident",
        "latitude": 1.3,
        "longitude": 103.85,
        "message": "Accident at PIE near Bedok exit",
        "distance_meters": 250,
        "eta_penalty": 0.25  # 25% delay
    },
    {
        "type": "Heavy Traffic",
        "latitude": 1.32,
        "longitude": 103.88,
        "message": "Heavy traffic on ECP",
        "distance_meters": 500,
        "eta_penalty": 0.15  # 15% delay
    }
]

MOCK_SPEED_INFO = {
    "avg_speed_factor": 0.75,  # Roads running at 75% of normal speed
    "congestion_level": "medium",
    "data_available": True
}


# ── Traffic Cost Calculation Logic ────────────────────────────────────────────

def calculate_incident_delay(incidents, base_time):
    """Calculate delay from incidents."""
    if not incidents:
        return 0.0

    max_penalty = max([inc["eta_penalty"] for inc in incidents])
    delay = base_time * max_penalty
    return delay


def calculate_speed_delay(speed_info, base_time):
    """Calculate delay from reduced speeds."""
    if not speed_info.get("data_available"):
        return 0.0

    speed_factor = speed_info["avg_speed_factor"]

    if speed_factor >= 1.0 or speed_factor <= 0:
        return 0.0

    delay = base_time * (1.0 / speed_factor - 1.0)
    return delay


def calculate_traffic_adjusted_route(valhalla_response, incidents, speed_info):
    """Main logic: Adjust route based on traffic."""
    base_time = valhalla_response["trip"]["legs"][0]["summary"]["time"]

    # Calculate delays
    incident_delay = calculate_incident_delay(incidents, base_time)
    speed_delay = calculate_speed_delay(speed_info, base_time)

    total_delay = incident_delay + speed_delay
    adjusted_time = base_time + total_delay

    # Build response
    result = {
        "trip": valhalla_response["trip"],
        "traffic_adjusted": True,
        "traffic_info": {
            "base_eta_seconds": base_time,
            "adjusted_eta_seconds": adjusted_time,
            "delay_seconds": total_delay,
            "delay_percent": (total_delay / base_time * 100) if base_time > 0 else 0,
            "incidents_count": len(incidents),
            "avg_speed_factor": speed_info["avg_speed_factor"],
            "congestion_level": speed_info["congestion_level"],
            "confidence": 0.8
        },
        "nearby_incidents": incidents,
        "timestamp": datetime.utcnow().isoformat()
    }

    # Update route time
    result["trip"]["legs"][0]["summary"]["time"] = int(adjusted_time)

    return result


# ── Demo Execution ────────────────────────────────────────────────────────────

def main():
    print("=" * 70)
    print("VALHALLA-TRAFFIC BRIDGE DEMO")
    print("=" * 70)
    print()

    print("Route: Marina Bay -> Changi Airport")
    print()

    # Step 1: Base route from Valhalla
    print("STEP 1: Base Route (from Valhalla)")
    print("-" * 70)
    print(f"  Distance: {MOCK_VALHALLA_RESPONSE['trip']['summary']['length']} km")
    print(f"  Base ETA: {MOCK_VALHALLA_RESPONSE['trip']['summary']['time']} seconds ({MOCK_VALHALLA_RESPONSE['trip']['summary']['time'] // 60} minutes)")
    print()

    # Step 2: Traffic conditions
    print("STEP 2: Traffic Conditions")
    print("-" * 70)
    print(f"  Incidents detected: {len(MOCK_INCIDENTS)}")
    for inc in MOCK_INCIDENTS:
        print(f"    - {inc['type']}: {inc['message']}")
        print(f"      Distance: {inc['distance_meters']}m, Penalty: {inc['eta_penalty']*100:.0f}%")
    print()
    print(f"  Speed conditions:")
    print(f"    - Average speed factor: {MOCK_SPEED_INFO['avg_speed_factor']:.2f} (75% of normal)")
    print(f"    - Congestion level: {MOCK_SPEED_INFO['congestion_level'].upper()}")
    print()

    # Step 3: Calculate adjusted route
    print("STEP 3: Traffic-Adjusted Route")
    print("-" * 70)

    result = calculate_traffic_adjusted_route(
        MOCK_VALHALLA_RESPONSE,
        MOCK_INCIDENTS,
        MOCK_SPEED_INFO
    )

    base_time = result["traffic_info"]["base_eta_seconds"]
    adjusted_time = result["traffic_info"]["adjusted_eta_seconds"]
    delay = result["traffic_info"]["delay_seconds"]
    delay_pct = result["traffic_info"]["delay_percent"]

    print(f"  Base ETA:     {base_time} seconds ({base_time // 60} minutes)")
    print(f"  Adjusted ETA: {adjusted_time:.0f} seconds ({adjusted_time // 60:.0f} minutes)")
    print(f"  Delay:        +{delay:.0f} seconds (+{delay // 60:.0f} minutes) [{delay_pct:.1f}% longer]")
    print()
    print(f"  Breakdown:")
    incident_delay = calculate_incident_delay(MOCK_INCIDENTS, base_time)
    speed_delay = calculate_speed_delay(MOCK_SPEED_INFO, base_time)
    print(f"    - Incident delay:  +{incident_delay:.0f}s (+{incident_delay // 60:.0f} min)")
    print(f"    - Speed delay:     +{speed_delay:.0f}s (+{speed_delay // 60:.0f} min)")
    print()

    # Step 4: Show full response
    print("STEP 4: API Response Preview")
    print("-" * 70)
    print(json.dumps(result["traffic_info"], indent=2))
    print()

    # Summary
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"[OK] Traffic-aware routing WORKING")
    print(f"[OK] Detected {len(MOCK_INCIDENTS)} incidents along route")
    print(f"[OK] Adjusted ETA from {base_time//60}min to {adjusted_time//60:.0f}min (+{delay//60:.0f}min)")
    print(f"[OK] User gets realistic arrival time with traffic conditions")
    print()
    print("This is the CORE LOGIC that runs in the bridge service!")
    print("=" * 70)


if __name__ == "__main__":
    main()

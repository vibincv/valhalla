#!/usr/bin/env python3
"""
GraphHopper vs Valhalla Route Comparison Tool
Compares routing accuracy between both engines
"""

import requests
import json
from typing import List, Tuple, Dict
from dataclasses import dataclass, asdict
from datetime import datetime
import sys

@dataclass
class RouteComparison:
    name: str
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float
    gh_distance: float
    gh_duration: float
    vh_distance: float
    vh_duration: float
    distance_diff_pct: float
    duration_diff_pct: float
    status: str

class RoutingComparer:
    def __init__(self, gh_url: str, vh_url: str):
        self.gh_url = gh_url
        self.vh_url = vh_url
        self.timeout = 30

    def get_graphhopper_route(self, start: Tuple[float, float], end: Tuple[float, float]) -> Dict:
        """Get route from GraphHopper service"""
        payload = {
            "locations": [
                {"latitude": start[0], "longitude": start[1]},
                {"latitude": end[0], "longitude": end[1]}
            ],
            "carType": 1,
            "scheme": "CUSTOM",
            "withPolyline": True,
            "withTollFee": False
        }

        try:
            response = requests.post(self.gh_url, json=payload, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()

            route = data['routes'][0]
            leg = route['legs'][0]

            return {
                'distance': leg['distance'] / 1000,  # Convert to km
                'duration': leg['duration'],  # seconds
                'success': True
            }
        except Exception as e:
            print(f"    GraphHopper Error: {e}")
            return {'success': False, 'error': str(e)}

    def get_valhalla_route(self, start: Tuple[float, float], end: Tuple[float, float]) -> Dict:
        """Get route from Valhalla"""
        payload = {
            "locations": [
                {"lat": start[0], "lon": start[1]},
                {"lat": end[0], "lon": end[1]}
            ],
            "costing": "auto",
            "directions_options": {"units": "kilometers"}
        }

        try:
            response = requests.post(self.vh_url, json=payload, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()

            summary = data['trip']['summary']

            return {
                'distance': summary['length'],
                'duration': summary['time'],
                'success': True
            }
        except Exception as e:
            print(f"    Valhalla Error: {e}")
            return {'success': False, 'error': str(e)}

    def compare_routes(self, test_cases: List[Dict]) -> List[RouteComparison]:
        """Compare routes between GraphHopper and Valhalla"""
        results = []
        success_count = 0
        failure_count = 0

        print("\n" + "="*80)
        print("ROUTE COMPARISON TEST")
        print("="*80)

        for i, test_case in enumerate(test_cases):
            print(f"\n[{i+1}/{len(test_cases)}] {test_case['name']}")
            print(f"    From: ({test_case['start'][0]:.4f}, {test_case['start'][1]:.4f})")
            print(f"    To:   ({test_case['end'][0]:.4f}, {test_case['end'][1]:.4f})")

            # Get routes from both engines
            gh_route = self.get_graphhopper_route(test_case['start'], test_case['end'])
            vh_route = self.get_valhalla_route(test_case['start'], test_case['end'])

            if not gh_route['success'] or not vh_route['success']:
                failure_count += 1
                comparison = RouteComparison(
                    name=test_case['name'],
                    start_lat=test_case['start'][0],
                    start_lon=test_case['start'][1],
                    end_lat=test_case['end'][0],
                    end_lon=test_case['end'][1],
                    gh_distance=0,
                    gh_duration=0,
                    vh_distance=0,
                    vh_duration=0,
                    distance_diff_pct=0,
                    duration_diff_pct=0,
                    status="FAILED"
                )
                results.append(comparison)
                print(f"    ❌ FAILED")
                continue

            # Calculate differences
            distance_diff = abs(gh_route['distance'] - vh_route['distance']) / gh_route['distance'] * 100
            duration_diff = abs(gh_route['duration'] - vh_route['duration']) / gh_route['duration'] * 100

            # Determine status
            if distance_diff <= 5 and duration_diff <= 10:
                status = "✅ PASS"
                success_count += 1
            elif distance_diff <= 10 and duration_diff <= 15:
                status = "⚠️  WARN"
                success_count += 1
            else:
                status = "❌ FAIL"
                failure_count += 1

            comparison = RouteComparison(
                name=test_case['name'],
                start_lat=test_case['start'][0],
                start_lon=test_case['start'][1],
                end_lat=test_case['end'][0],
                end_lon=test_case['end'][1],
                gh_distance=gh_route['distance'],
                gh_duration=gh_route['duration'],
                vh_distance=vh_route['distance'],
                vh_duration=vh_route['duration'],
                distance_diff_pct=distance_diff,
                duration_diff_pct=duration_diff,
                status=status
            )

            results.append(comparison)

            # Print results
            print(f"    GraphHopper: {gh_route['distance']:>7.2f}km, {gh_route['duration']/60:>6.1f}min")
            print(f"    Valhalla:    {vh_route['distance']:>7.2f}km, {vh_route['duration']/60:>6.1f}min")
            print(f"    Difference:  {distance_diff:>7.2f}% distance, {duration_diff:>6.2f}% time")
            print(f"    Status:      {status}")

        print("\n" + "="*80)
        print(f"RESULTS: {success_count} passed, {failure_count} failed")
        print("="*80)

        return results

    def generate_report(self, results: List[RouteComparison], output_file: str):
        """Generate comparison report"""
        if not results:
            print("No results to report!")
            return

        # Calculate statistics
        valid_results = [r for r in results if r.status != "FAILED"]

        if not valid_results:
            print("All tests failed!")
            avg_distance_diff = 0
            avg_duration_diff = 0
            max_distance_diff = 0
            max_duration_diff = 0
        else:
            avg_distance_diff = sum(r.distance_diff_pct for r in valid_results) / len(valid_results)
            avg_duration_diff = sum(r.duration_diff_pct for r in valid_results) / len(valid_results)
            max_distance_diff = max(r.distance_diff_pct for r in valid_results)
            max_duration_diff = max(r.duration_diff_pct for r in valid_results)

        pass_count = sum(1 for r in results if r.status == "✅ PASS")
        warn_count = sum(1 for r in results if r.status == "⚠️  WARN")
        fail_count = sum(1 for r in results if r.status == "❌ FAIL")

        # Determine overall result
        if avg_distance_diff <= 5 and avg_duration_diff <= 10:
            overall = "✅ PASS - Valhalla is production-ready!"
            recommendation = "Proceed with migration plan (Spring Boot wrapper)"
        elif avg_distance_diff <= 10 and avg_duration_diff <= 15:
            overall = "⚠️  CONDITIONAL PASS - Needs tuning"
            recommendation = "Tune profiles before full migration"
        else:
            overall = "❌ FAIL - Not ready for production"
            recommendation = "Investigate issues before proceeding"

        # Generate markdown report
        report = f"""# GraphHopper vs Valhalla Comparison Report

**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Overall Result

{overall}

**Recommendation**: {recommendation}

---

## Summary Statistics

| Metric | Value |
|--------|-------|
| Total Routes Tested | {len(results)} |
| Passed (✅) | {pass_count} |
| Warnings (⚠️) | {warn_count} |
| Failed (❌) | {fail_count} |
| **Average Distance Difference** | **{avg_distance_diff:.2f}%** |
| **Average Duration Difference** | **{avg_duration_diff:.2f}%** |
| Max Distance Difference | {max_distance_diff:.2f}% |
| Max Duration Difference | {max_duration_diff:.2f}% |

## Pass/Fail Criteria

| Criterion | Target | Actual | Status |
|-----------|--------|--------|--------|
| Distance Accuracy | <5% avg | {avg_distance_diff:.2f}% | {'✅ PASS' if avg_distance_diff < 5 else '❌ FAIL'} |
| Duration Accuracy | <10% avg | {avg_duration_diff:.2f}% | {'✅ PASS' if avg_duration_diff < 10 else '❌ FAIL'} |

---

## Detailed Results

| # | Route | Distance Diff | Duration Diff | Status |
|---|-------|---------------|---------------|--------|
"""

        for i, r in enumerate(results, 1):
            report += f"| {i} | {r.name} | {r.distance_diff_pct:.2f}% | {r.duration_diff_pct:.2f}% | {r.status} |\n"

        report += """
---

## Route Details

"""

        for i, r in enumerate(results, 1):
            report += f"""
### {i}. {r.name}

- **Start**: ({r.start_lat:.4f}, {r.start_lon:.4f})
- **End**: ({r.end_lat:.4f}, {r.end_lon:.4f})
- **GraphHopper**: {r.gh_distance:.2f}km, {r.gh_duration/60:.1f}min
- **Valhalla**: {r.vh_distance:.2f}km, {r.vh_duration/60:.1f}min
- **Difference**: {r.distance_diff_pct:.2f}% distance, {r.duration_diff_pct:.2f}% time
- **Status**: {r.status}

"""

        report += f"""
---

## Next Steps

"""

        if avg_distance_diff <= 5 and avg_duration_diff <= 10:
            report += """
### ✅ Ready to Proceed!

1. **Day 3-5**: Build Spring Boot wrapper
2. **Week 2**: Set up PostgreSQL database
3. **Week 3-4**: Implement toll integration
4. **Month 2**: Start shadow testing in production

**Confidence Level**: HIGH - Valhalla matches GraphHopper accuracy
"""
        elif avg_distance_diff <= 10 and avg_duration_diff <= 15:
            report += """
### ⚠️ Tuning Required

1. **Week 1**: Analyze problem routes
2. **Week 1-2**: Adjust Valhalla costing options
3. **Week 2**: Re-test and compare
4. **Then**: Re-evaluate Go/No-Go

**Issues to Address**:
- Routes with >10% distance difference
- Routes with >15% duration difference
- Investigate root causes

**Confidence Level**: MEDIUM - Can be fixed with tuning
"""
        else:
            report += """
### ❌ Major Issues Found

1. **Week 1**: Root cause analysis
2. **Week 2**: Evaluate alternatives:
   - Stay with GraphHopper
   - Hybrid approach (GraphHopper primary, Valhalla secondary)
   - Different routing engine
3. **Week 3**: Make strategic decision

**Critical Issues**:
- Average distance difference >10%
- Average duration difference >15%
- May indicate fundamental compatibility issues

**Confidence Level**: LOW - Significant work needed
"""

        report += """
---

## Technical Details

**GraphHopper Endpoint**: `POST /v1/routes`
**Valhalla Endpoint**: `POST /route`

**Test Configuration**:
- Profile: auto (car)
- Units: kilometers
- Timeout: 30 seconds
- Region: Singapore
"""

        # Save report
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(report)

        print(f"\n📊 Report saved to: {output_file}")

        # Also save JSON
        json_file = output_file.replace('.md', '.json')
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump([asdict(r) for r in results], f, indent=2)
        print(f"📊 JSON saved to: {json_file}")

        # Print summary to console
        print("\n" + "="*80)
        print("SUMMARY")
        print("="*80)
        print(f"Overall: {overall}")
        print(f"Average Distance Difference: {avg_distance_diff:.2f}%")
        print(f"Average Duration Difference: {avg_duration_diff:.2f}%")
        print(f"Recommendation: {recommendation}")
        print("="*80)


# Singapore test cases
SINGAPORE_TEST_CASES = [
    {
        "name": "Marina Bay to Changi Airport",
        "start": (1.2897, 103.8501),
        "end": (1.3644, 103.9915)
    },
    {
        "name": "Orchard to Jurong East",
        "start": (1.3048, 103.8318),
        "end": (1.3329, 103.7436)
    },
    {
        "name": "CBD Short Route",
        "start": (1.2800, 103.8500),
        "end": (1.2850, 103.8550)
    },
    {
        "name": "Woodlands to Tanjong Pagar",
        "start": (1.4382, 103.7891),
        "end": (1.2644, 103.8226)
    },
    {
        "name": "East Coast to West Coast",
        "start": (1.3057, 103.9062),
        "end": (1.3035, 103.7649)
    },
    {
        "name": "Sentosa Gateway to Resorts World",
        "start": (1.2494, 103.8303),
        "end": (1.2554, 103.8197)
    },
    {
        "name": "Central to Airport via ECP",
        "start": (1.3000, 103.8500),
        "end": (1.3550, 103.9900)
    },
    {
        "name": "Yishun to Tampines",
        "start": (1.4304, 103.8354),
        "end": (1.3496, 103.9568)
    },
    {
        "name": "Bukit Timah to Marina Bay",
        "start": (1.3294, 103.8078),
        "end": (1.2820, 103.8607)
    },
    {
        "name": "Cross-Island (West to East)",
        "start": (1.3000, 103.7500),
        "end": (1.3700, 104.0000)
    }
]


def main():
    # Check if services are available
    gh_url = "http://localhost:8080/v1/routes"
    vh_url = "http://localhost:8802/route"

    print("GraphHopper vs Valhalla Route Comparison")
    print("="*80)
    print(f"GraphHopper: {gh_url}")
    print(f"Valhalla:    {vh_url}")

    # Test connectivity
    print("\nTesting connectivity...")
    try:
        requests.get("http://localhost:8080", timeout=5)
        print("✅ GraphHopper service is reachable")
    except:
        print("❌ GraphHopper service is NOT reachable at localhost:8080")
        print("   Please start tada-routing-service")
        return

    try:
        requests.get("http://localhost:8802/status", timeout=5)
        print("✅ Valhalla service is reachable")
    except:
        print("❌ Valhalla service is NOT reachable at localhost:8802")
        print("   Please start: docker-compose up -d")
        return

    # Initialize comparer
    comparer = RoutingComparer(gh_url, vh_url)

    # Run comparison
    results = comparer.compare_routes(SINGAPORE_TEST_CASES)

    # Generate report
    output_file = 'logs/comparison_report.md'
    comparer.generate_report(results, output_file)

    print(f"\n✅ Comparison complete! Check {output_file} for full report.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
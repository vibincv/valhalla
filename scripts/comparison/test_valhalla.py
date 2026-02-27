#!/usr/bin/env python3
"""
Valhalla Performance and Accuracy Test
Tests against known route benchmarks
"""

import requests
import time
from typing import List, Dict, Tuple
from dataclasses import dataclass
from datetime import datetime

@dataclass
class RouteTest:
    name: str
    start: Tuple[float, float]
    end: Tuple[float, float]
    expected_distance_km: float  # Approximate expected distance
    expected_duration_min: float  # Approximate expected duration
    tolerance_pct: float = 20.0  # 20% tolerance

class ValhallaTest:
    def __init__(self, base_url: str = "http://localhost:8802"):
        self.base_url = base_url

    def test_route(self, test: RouteTest) -> Dict:
        """Test a single route"""
        payload = {
            "locations": [
                {"lat": test.start[0], "lon": test.start[1]},
                {"lat": test.end[0], "lon": test.end[1]}
            ],
            "costing": "auto",
            "directions_options": {"units": "kilometers"}
        }

        try:
            start_time = time.time()
            response = requests.post(f"{self.base_url}/route", json=payload, timeout=10)
            response_time = (time.time() - start_time) * 1000  # ms

            response.raise_for_status()
            data = response.json()

            summary = data['trip']['summary']
            distance = summary['length']
            duration = summary['time'] / 60  # Convert to minutes

            # Calculate differences from expected
            distance_diff = abs(distance - test.expected_distance_km) / test.expected_distance_km * 100
            duration_diff = abs(duration - test.expected_duration_min) / test.expected_duration_min * 100

            # Determine if within tolerance
            distance_ok = distance_diff <= test.tolerance_pct
            duration_ok = duration_diff <= test.tolerance_pct
            response_ok = response_time < 1000  # <1 second

            status = "[OK] PASS" if (distance_ok and duration_ok and response_ok) else "[WARN] WARN"

            return {
                'success': True,
                'distance': distance,
                'duration': duration,
                'response_time': response_time,
                'distance_diff': distance_diff,
                'duration_diff': duration_diff,
                'distance_ok': distance_ok,
                'duration_ok': duration_ok,
                'response_ok': response_ok,
                'status': status
            }

        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'status': "[FAIL] FAIL"
            }

    def run_tests(self, tests: List[RouteTest]):
        """Run all tests"""
        print("\n" + "="*80)
        print("VALHALLA PERFORMANCE TEST")
        print("="*80)
        print(f"Endpoint: {self.base_url}")
        print(f"Tests: {len(tests)}")

        results = []
        pass_count = 0
        warn_count = 0
        fail_count = 0

        for i, test in enumerate(tests, 1):
            print(f"\n[{i}/{len(tests)}] {test.name}")
            print(f"    From: ({test.start[0]:.4f}, {test.start[1]:.4f})")
            print(f"    To:   ({test.end[0]:.4f}, {test.end[1]:.4f})")
            print(f"    Expected: {test.expected_distance_km:.1f}km, {test.expected_duration_min:.1f}min")

            result = self.test_route(test)
            results.append({'test': test, 'result': result})

            if not result['success']:
                print(f"    [FAIL] FAILED: {result['error']}")
                fail_count += 1
                continue

            print(f"    Actual:   {result['distance']:.2f}km, {result['duration']:.1f}min")
            print(f"    Difference: {result['distance_diff']:.1f}% distance, {result['duration_diff']:.1f}% time")
            print(f"    Response Time: {result['response_time']:.0f}ms")
            print(f"    Status: {result['status']}")

            if result['status'] == "[OK] PASS":
                pass_count += 1
            elif result['status'] == "[WARN] WARN":
                warn_count += 1
            else:
                fail_count += 1

        print("\n" + "="*80)
        print(f"RESULTS: {pass_count} passed, {warn_count} warnings, {fail_count} failed")
        print("="*80)

        self.generate_report(results)

    def generate_report(self, results: List[Dict]):
        """Generate test report"""
        valid_results = [r for r in results if r['result']['success']]

        if not valid_results:
            print("\n[FAIL] All tests failed!")
            return

        avg_response_time = sum(r['result']['response_time'] for r in valid_results) / len(valid_results)
        max_response_time = max(r['result']['response_time'] for r in valid_results)
        avg_distance_diff = sum(r['result']['distance_diff'] for r in valid_results) / len(valid_results)
        avg_duration_diff = sum(r['result']['duration_diff'] for r in valid_results) / len(valid_results)

        pass_count = sum(1 for r in results if r['result'].get('status') == "[OK] PASS")
        warn_count = sum(1 for r in results if r['result'].get('status') == "[WARN] WARN")
        fail_count = sum(1 for r in results if r['result'].get('status') == "[FAIL] FAIL")

        # Overall assessment
        if pass_count >= len(results) * 0.9 and avg_response_time < 500:
            overall = "[OK] EXCELLENT - Production Ready"
            recommendation = "Proceed with Day 3-5: Build Spring Boot wrapper"
        elif pass_count >= len(results) * 0.7:
            overall = "[WARN] GOOD - Minor issues"
            recommendation = "Investigate warnings, then proceed"
        else:
            overall = "[FAIL] NEEDS WORK"
            recommendation = "Fix failing tests before proceeding"

        print("\n" + "="*80)
        print("PERFORMANCE SUMMARY")
        print("="*80)
        print(f"Overall Assessment: {overall}")
        print(f"Tests Passed: {pass_count}/{len(results)} ({pass_count/len(results)*100:.0f}%)")
        print(f"Average Response Time: {avg_response_time:.0f}ms")
        print(f"Max Response Time: {max_response_time:.0f}ms")
        print(f"Average Distance Accuracy: {100-avg_distance_diff:.1f}%")
        print(f"Average Duration Accuracy: {100-avg_duration_diff:.1f}%")
        print(f"\nRecommendation: {recommendation}")
        print("="*80)

        # Save detailed report
        report_file = 'logs/valhalla_test_report.md'
        with open(report_file, 'w') as f:
            f.write(f"""# Valhalla Performance Test Report

**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Overall Result

{overall}

**Recommendation**: {recommendation}

## Performance Metrics

| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| Tests Passed | {pass_count}/{len(results)} ({pass_count/len(results)*100:.0f}%) | >90% | {'[OK]' if pass_count >= len(results) * 0.9 else '[WARN]'} |
| Avg Response Time | {avg_response_time:.0f}ms | <500ms | {'[OK]' if avg_response_time < 500 else '[WARN]'} |
| Max Response Time | {max_response_time:.0f}ms | <1000ms | {'[OK]' if max_response_time < 1000 else '[WARN]'} |
| Distance Accuracy | {100-avg_distance_diff:.1f}% | >90% | {'[OK]' if avg_distance_diff < 10 else '[WARN]'} |
| Duration Accuracy | {100-avg_duration_diff:.1f}% | >85% | {'[OK]' if avg_duration_diff < 15 else '[WARN]'} |

## Detailed Results

""")

            for i, r in enumerate(results, 1):
                test = r['test']
                result = r['result']

                if result['success']:
                    f.write(f"""
### {i}. {test.name} - {result['status']}

- **Route**: ({test.start[0]:.4f}, {test.start[1]:.4f}) → ({test.end[0]:.4f}, {test.end[1]:.4f})
- **Expected**: {test.expected_distance_km:.1f}km, {test.expected_duration_min:.1f}min
- **Actual**: {result['distance']:.2f}km, {result['duration']:.1f}min
- **Accuracy**: Distance {100-result['distance_diff']:.1f}%, Duration {100-result['duration_diff']:.1f}%
- **Response Time**: {result['response_time']:.0f}ms
""")
                else:
                    f.write(f"""
### {i}. {test.name} - {result['status']}

- **Route**: ({test.start[0]:.4f}, {test.start[1]:.4f}) → ({test.end[0]:.4f}, {test.end[1]:.4f})
- **Error**: {result['error']}
""")

            f.write(f"""
## Next Steps

""")

            if pass_count >= len(results) * 0.9:
                f.write("""
[OK] **Valhalla is performing well! Proceed with:**

1. **Day 3-5**: Create Spring Boot wrapper service
2. **Week 2**: Set up PostgreSQL database
3. **Week 3-4**: Implement toll integration
4. **Month 2**: Start comparing with GraphHopper in production

**Confidence**: HIGH - Valhalla meets performance targets
""")
            else:
                f.write("""
[WARN] **Issues found. Next steps:**

1. Investigate failing/warning tests
2. Check route configurations
3. Review costing options
4. Re-test after adjustments

**Confidence**: MEDIUM - Needs tuning
""")

        print(f"\n📊 Detailed report saved to: {report_file}")


# Define test cases with known expectations for Singapore routes
TEST_CASES = [
    RouteTest(
        name="Marina Bay to Changi Airport",
        start=(1.2897, 103.8501),
        end=(1.3644, 103.9915),
        expected_distance_km=20.5,
        expected_duration_min=18.0
    ),
    RouteTest(
        name="Orchard to Jurong East",
        start=(1.3048, 103.8318),
        end=(1.3329, 103.7436),
        expected_distance_km=17.5,
        expected_duration_min=20.0
    ),
    RouteTest(
        name="CBD Short Route",
        start=(1.2800, 103.8500),
        end=(1.2850, 103.8550),
        expected_distance_km=1.0,
        expected_duration_min=3.0
    ),
    RouteTest(
        name="Woodlands to CBD",
        start=(1.4382, 103.7891),
        end=(1.2897, 103.8501),
        expected_distance_km=22.0,
        expected_duration_min=25.0
    ),
    RouteTest(
        name="East Coast Park to West Coast",
        start=(1.3057, 103.9062),
        end=(1.3035, 103.7649),
        expected_distance_km=18.0,
        expected_duration_min=22.0
    ),
    RouteTest(
        name="Sentosa Internal",
        start=(1.2494, 103.8303),
        end=(1.2554, 103.8197),
        expected_distance_km=1.5,
        expected_duration_min=5.0
    ),
    RouteTest(
        name="Yishun to Tampines",
        start=(1.4304, 103.8354),
        end=(1.3496, 103.9568),
        expected_distance_km=19.0,
        expected_duration_min=23.0
    ),
    RouteTest(
        name="Bukit Timah to Marina Bay",
        start=(1.3294, 103.8078),
        end=(1.2820, 103.8607),
        expected_distance_km=10.0,
        expected_duration_min=15.0
    ),
]


if __name__ == "__main__":
    # Check Valhalla connectivity
    try:
        response = requests.get("http://localhost:8802/status", timeout=5)
        print("[OK] Valhalla service is reachable")
    except:
        print("[FAIL] Valhalla service is NOT reachable at localhost:8802")
        print("   Please start: docker-compose up -d")
        exit(1)

    # Run tests
    tester = ValhallaTest()
    tester.run_tests(TEST_CASES)

    print("\n[OK] Testing complete! Check logs/valhalla_test_report.md for full report.\n")

#!/usr/bin/env python3
"""
Master Test Runner for Valhalla Traffic System
Runs all test suites and provides consolidated report

Usage:
    python run_all_tests.py              # Run all tests
    python run_all_tests.py --quick      # Quick test only
    python run_all_tests.py --full       # Comprehensive test only
    python run_all_tests.py --verbose    # Detailed output
"""

import subprocess
import sys
import time
from datetime import datetime
import argparse

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

def print_header(text):
    """Print section header"""
    print(f"\n{Colors.CYAN}{Colors.BOLD}{'='*80}{Colors.RESET}")
    print(f"{Colors.CYAN}{Colors.BOLD}{text:^80}{Colors.RESET}")
    print(f"{Colors.CYAN}{Colors.BOLD}{'='*80}{Colors.RESET}\n")

def run_test(script_name, description):
    """Run a test script and return results"""
    print(f"\n{Colors.BLUE}{Colors.BOLD}Running: {description}{Colors.RESET}")
    print(f"{Colors.BLUE}Script: {script_name}{Colors.RESET}\n")

    start_time = time.time()

    try:
        result = subprocess.run(
            [sys.executable, script_name],
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )

        elapsed = time.time() - start_time

        return {
            'name': description,
            'script': script_name,
            'success': result.returncode == 0,
            'elapsed': elapsed,
            'stdout': result.stdout,
            'stderr': result.stderr,
            'returncode': result.returncode
        }

    except subprocess.TimeoutExpired:
        elapsed = time.time() - start_time
        return {
            'name': description,
            'script': script_name,
            'success': False,
            'elapsed': elapsed,
            'stdout': '',
            'stderr': 'Test timeout after 5 minutes',
            'returncode': -1
        }
    except Exception as e:
        elapsed = time.time() - start_time
        return {
            'name': description,
            'script': script_name,
            'success': False,
            'elapsed': elapsed,
            'stdout': '',
            'stderr': str(e),
            'returncode': -1
        }

def print_test_result(result, verbose=False):
    """Print test result"""
    status = f"{Colors.GREEN}PASS{Colors.RESET}" if result['success'] else f"{Colors.RED}FAIL{Colors.RESET}"

    print(f"{Colors.BOLD}{result['name']:<40}{Colors.RESET} [{status}] ({result['elapsed']:.1f}s)")

    if verbose or not result['success']:
        if result['stdout']:
            print(f"\n{Colors.BLUE}Output:{Colors.RESET}")
            print(result['stdout'])

        if result['stderr']:
            print(f"\n{Colors.RED}Errors:{Colors.RESET}")
            print(result['stderr'])

        print()

def main():
    """Main test runner"""
    parser = argparse.ArgumentParser(description='Run Valhalla test suites')
    parser.add_argument('--quick', action='store_true', help='Run quick test only')
    parser.add_argument('--full', action='store_true', help='Run comprehensive test only')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')

    args = parser.parse_args()

    # Print header
    print(f"{Colors.BOLD}{Colors.CYAN}")
    print("""
    ============================================================================

            VALHALLA TRAFFIC SYSTEM - MASTER TEST RUNNER

            Running all test suites and generating consolidated report

    ============================================================================
    """)
    print(Colors.RESET)

    start_time = datetime.now()
    print(f"{Colors.BLUE}Started at: {start_time.strftime('%Y-%m-%d %H:%M:%S')}{Colors.RESET}\n")

    # Define test suites
    test_suites = []

    if args.quick or not (args.quick or args.full):
        test_suites.append({
            'script': 'quick_test.py',
            'description': 'Quick Health Check (30s)'
        })

    if args.full or not (args.quick or args.full):
        test_suites.append({
            'script': 'test_all_services.py',
            'description': 'Comprehensive Test Suite (2-3 min)'
        })

    # Run all tests
    results = []

    for suite in test_suites:
        result = run_test(suite['script'], suite['description'])
        results.append(result)
        print_test_result(result, verbose=args.verbose)

    # Print summary
    print_header("TEST SUMMARY")

    total_tests = len(results)
    passed_tests = sum(1 for r in results if r['success'])
    failed_tests = total_tests - passed_tests
    total_time = sum(r['elapsed'] for r in results)

    print(f"{Colors.BOLD}Test Suites Run:{Colors.RESET} {total_tests}")
    print(f"{Colors.GREEN}Passed:{Colors.RESET} {passed_tests}/{total_tests}")
    print(f"{Colors.RED}Failed:{Colors.RESET} {failed_tests}/{total_tests}")
    print(f"{Colors.BLUE}Total Time:{Colors.RESET} {total_time:.1f}s ({total_time/60:.1f} min)")

    end_time = datetime.now()
    print(f"\n{Colors.BLUE}Finished at: {end_time.strftime('%Y-%m-%d %H:%M:%S')}{Colors.RESET}")
    print(f"{Colors.BLUE}Duration: {(end_time - start_time).total_seconds():.1f}s{Colors.RESET}")

    # Final status
    print(f"\n{Colors.BOLD}Overall Status:{Colors.RESET} ", end="")
    if failed_tests == 0:
        print(f"{Colors.GREEN}ALL TESTS PASSED!{Colors.RESET}")
        exit_code = 0
    else:
        print(f"{Colors.RED}SOME TESTS FAILED{Colors.RESET}")
        print(f"\n{Colors.YELLOW}Failed test suites:{Colors.RESET}")
        for result in results:
            if not result['success']:
                print(f"  - {result['name']}")
        exit_code = 1

    print()
    sys.exit(exit_code)

if __name__ == "__main__":
    main()
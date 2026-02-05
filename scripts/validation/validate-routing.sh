#!/bin/bash
#
# Valhalla Routing Validation Script
# Tests routing functionality with real Singapore routes
#
# Usage: ./validate-routing.sh [--url URL] [--report]
#

set -e

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

# Configuration
VALHALLA_URL="http://localhost:8002"
GENERATE_REPORT=false
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPORT_DIR="${SCRIPT_DIR}/../../logs/validation"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --url)
            VALHALLA_URL="$2"
            shift 2
            ;;
        --report)
            GENERATE_REPORT=true
            shift
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

mkdir -p "${REPORT_DIR}"

TOTAL_TESTS=0
PASSED_TESTS=0
FAILED_TESTS=0
REPORT_FILE="${REPORT_DIR}/validation-$(date +%Y%m%d-%H%M%S).txt"

print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

print_info() {
    echo -e "${YELLOW}[i]${NC} $1"
}

log_test() {
    if [[ "${GENERATE_REPORT}" == true ]]; then
        echo "$1" >> "${REPORT_FILE}"
    fi
}

echo -e "${CYAN}========================================${NC}"
echo -e "${CYAN}Valhalla Routing Validation Suite${NC}"
echo -e "${CYAN}========================================${NC}"
echo ""

# Test service status
test_service_status() {
    print_info "Testing service status..."
    TOTAL_TESTS=$((TOTAL_TESTS + 1))

    RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" "${VALHALLA_URL}/status")

    if [[ "${RESPONSE}" == "200" ]]; then
        print_status "Service is running"
        PASSED_TESTS=$((PASSED_TESTS + 1))
        log_test "[PASS] Service Status Check"
        return 0
    else
        print_error "Service not responding (HTTP ${RESPONSE})"
        FAILED_TESTS=$((FAILED_TESTS + 1))
        log_test "[FAIL] Service Status Check - HTTP ${RESPONSE}"
        return 1
    fi
}

# Test route calculation
test_route() {
    local test_name="$1"
    local start_lat="$2"
    local start_lon="$3"
    local end_lat="$4"
    local end_lon="$5"
    local costing="$6"
    local expected_min_dist="$7"
    local expected_max_dist="$8"

    TOTAL_TESTS=$((TOTAL_TESTS + 1))
    print_info "Testing: ${test_name} (${costing})"

    local payload=$(cat <<EOF
{
  "locations": [
    {"lat": ${start_lat}, "lon": ${start_lon}},
    {"lat": ${end_lat}, "lon": ${end_lon}}
  ],
  "costing": "${costing}",
  "directions_options": {
    "units": "kilometers"
  }
}
EOF
)

    local response=$(curl -s -X POST \
        -H "Content-Type: application/json" \
        -d "${payload}" \
        "${VALHALLA_URL}/route")

    if echo "${response}" | jq -e '.trip.summary.length' > /dev/null 2>&1; then
        local distance=$(echo "${response}" | jq -r '.trip.summary.length')
        local time=$(echo "${response}" | jq -r '.trip.summary.time')
        local time_min=$(echo "scale=1; ${time} / 60" | bc)

        # Validate distance is in expected range
        if (( $(echo "${distance} >= ${expected_min_dist}" | bc -l) )) && \
           (( $(echo "${distance} <= ${expected_max_dist}" | bc -l) )); then
            print_status "${test_name}: ${distance} km, ${time_min} min"
            PASSED_TESTS=$((PASSED_TESTS + 1))
            log_test "[PASS] ${test_name} - Distance: ${distance} km, Time: ${time_min} min"
            return 0
        else
            print_error "${test_name}: Distance ${distance} km out of expected range [${expected_min_dist}, ${expected_max_dist}]"
            FAILED_TESTS=$((FAILED_TESTS + 1))
            log_test "[FAIL] ${test_name} - Distance out of range: ${distance} km"
            return 1
        fi
    else
        local error=$(echo "${response}" | jq -r '.error // "Unknown error"')
        print_error "${test_name}: ${error}"
        FAILED_TESTS=$((FAILED_TESTS + 1))
        log_test "[FAIL] ${test_name} - ${error}"
        return 1
    fi
}

# Run tests
echo "Starting validation tests..."
echo ""

# Test 1: Service Status
test_service_status

echo ""

# Test 2: Marina Bay to Changi Airport (Car)
test_route \
    "Marina Bay to Changi Airport" \
    1.2897 103.8501 \
    1.3644 103.9915 \
    "auto" \
    15.0 30.0

# Test 3: Orchard Road to Sentosa (Car)
test_route \
    "Orchard to Sentosa" \
    1.3048 103.8318 \
    1.2494 103.8303 \
    "auto" \
    8.0 15.0

# Test 4: CBD to Jurong East (Car)
test_route \
    "CBD to Jurong East" \
    1.2809 103.8509 \
    1.3329 103.7436 \
    "auto" \
    18.0 28.0

# Test 5: Woodlands to Tampines (Car)
test_route \
    "Woodlands to Tampines" \
    1.4382 103.7891 \
    1.3496 103.9568 \
    "auto" \
    25.0 35.0

# Test 6: Short route - City Hall to Marina Bay (Bicycle)
test_route \
    "City Hall to Marina Bay (Bike)" \
    1.2930 103.8520 \
    1.2806 103.8636 \
    "bicycle" \
    1.5 4.0

# Test 7: Short route - Raffles Place to Clarke Quay (Pedestrian)
test_route \
    "Raffles Place to Clarke Quay (Walk)" \
    1.2838 103.8510 \
    1.2906 103.8467 \
    "pedestrian" \
    0.8 2.0

# Test 8: Cross-island route (Tuas to Changi)
test_route \
    "Tuas to Changi (Cross-island)" \
    1.3185 103.6499 \
    1.3644 103.9915 \
    "auto" \
    35.0 50.0

echo ""
echo -e "${CYAN}========================================${NC}"
echo -e "${CYAN}Validation Results${NC}"
echo -e "${CYAN}========================================${NC}"
echo ""
echo "Total Tests:  ${TOTAL_TESTS}"
echo -e "${GREEN}Passed:       ${PASSED_TESTS}${NC}"
echo -e "${RED}Failed:       ${FAILED_TESTS}${NC}"

if [[ ${FAILED_TESTS} -eq 0 ]]; then
    echo ""
    print_status "All validation tests passed!"
    EXIT_CODE=0
else
    echo ""
    print_error "Some tests failed. Please check the logs."
    EXIT_CODE=1
fi

if [[ "${GENERATE_REPORT}" == true ]]; then
    echo ""
    print_info "Detailed report saved to: ${REPORT_FILE}"
fi

exit ${EXIT_CODE}

#!/bin/bash
#
# Valhalla Performance Benchmark Suite
# Measures routing performance across different scenarios
#
# Usage: ./run-benchmarks.sh [--url URL] [--iterations N]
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
ITERATIONS=10
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPORT_DIR="${SCRIPT_DIR}/../../logs/benchmark"
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
REPORT_FILE="${REPORT_DIR}/benchmark-${TIMESTAMP}.txt"
CSV_FILE="${REPORT_DIR}/benchmark-${TIMESTAMP}.csv"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --url)
            VALHALLA_URL="$2"
            shift 2
            ;;
        --iterations)
            ITERATIONS="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

mkdir -p "${REPORT_DIR}"

print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_info() {
    echo -e "${YELLOW}[i]${NC} $1"
}

log_result() {
    echo "$1" | tee -a "${REPORT_FILE}"
}

echo -e "${CYAN}==========================================${NC}"
echo -e "${CYAN}Valhalla Performance Benchmark Suite${NC}"
echo -e "${CYAN}==========================================${NC}"
echo ""

# Initialize CSV file
echo "Scenario,Distance_km,Iterations,Mean_ms,P50_ms,P95_ms,P99_ms,Min_ms,Max_ms" > "${CSV_FILE}"

# Start report
{
    echo "Valhalla Performance Benchmark Report"
    echo "======================================"
    echo "Timestamp: $(date)"
    echo "URL: ${VALHALLA_URL}"
    echo "Iterations per test: ${ITERATIONS}"
    echo ""
} | tee "${REPORT_FILE}"

# Benchmark a single route
benchmark_route() {
    local scenario="$1"
    local start_lat="$2"
    local start_lon="$3"
    local end_lat="$4"
    local end_lon="$5"
    local costing="$6"

    print_info "Benchmarking: ${scenario}"

    local payload=$(cat <<EOF
{
  "locations": [
    {"lat": ${start_lat}, "lon": ${start_lon}},
    {"lat": ${end_lat}, "lon": ${end_lon}}
  ],
  "costing": "${costing}"
}
EOF
)

    # Array to store response times
    declare -a times
    local total_time=0
    local distance=0

    # Run iterations
    for i in $(seq 1 ${ITERATIONS}); do
        # Measure time in milliseconds
        local start=$(date +%s%3N)

        local response=$(curl -s -X POST \
            -H "Content-Type: application/json" \
            -d "${payload}" \
            "${VALHALLA_URL}/route")

        local end=$(date +%s%3N)
        local elapsed=$((end - start))

        times+=($elapsed)
        total_time=$((total_time + elapsed))

        # Get distance from first response
        if [[ $i -eq 1 ]]; then
            distance=$(echo "${response}" | jq -r '.trip.summary.length // 0')
        fi

        # Progress indicator
        if [[ $((i % 5)) -eq 0 ]]; then
            echo -n "."
        fi
    done
    echo ""

    # Sort times for percentile calculation
    IFS=$'\n' sorted_times=($(sort -n <<<"${times[*]}"))
    unset IFS

    # Calculate statistics
    local mean=$((total_time / ITERATIONS))
    local min=${sorted_times[0]}
    local max=${sorted_times[-1]}

    # Calculate percentiles
    local p50_idx=$(((ITERATIONS * 50) / 100))
    local p95_idx=$(((ITERATIONS * 95) / 100))
    local p99_idx=$(((ITERATIONS * 99) / 100))

    local p50=${sorted_times[$p50_idx]}
    local p95=${sorted_times[$p95_idx]}
    local p99=${sorted_times[$p99_idx]}

    # Display results
    {
        echo "  Distance:   ${distance} km"
        echo "  Mean:       ${mean} ms"
        echo "  P50:        ${p50} ms"
        echo "  P95:        ${p95} ms"
        echo "  P99:        ${p99} ms"
        echo "  Min:        ${min} ms"
        echo "  Max:        ${max} ms"
        echo ""
    } | tee -a "${REPORT_FILE}"

    # Write to CSV
    echo "${scenario},${distance},${ITERATIONS},${mean},${p50},${p95},${p99},${min},${max}" >> "${CSV_FILE}"
}

# Benchmark scenarios
log_result "1. Short Distance Routes (<10km)"
log_result "=================================="
benchmark_route \
    "City Hall to Marina Bay" \
    1.2930 103.8520 \
    1.2806 103.8636 \
    "auto"

benchmark_route \
    "Orchard to Raffles Place" \
    1.3048 103.8318 \
    1.2838 103.8510 \
    "auto"

log_result "2. Medium Distance Routes (10-25km)"
log_result "===================================="
benchmark_route \
    "CBD to Changi Airport" \
    1.2809 103.8509 \
    1.3644 103.9915 \
    "auto"

benchmark_route \
    "Marina Bay to Jurong East" \
    1.2806 103.8636 \
    1.3329 103.7436 \
    "auto"

log_result "3. Long Distance Routes (>25km)"
log_result "================================"
benchmark_route \
    "Woodlands to Changi" \
    1.4382 103.7891 \
    1.3644 103.9915 \
    "auto"

benchmark_route \
    "Tuas to Pasir Ris" \
    1.3185 103.6499 \
    1.3740 103.9490 \
    "auto"

log_result "4. Alternative Costing Models"
log_result "=============================="
benchmark_route \
    "CBD to Airport (Bicycle)" \
    1.2809 103.8509 \
    1.3644 103.9915 \
    "bicycle"

benchmark_route \
    "Orchard to Marina Bay (Pedestrian)" \
    1.3048 103.8318 \
    1.2806 103.8636 \
    "pedestrian"

# Summary
echo -e "${CYAN}==========================================${NC}"
echo -e "${CYAN}Benchmark Summary${NC}"
echo -e "${CYAN}==========================================${NC}"
echo ""

{
    echo "Benchmark completed successfully"
    echo ""
    echo "Performance Targets (Singapore):"
    echo "  Short routes (<10km):   < 100ms P95"
    echo "  Medium routes (10-25km): < 300ms P95"
    echo "  Long routes (>25km):    < 500ms P95"
    echo ""
    echo "Files generated:"
    echo "  Report: ${REPORT_FILE}"
    echo "  CSV:    ${CSV_FILE}"
    echo ""
    echo "To analyze results:"
    echo "  cat ${REPORT_FILE}"
    echo "  python scripts/benchmark/analyze-results.py ${CSV_FILE}"
} | tee -a "${REPORT_FILE}"

print_status "Benchmark complete"

#!/bin/bash
#
# Start Valhalla Routing Service
# Runs the HTTP API service with the built tiles
#
# Usage: ./run-valhalla-service.sh [options]
#   --port PORT    : Service port (default: 8002)
#   --config FILE  : Config file path
#   --background   : Run in background
#

set -e

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

# Default configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
CONFIG_FILE="${PROJECT_DIR}/config/valhalla.json"
DATA_DIR="${PROJECT_DIR}/data"
TILE_DIR="${DATA_DIR}/tiles"
PORT=8802
BACKGROUND=false

print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

print_info() {
    echo -e "${YELLOW}[i]${NC} $1"
}

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --port)
            PORT="$2"
            shift 2
            ;;
        --config)
            CONFIG_FILE="$2"
            shift 2
            ;;
        --background)
            BACKGROUND=true
            shift
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo -e "${CYAN}====================================${NC}"
echo -e "${CYAN}Starting Valhalla Service${NC}"
echo -e "${CYAN}====================================${NC}"

# Verify tiles exist
if [[ ! -d "${TILE_DIR}" ]] || [[ -z "$(ls -A ${TILE_DIR} 2>/dev/null)" ]]; then
    print_error "Tiles not found in ${TILE_DIR}"
    echo "Please build tiles first:"
    echo "  ./scripts/data/build-tiles.sh"
    exit 1
fi

TILE_COUNT=$(find "${TILE_DIR}" -name "*.gph" 2>/dev/null | wc -l)
print_status "Found ${TILE_COUNT} tile files"

# Verify config exists
if [[ ! -f "${CONFIG_FILE}" ]]; then
    print_error "Config file not found: ${CONFIG_FILE}"
    exit 1
fi

# Update config for native paths
TEMP_CONFIG="${DATA_DIR}/valhalla-runtime.json"
cp "${CONFIG_FILE}" "${TEMP_CONFIG}"
sed -i "s|/custom_files|${DATA_DIR}|g" "${TEMP_CONFIG}"
sed -i "s|/custom_files/valhalla_tiles|${TILE_DIR}|g" "${TEMP_CONFIG}"

# Update port if specified
if [[ ${PORT} -ne 8002 ]]; then
    sed -i "s|8002|${PORT}|g" "${TEMP_CONFIG}"
fi

print_status "Using config: ${TEMP_CONFIG}"
print_info "Service will run on port ${PORT}"

# Check if port is already in use
if netstat -tuln 2>/dev/null | grep -q ":${PORT} "; then
    print_error "Port ${PORT} is already in use"
    echo "Either stop the existing service or use a different port with --port"
    exit 1
fi

# Start service
if [[ "${BACKGROUND}" == true ]]; then
    print_info "Starting service in background..."
    nohup valhalla_service "${TEMP_CONFIG}" 1 > "${PROJECT_DIR}/logs/valhalla-service.log" 2>&1 &
    SERVICE_PID=$!
    echo ${SERVICE_PID} > "${PROJECT_DIR}/logs/valhalla.pid"

    sleep 3

    if ps -p ${SERVICE_PID} > /dev/null; then
        print_status "Service started successfully (PID: ${SERVICE_PID})"
        echo ""
        echo "Service URL: http://localhost:${PORT}"
        echo "Status endpoint: http://localhost:${PORT}/status"
        echo "Log file: ${PROJECT_DIR}/logs/valhalla-service.log"
        echo ""
        echo "To stop: kill ${SERVICE_PID}"
    else
        print_error "Service failed to start"
        cat "${PROJECT_DIR}/logs/valhalla-service.log"
        exit 1
    fi
else
    print_info "Starting service in foreground..."
    echo ""
    print_status "Service URL: http://localhost:${PORT}"
    echo "Press Ctrl+C to stop"
    echo ""

    # Run in foreground
    valhalla_service "${TEMP_CONFIG}" 1
fi

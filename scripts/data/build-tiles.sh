#!/bin/bash
#
# Build Valhalla Tiles from OSM Data
# Automates the tile building process with validation
#
# Usage: ./build-tiles.sh [--clean]
#

set -e

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
DATA_DIR="${PROJECT_DIR}/data"
OSM_FILE="${DATA_DIR}/osm/singapore-latest.osm.pbf"
TILE_DIR="${DATA_DIR}/tiles"
CONFIG_FILE="${PROJECT_DIR}/config/valhalla.json"
LOG_DIR="${PROJECT_DIR}/logs"
BUILD_LOG="${LOG_DIR}/tile-build-$(date +%Y%m%d-%H%M%S).log"

print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

print_info() {
    echo -e "${YELLOW}[i]${NC} $1"
}

log_and_print() {
    echo "$1" | tee -a "${BUILD_LOG}"
}

echo -e "${CYAN}====================================${NC}"
echo -e "${CYAN}Valhalla Tile Building${NC}"
echo -e "${CYAN}====================================${NC}"

# Parse arguments
CLEAN_BUILD=false
if [[ "$1" == "--clean" ]]; then
    CLEAN_BUILD=true
fi

# Create directories
mkdir -p "${LOG_DIR}"
mkdir -p "${TILE_DIR}"

# Verify OSM file exists
if [[ ! -f "${OSM_FILE}" ]]; then
    print_error "OSM file not found: ${OSM_FILE}"
    echo "Please run: ./scripts/data/download-singapore.sh"
    exit 1
fi

print_status "OSM file found: ${OSM_FILE}"
FILE_SIZE=$(du -h "${OSM_FILE}" | cut -f1)
log_and_print "OSM file size: ${FILE_SIZE}"

# Clean existing tiles if requested
if [[ "${CLEAN_BUILD}" == true ]] && [[ -d "${TILE_DIR}" ]]; then
    print_info "Cleaning existing tiles..."
    rm -rf "${TILE_DIR:?}"/*
    print_status "Tiles cleaned"
fi

# Check if tiles already exist
if [[ -n "$(ls -A ${TILE_DIR} 2>/dev/null)" ]] && [[ "${CLEAN_BUILD}" == false ]]; then
    print_info "Tiles already exist in ${TILE_DIR}"
    echo -n "Rebuild tiles? (y/N): "
    read -r response
    if [[ ! "${response}" =~ ^[Yy]$ ]]; then
        print_info "Using existing tiles"
        exit 0
    fi
    rm -rf "${TILE_DIR:?}"/*
fi

# Update config paths for local build
print_info "Configuring tile paths..."

if [[ -f "${CONFIG_FILE}" ]]; then
    # Create a temporary config for native build
    TEMP_CONFIG="${DATA_DIR}/valhalla-build.json"
    cp "${CONFIG_FILE}" "${TEMP_CONFIG}"

    # Update paths for native build (not Docker)
    sed -i "s|/custom_files|${DATA_DIR}|g" "${TEMP_CONFIG}"
    sed -i "s|/custom_files/valhalla_tiles|${TILE_DIR}|g" "${TEMP_CONFIG}"

    CONFIG_TO_USE="${TEMP_CONFIG}"
else
    print_error "Config file not found: ${CONFIG_FILE}"
    exit 1
fi

# Display build configuration
log_and_print "Build Configuration:"
log_and_print "  OSM Input:  ${OSM_FILE}"
log_and_print "  Tile Output: ${TILE_DIR}"
log_and_print "  Config:      ${CONFIG_TO_USE}"
log_and_print "  Log File:    ${BUILD_LOG}"

# Start tile building
print_info "Starting tile build process..."
print_info "This will take 5-15 minutes for Singapore..."

START_TIME=$(date +%s)

# Build tiles with progress output
if valhalla_build_tiles \
    -c "${CONFIG_TO_USE}" \
    "${OSM_FILE}" 2>&1 | tee -a "${BUILD_LOG}"; then

    END_TIME=$(date +%s)
    DURATION=$((END_TIME - START_TIME))
    MINUTES=$((DURATION / 60))
    SECONDS=$((DURATION % 60))

    print_status "Tile build completed successfully"
    log_and_print "Build time: ${MINUTES}m ${SECONDS}s"

    # Verify tiles were created
    TILE_COUNT=$(find "${TILE_DIR}" -name "*.gph" 2>/dev/null | wc -l)
    log_and_print "Tiles created: ${TILE_COUNT}"

    if [[ ${TILE_COUNT} -eq 0 ]]; then
        print_error "No tiles were created"
        exit 1
    fi

    # Display tile statistics
    print_info "Tile Statistics:"
    du -sh "${TILE_DIR}" | awk '{print "  Total size: " $1}'
    echo "  Tile count: ${TILE_COUNT}"

    # Build admins database
    if command -v valhalla_build_admins &> /dev/null; then
        print_info "Building administrative boundaries..."
        valhalla_build_admins \
            -c "${CONFIG_TO_USE}" \
            "${OSM_FILE}" 2>&1 | tee -a "${BUILD_LOG}"
        print_status "Admin boundaries built"
    fi

    # Cleanup temp config
    rm -f "${TEMP_CONFIG}"

    echo ""
    print_status "Tile build pipeline completed successfully"
    echo ""
    echo "Next step: Start Valhalla service"
    echo "  ./scripts/run-valhalla-service.sh"
    echo ""
    echo "Or run validation tests:"
    echo "  ./scripts/validation/validate-tiles.sh"

else
    END_TIME=$(date +%s)
    DURATION=$((END_TIME - START_TIME))

    print_error "Tile build failed after ${DURATION}s"
    echo "Check log file: ${BUILD_LOG}"
    exit 1
fi

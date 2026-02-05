#!/bin/bash
#
# Build Valhalla Tiles for Specific Region
# Builds tiles for a single region from the multi-region configuration
#
# Usage: ./build-region-tiles.sh <region_name> [--clean]
#

set -e

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

REGION_NAME="$1"
CLEAN_BUILD=false

if [[ -z "${REGION_NAME}" ]]; then
    echo "Usage: $0 <region_name> [--clean]"
    echo "Example: $0 singapore"
    echo ""
    echo "Available regions:"
    jq -r '.regions | keys[]' ../../config/regions.json 2>/dev/null || echo "  (regions.json not found)"
    exit 1
fi

if [[ "$2" == "--clean" ]]; then
    CLEAN_BUILD=true
fi

print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

print_info() {
    echo -e "${YELLOW}[i]${NC} $1"
}

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
CONFIG_DIR="${PROJECT_DIR}/config"
DATA_DIR="${PROJECT_DIR}/data"
REGIONS_FILE="${CONFIG_DIR}/regions.json"
LOG_DIR="${PROJECT_DIR}/logs"

echo -e "${CYAN}====================================${NC}"
echo -e "${CYAN}Building Tiles for: ${REGION_NAME}${NC}"
echo -e "${CYAN}====================================${NC}"
echo ""

# Check if regions.json exists
if [[ ! -f "${REGIONS_FILE}" ]]; then
    print_error "regions.json not found: ${REGIONS_FILE}"
    exit 1
fi

# Check if region exists
if ! jq -e ".regions.${REGION_NAME}" "${REGIONS_FILE}" > /dev/null 2>&1; then
    print_error "Region '${REGION_NAME}' not found in regions.json"
    exit 1
fi

print_status "Region configuration found"

# Extract region configuration
REGION_NAME_DISPLAY=$(jq -r ".regions.${REGION_NAME}.name" "${REGIONS_FILE}")
OSM_SOURCE=$(jq -r ".regions.${REGION_NAME}.osm_source" "${REGIONS_FILE}")
TILE_DIR=$(jq -r ".regions.${REGION_NAME}.tile_dir" "${REGIONS_FILE}")
ENABLED=$(jq -r ".regions.${REGION_NAME}.enabled" "${REGIONS_FILE}")

print_info "Region: ${REGION_NAME_DISPLAY}"
print_info "OSM Source: ${OSM_SOURCE}"
print_info "Tile Directory: ${DATA_DIR}/${TILE_DIR}"

# Check if OSM file exists
OSM_FILENAME=$(basename "${OSM_SOURCE}")
OSM_FILE="${DATA_DIR}/osm/${REGION_NAME}/${REGION_NAME}-latest.osm.pbf"

if [[ ! -f "${OSM_FILE}" ]]; then
    # Try alternative location
    OSM_FILE="${DATA_DIR}/${OSM_FILENAME}"
    if [[ ! -f "${OSM_FILE}" ]]; then
        print_error "OSM file not found for ${REGION_NAME}"
        echo ""
        echo "Please download OSM data first:"
        echo "  ./scripts/data/download-${REGION_NAME}.sh"
        echo ""
        echo "Or manually download from:"
        echo "  ${OSM_SOURCE}"
        exit 1
    fi
fi

print_status "OSM file found: ${OSM_FILE}"

# Create tile directory
FULL_TILE_DIR="${DATA_DIR}/${TILE_DIR}"
mkdir -p "${FULL_TILE_DIR}"
mkdir -p "${LOG_DIR}"

# Clean existing tiles if requested
if [[ "${CLEAN_BUILD}" == true ]] && [[ -d "${FULL_TILE_DIR}" ]]; then
    print_info "Cleaning existing tiles..."
    rm -rf "${FULL_TILE_DIR:?}"/*
    print_status "Tiles cleaned"
fi

# Check if tiles already exist
if [[ -n "$(ls -A ${FULL_TILE_DIR} 2>/dev/null)" ]] && [[ "${CLEAN_BUILD}" == false ]]; then
    print_info "Tiles already exist in ${FULL_TILE_DIR}"
    read -p "Rebuild tiles? (y/N): " response
    if [[ ! "${response}" =~ ^[Yy]$ ]]; then
        print_info "Using existing tiles"
        exit 0
    fi
    rm -rf "${FULL_TILE_DIR:?}"/*
fi

# Create region-specific valhalla config
TEMP_CONFIG="${DATA_DIR}/valhalla-${REGION_NAME}.json"
BASE_CONFIG="${CONFIG_DIR}/valhalla.json"

if [[ ! -f "${BASE_CONFIG}" ]]; then
    print_error "Base config not found: ${BASE_CONFIG}"
    exit 1
fi

print_info "Creating region-specific configuration..."

# Copy and modify config for this region
jq ".mjolnir.tile_dir = \"${FULL_TILE_DIR}\" | \
    .mjolnir.admin = \"${DATA_DIR}/admin_data\" | \
    .mjolnir.timezone = \"${DATA_DIR}/timezone_data\"" \
    "${BASE_CONFIG}" > "${TEMP_CONFIG}"

print_status "Configuration created"

# Build tiles
BUILD_LOG="${LOG_DIR}/tile-build-${REGION_NAME}-$(date +%Y%m%d-%H%M%S).log"

print_info "Starting tile build..."
print_info "This may take 5-30 minutes depending on region size..."
print_info "Log file: ${BUILD_LOG}"
echo ""

START_TIME=$(date +%s)

if valhalla_build_tiles \
    -c "${TEMP_CONFIG}" \
    "${OSM_FILE}" 2>&1 | tee "${BUILD_LOG}"; then

    END_TIME=$(date +%s)
    DURATION=$((END_TIME - START_TIME))
    MINUTES=$((DURATION / 60))
    SECONDS=$((DURATION % 60))

    print_status "Tile build completed successfully"
    echo "Build time: ${MINUTES}m ${SECONDS}s"

    # Verify tiles
    TILE_COUNT=$(find "${FULL_TILE_DIR}" -name "*.gph" 2>/dev/null | wc -l)
    echo "Tiles created: ${TILE_COUNT}"

    if [[ ${TILE_COUNT} -eq 0 ]]; then
        print_error "No tiles were created"
        exit 1
    fi

    # Display statistics
    TILE_SIZE=$(du -sh "${FULL_TILE_DIR}" | awk '{print $1}')
    echo "Total size: ${TILE_SIZE}"

    # Build admin boundaries
    if command -v valhalla_build_admins &> /dev/null; then
        print_info "Building administrative boundaries..."
        valhalla_build_admins \
            -c "${TEMP_CONFIG}" \
            "${OSM_FILE}" 2>&1 | tee -a "${BUILD_LOG}"
        print_status "Admin boundaries built"
    fi

    # Cleanup
    rm -f "${TEMP_CONFIG}"

    echo ""
    print_status "Region '${REGION_NAME}' tiles built successfully"
    echo ""
    echo "Next steps:"
    echo ""
    if [[ "${ENABLED}" == "false" ]]; then
        echo "1. Enable region in regions.json:"
        echo "   Set 'enabled': true for region '${REGION_NAME}'"
        echo ""
    fi
    echo "2. Restart Valhalla service to load new tiles"
    echo ""
    echo "3. Test routing for this region:"
    echo "   ./scripts/validation/validate-routing.sh --region ${REGION_NAME}"
    echo ""

else
    END_TIME=$(date +%s)
    DURATION=$((END_TIME - START_TIME))

    print_error "Tile build failed after ${DURATION}s"
    echo "Check log file: ${BUILD_LOG}"
    rm -f "${TEMP_CONFIG}"
    exit 1
fi

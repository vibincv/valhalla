#!/bin/bash
#
# Add New Region to Valhalla
# Automates the process of adding a new geographic region
#
# Usage: ./add-region.sh <region_name>
#

set -e

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

REGION_NAME="$1"

if [[ -z "${REGION_NAME}" ]]; then
    echo "Usage: $0 <region_name>"
    echo "Example: $0 vietnam"
    exit 1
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

echo -e "${CYAN}====================================${NC}"
echo -e "${CYAN}Add New Region: ${REGION_NAME}${NC}"
echo -e "${CYAN}====================================${NC}"
echo ""

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
CONFIG_DIR="${PROJECT_DIR}/config"
DATA_DIR="${PROJECT_DIR}/data"
PROFILES_DIR="${CONFIG_DIR}/profiles"
REGIONS_FILE="${CONFIG_DIR}/regions.json"

# Check if regions.json exists
if [[ ! -f "${REGIONS_FILE}" ]]; then
    print_error "regions.json not found: ${REGIONS_FILE}"
    exit 1
fi

# Check if region already exists
if grep -q "\"${REGION_NAME}\"" "${REGIONS_FILE}"; then
    print_error "Region '${REGION_NAME}' already exists in regions.json"
    exit 1
fi

print_status "Regions file found"

# Gather region information
echo ""
print_info "Please provide the following information:"
echo ""

read -p "Region display name (e.g., Vietnam): " DISPLAY_NAME
read -p "OSM download URL (Geofabrik): " OSM_URL
read -p "Minimum latitude: " MIN_LAT
read -p "Maximum latitude: " MAX_LAT
read -p "Minimum longitude: " MIN_LON
read -p "Maximum longitude: " MAX_LON
read -p "Timezone (e.g., Asia/Ho_Chi_Minh): " TIMEZONE
read -p "Locale (e.g., vi-VN): " LOCALE

echo ""
print_info "Region Configuration:"
echo "  Name: ${DISPLAY_NAME}"
echo "  OSM Source: ${OSM_URL}"
echo "  Bounds: (${MIN_LAT}, ${MIN_LON}) to (${MAX_LAT}, ${MAX_LON})"
echo "  Timezone: ${TIMEZONE}"
echo "  Locale: ${LOCALE}"
echo ""

read -p "Continue with this configuration? (y/N): " CONFIRM
if [[ ! "${CONFIRM}" =~ ^[Yy]$ ]]; then
    print_info "Aborted"
    exit 0
fi

# Create region entry
print_info "Creating region configuration..."

REGION_ENTRY=$(cat <<EOF
    "${REGION_NAME}": {
      "name": "${DISPLAY_NAME}",
      "enabled": false,
      "osm_source": "${OSM_URL}",
      "bounds": {
        "min_lat": ${MIN_LAT},
        "max_lat": ${MAX_LAT},
        "min_lon": ${MIN_LON},
        "max_lon": ${MAX_LON}
      },
      "tile_dir": "valhalla_tiles/${REGION_NAME}",
      "default_costing": "auto",
      "supported_costings": ["auto", "bicycle", "pedestrian", "motorcycle", "bus", "truck"],
      "costing_options": {
        "auto": {
          "maneuver_penalty": 5,
          "country_crossing_penalty": 600,
          "ferry_cost": 300,
          "use_ferry": 0.5,
          "shortest": false,
          "speed_types": ["urban", "rural"]
        },
        "motorcycle": {
          "maneuver_penalty": 5,
          "use_highways": 1.0,
          "use_tolls": 1.0
        },
        "truck": {
          "maneuver_penalty": 15,
          "height": 4.0,
          "width": 2.5,
          "length": 18.0,
          "weight": 40.0,
          "axle_load": 8.0,
          "use_highways": 1.0,
          "use_tolls": 1.0
        }
      },
      "timezone": "${TIMEZONE}",
      "locale": "${LOCALE}"
    }
EOF
)

# Backup regions.json
cp "${REGIONS_FILE}" "${REGIONS_FILE}.bak"
print_status "Backup created: regions.json.bak"

# Add region to regions.json
# This is a simplified approach - for production, use jq or a proper JSON editor
print_info "Manually add the following to regions.json:"
echo ""
echo "${REGION_ENTRY}"
echo ""

# Create directory structure
print_info "Creating directory structure..."
mkdir -p "${DATA_DIR}/valhalla_tiles/${REGION_NAME}"
mkdir -p "${DATA_DIR}/osm/${REGION_NAME}"
print_status "Directories created"

# Create default vehicle profiles
print_info "Creating default vehicle profiles..."

# Auto profile
cat > "${PROFILES_DIR}/auto_${REGION_NAME}.json" <<EOF
{
  "costing": "auto",
  "name": "${DISPLAY_NAME} Car Profile",
  "costing_options": {
    "auto": {
      "maneuver_penalty": 5,
      "use_highways": 1.0,
      "use_tolls": 1.0,
      "shortest": false,
      "top_speed": 130
    }
  },
  "region_specific": {
    "speed_limits": {
      "expressway": 90,
      "urban": 50,
      "residential": 40
    }
  },
  "description": "Car routing profile for ${DISPLAY_NAME}"
}
EOF

# Motorcycle profile
cat > "${PROFILES_DIR}/motorcycle_${REGION_NAME}.json" <<EOF
{
  "costing": "motorcycle",
  "name": "${DISPLAY_NAME} Motorcycle Profile",
  "costing_options": {
    "motorcycle": {
      "maneuver_penalty": 5,
      "use_highways": 1.0,
      "use_tolls": 1.0,
      "shortest": false,
      "top_speed": 130
    }
  },
  "description": "Motorcycle routing profile for ${DISPLAY_NAME}"
}
EOF

# Truck profile
cat > "${PROFILES_DIR}/truck_${REGION_NAME}.json" <<EOF
{
  "costing": "truck",
  "name": "${DISPLAY_NAME} Truck Profile",
  "costing_options": {
    "truck": {
      "maneuver_penalty": 15,
      "height": 4.0,
      "width": 2.5,
      "length": 18.0,
      "weight": 40.0,
      "axle_load": 8.0,
      "use_highways": 1.0,
      "top_speed": 80
    }
  },
  "description": "Truck routing profile for ${DISPLAY_NAME}"
}
EOF

print_status "Vehicle profiles created"

# Create download script
print_info "Creating download script..."
cat > "${PROJECT_DIR}/scripts/data/download-${REGION_NAME}.sh" <<'DOWNLOAD_SCRIPT_EOF'
#!/bin/bash
set -e

REGION_NAME="REGION_NAME_PLACEHOLDER"
OSM_URL="OSM_URL_PLACEHOLDER"
DATA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/data/osm/${REGION_NAME}"
OUTPUT_FILE="${DATA_DIR}/${REGION_NAME}-latest.osm.pbf"

mkdir -p "${DATA_DIR}"

echo "Downloading ${REGION_NAME} OSM data..."
wget --progress=bar:force:noscroll \
     --continue \
     --tries=3 \
     -O "${OUTPUT_FILE}" \
     "${OSM_URL}"

echo "Download complete: ${OUTPUT_FILE}"
DOWNLOAD_SCRIPT_EOF

# Replace placeholders
sed -i "s|REGION_NAME_PLACEHOLDER|${REGION_NAME}|g" "${PROJECT_DIR}/scripts/data/download-${REGION_NAME}.sh"
sed -i "s|OSM_URL_PLACEHOLDER|${OSM_URL}|g" "${PROJECT_DIR}/scripts/data/download-${REGION_NAME}.sh"
chmod +x "${PROJECT_DIR}/scripts/data/download-${REGION_NAME}.sh"

print_status "Download script created"

echo ""
echo -e "${CYAN}====================================${NC}"
echo -e "${GREEN}Region Added Successfully!${NC}"
echo -e "${CYAN}====================================${NC}"
echo ""
echo "Next steps:"
echo ""
echo "1. Update regions.json manually with the configuration shown above"
echo ""
echo "2. Download OSM data:"
echo "   ./scripts/data/download-${REGION_NAME}.sh"
echo ""
echo "3. Build tiles:"
echo "   ./scripts/regions/build-region-tiles.sh ${REGION_NAME}"
echo ""
echo "4. Enable region in regions.json (set 'enabled': true)"
echo ""
echo "5. Restart Valhalla service"
echo ""
echo "Created files:"
echo "  - config/profiles/auto_${REGION_NAME}.json"
echo "  - config/profiles/motorcycle_${REGION_NAME}.json"
echo "  - config/profiles/truck_${REGION_NAME}.json"
echo "  - scripts/data/download-${REGION_NAME}.sh"
echo ""

#!/bin/bash
#
# Download Singapore OSM Extract
# Downloads the latest Singapore OSM data from Geofabrik
#
# Usage: ./download-singapore.sh
#

set -e

# Color codes
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

# Configuration
OSM_URL="https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf"
DATA_DIR="../data/osm"
OUTPUT_FILE="${DATA_DIR}/singapore-latest.osm.pbf"
MD5_URL="${OSM_URL}.md5"

print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_info() {
    echo -e "${YELLOW}[i]${NC} $1"
}

echo -e "${CYAN}====================================${NC}"
echo -e "${CYAN}Downloading Singapore OSM Data${NC}"
echo -e "${CYAN}====================================${NC}"

# Create directory if it doesn't exist
mkdir -p "${DATA_DIR}"

# Check if file already exists
if [[ -f "${OUTPUT_FILE}" ]]; then
    print_info "OSM file already exists: ${OUTPUT_FILE}"
    echo -n "Do you want to re-download? (y/N): "
    read -r response
    if [[ ! "${response}" =~ ^[Yy]$ ]]; then
        print_info "Using existing file"
        exit 0
    fi
    rm -f "${OUTPUT_FILE}"
fi

# Download OSM data
print_info "Downloading from ${OSM_URL}"
print_info "This may take 5-15 minutes depending on your connection..."

cd "${DATA_DIR}"

# Download with progress bar
wget --progress=bar:force:noscroll \
     --continue \
     --tries=3 \
     --timeout=30 \
     -O singapore-latest.osm.pbf \
     "${OSM_URL}"

print_status "Download complete"

# Download and verify MD5 checksum
print_info "Verifying file integrity..."
wget -q -O singapore-latest.osm.pbf.md5 "${MD5_URL}"

if command -v md5sum &> /dev/null; then
    if md5sum -c singapore-latest.osm.pbf.md5; then
        print_status "File integrity verified"
        rm singapore-latest.osm.pbf.md5
    else
        echo -e "${RED}[✗]${NC} MD5 checksum verification failed"
        exit 1
    fi
else
    print_info "md5sum not available, skipping verification"
fi

# Display file info
FILE_SIZE=$(du -h singapore-latest.osm.pbf | cut -f1)
print_status "OSM data downloaded successfully"
echo ""
echo "  File: ${OUTPUT_FILE}"
echo "  Size: ${FILE_SIZE}"
echo ""
echo "Next step: Build Valhalla tiles"
echo "  ./scripts/data/build-tiles.sh"

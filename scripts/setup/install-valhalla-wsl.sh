#!/bin/bash
#
# Valhalla Build and Installation Script for WSL/Linux
# Builds Valhalla from source with all dependencies
#
# Usage: ./install-valhalla-wsl.sh
#

set -e

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Configuration
VALHALLA_VERSION="3.4.0"
INSTALL_DIR="/opt/valhalla"
BUILD_DIR="${HOME}/valhalla-build"
NUM_JOBS=$(nproc)

echo -e "${CYAN}====================================${NC}"
echo -e "${CYAN}Valhalla Installation Script${NC}"
echo -e "${CYAN}====================================${NC}"

# Function to print colored output
print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

print_info() {
    echo -e "${YELLOW}[i]${NC} $1"
}

# Check if running on Linux/WSL
check_environment() {
    print_info "Checking environment..."

    if [[ ! -f /proc/version ]]; then
        print_error "This script must be run on Linux or WSL"
        exit 1
    fi

    if grep -qi microsoft /proc/version; then
        print_status "Detected WSL environment"
        IS_WSL=true
    else
        print_status "Detected native Linux environment"
        IS_WSL=false
    fi
}

# Install system dependencies
install_dependencies() {
    print_info "Installing system dependencies..."

    sudo apt-get update

    # Build essentials
    sudo apt-get install -y \
        git \
        cmake \
        make \
        g++ \
        gcc \
        libtool \
        pkg-config \
        autoconf \
        automake

    # Valhalla dependencies
    sudo apt-get install -y \
        libboost-all-dev \
        libcurl4-openssl-dev \
        libprotobuf-dev \
        protobuf-compiler \
        libgeos-dev \
        libgeos++-dev \
        libluajit-5.1-dev \
        libspatialite-dev \
        libsqlite3-dev \
        sqlite3 \
        liblz4-dev \
        libzmq3-dev \
        zlib1g-dev \
        libbz2-dev

    # Prime server dependencies
    sudo apt-get install -y \
        libczmq-dev \
        libprime-server-dev || {
        print_info "Prime server not in repo, will build from source"
    }

    print_status "Dependencies installed successfully"
}

# Install prime_server from source if needed
install_prime_server() {
    print_info "Installing prime_server from source..."

    cd "${BUILD_DIR}"

    if [[ -d prime_server ]]; then
        rm -rf prime_server
    fi

    git clone --recurse-submodules https://github.com/kevinkreiser/prime_server.git
    cd prime_server

    mkdir -p build
    cd build
    cmake .. -DCMAKE_BUILD_TYPE=Release
    make -j${NUM_JOBS}
    sudo make install

    print_status "prime_server installed successfully"
}

# Clone and build Valhalla
build_valhalla() {
    print_info "Cloning Valhalla repository..."

    mkdir -p "${BUILD_DIR}"
    cd "${BUILD_DIR}"

    if [[ -d valhalla ]]; then
        print_info "Valhalla directory exists, pulling latest changes..."
        cd valhalla
        git pull
        cd ..
    else
        git clone --recurse-submodules https://github.com/valhalla/valhalla.git
    fi

    cd valhalla
    git checkout ${VALHALLA_VERSION} || print_info "Using latest master branch"
    git submodule update --init --recursive

    print_info "Building Valhalla (this may take 10-20 minutes)..."

    mkdir -p build
    cd build

    cmake .. \
        -DCMAKE_BUILD_TYPE=Release \
        -DENABLE_DATA_TOOLS=ON \
        -DENABLE_PYTHON_BINDINGS=ON \
        -DENABLE_HTTP=ON \
        -DENABLE_CCACHE=ON \
        -DENABLE_SERVICES=ON \
        -DENABLE_TOOLS=ON

    make -j${NUM_JOBS}

    print_status "Valhalla built successfully"
}

# Install Valhalla
install_valhalla() {
    print_info "Installing Valhalla to ${INSTALL_DIR}..."

    cd "${BUILD_DIR}/valhalla/build"
    sudo make install

    # Update library cache
    sudo ldconfig

    # Create symlinks for easier access
    sudo ln -sf /usr/local/bin/valhalla_service /usr/bin/valhalla_service
    sudo ln -sf /usr/local/bin/valhalla_build_tiles /usr/bin/valhalla_build_tiles
    sudo ln -sf /usr/local/bin/valhalla_build_admins /usr/bin/valhalla_build_admins

    print_status "Valhalla installed successfully"
}

# Verify installation
verify_installation() {
    print_info "Verifying installation..."

    if command -v valhalla_service &> /dev/null; then
        VERSION=$(valhalla_service --version 2>&1 | head -n1 || echo "unknown")
        print_status "Valhalla service found: ${VERSION}"
    else
        print_error "valhalla_service not found in PATH"
        exit 1
    fi

    if command -v valhalla_build_tiles &> /dev/null; then
        print_status "valhalla_build_tiles found"
    else
        print_error "valhalla_build_tiles not found"
        exit 1
    fi

    print_status "Installation verified successfully"
}

# Create directory structure
setup_directories() {
    print_info "Setting up directory structure..."

    PROJECT_DIR="/mnt/c/Users/Vibin/Workspace/valhalla"

    if [[ "${IS_WSL}" == true ]]; then
        mkdir -p "${PROJECT_DIR}/data/osm"
        mkdir -p "${PROJECT_DIR}/data/tiles"
        mkdir -p "${PROJECT_DIR}/logs"
        print_status "Project directories created"
    else
        print_info "Skipping directory setup (not in WSL)"
    fi
}

# Print usage instructions
print_usage() {
    echo ""
    echo -e "${CYAN}====================================${NC}"
    echo -e "${GREEN}Installation Complete!${NC}"
    echo -e "${CYAN}====================================${NC}"
    echo ""
    echo "Valhalla has been installed successfully."
    echo ""
    echo "Next steps:"
    echo "  1. Download Singapore OSM data:"
    echo "     ./scripts/data/download-singapore.sh"
    echo ""
    echo "  2. Build Valhalla tiles:"
    echo "     ./scripts/data/build-tiles.sh"
    echo ""
    echo "  3. Start Valhalla service:"
    echo "     ./scripts/run-valhalla-service.sh"
    echo ""
    echo "Installed tools:"
    echo "  - valhalla_service         : Start HTTP routing service"
    echo "  - valhalla_build_tiles     : Build routing tiles from OSM"
    echo "  - valhalla_build_admins    : Build administrative boundaries"
    echo "  - valhalla_build_timezones : Build timezone data"
    echo ""
}

# Main installation flow
main() {
    check_environment
    install_dependencies
    install_prime_server
    build_valhalla
    install_valhalla
    verify_installation
    setup_directories
    print_usage
}

# Run main function
main

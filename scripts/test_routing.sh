#!/bin/bash

# Test script for Valhalla routing API
# Tests various routing scenarios across Singapore

set -e

VALHALLA_URL="http://localhost:8002"
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "=========================================="
echo "Valhalla Routing Engine - API Tests"
echo "=========================================="
echo ""

# Test 1: Service Status
echo -e "${YELLOW}[TEST 1] Checking service status...${NC}"
STATUS_RESPONSE=$(curl -s "${VALHALLA_URL}/status")
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Service is running${NC}"
    echo "Response: ${STATUS_RESPONSE}" | python -m json.tool
else
    echo -e "${RED}✗ Service is not available${NC}"
    exit 1
fi
echo ""

# Test 2: Basic Auto Route (Marina Bay Sands to Changi Airport)
echo -e "${YELLOW}[TEST 2] Testing auto route (Marina Bay Sands → Changi Airport)...${NC}"
ROUTE_RESPONSE=$(curl -s --request POST \
  --url "${VALHALLA_URL}/route" \
  --header 'Content-Type: application/json' \
  --data '{
    "locations": [
      {"lat": 1.3521, "lon": 103.8198},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto",
    "directions_options": {
      "units": "kilometers"
    }
  }')

if echo "$ROUTE_RESPONSE" | grep -q "trip"; then
    DISTANCE=$(echo "$ROUTE_RESPONSE" | python -c "import sys, json; data=json.load(sys.stdin); print(f\"{data['trip']['summary']['length']:.2f}\")" 2>/dev/null || echo "N/A")
    TIME=$(echo "$ROUTE_RESPONSE" | python -c "import sys, json; data=json.load(sys.stdin); print(f\"{data['trip']['summary']['time']/60:.1f}\")" 2>/dev/null || echo "N/A")
    echo -e "${GREEN}✓ Route calculated successfully${NC}"
    echo "  Distance: ${DISTANCE} km"
    echo "  Time: ${TIME} minutes"
else
    echo -e "${RED}✗ Route calculation failed${NC}"
    echo "Response: ${ROUTE_RESPONSE}"
fi
echo ""

# Test 3: Bicycle Route (Singapore Flyer to Gardens by the Bay)
echo -e "${YELLOW}[TEST 3] Testing bicycle route (Singapore Flyer → Gardens by the Bay)...${NC}"
BIKE_RESPONSE=$(curl -s --request POST \
  --url "${VALHALLA_URL}/route" \
  --header 'Content-Type: application/json' \
  --data '{
    "locations": [
      {"lat": 1.2894, "lon": 103.8631},
      {"lat": 1.2816, "lon": 103.8636}
    ],
    "costing": "bicycle",
    "directions_options": {
      "units": "kilometers"
    }
  }')

if echo "$BIKE_RESPONSE" | grep -q "trip"; then
    DISTANCE=$(echo "$BIKE_RESPONSE" | python -c "import sys, json; data=json.load(sys.stdin); print(f\"{data['trip']['summary']['length']:.2f}\")" 2>/dev/null || echo "N/A")
    echo -e "${GREEN}✓ Bicycle route calculated${NC}"
    echo "  Distance: ${DISTANCE} km"
else
    echo -e "${RED}✗ Bicycle route failed${NC}"
fi
echo ""

# Test 4: Pedestrian Route (Clarke Quay to Raffles Place)
echo -e "${YELLOW}[TEST 4] Testing pedestrian route (Clarke Quay → Raffles Place)...${NC}"
WALK_RESPONSE=$(curl -s --request POST \
  --url "${VALHALLA_URL}/route" \
  --header 'Content-Type: application/json' \
  --data '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8467},
      {"lat": 1.2839, "lon": 103.8510}
    ],
    "costing": "pedestrian",
    "directions_options": {
      "units": "kilometers"
    }
  }')

if echo "$WALK_RESPONSE" | grep -q "trip"; then
    DISTANCE=$(echo "$WALK_RESPONSE" | python -c "import sys, json; data=json.load(sys.stdin); print(f\"{data['trip']['summary']['length']:.2f}\")" 2>/dev/null || echo "N/A")
    TIME=$(echo "$WALK_RESPONSE" | python -c "import sys, json; data=json.load(sys.stdin); print(f\"{data['trip']['summary']['time']/60:.1f}\")" 2>/dev/null || echo "N/A")
    echo -e "${GREEN}✓ Walking route calculated${NC}"
    echo "  Distance: ${DISTANCE} km"
    echo "  Time: ${TIME} minutes"
else
    echo -e "${RED}✗ Walking route failed${NC}"
fi
echo ""

# Test 5: Isochrone (30-minute driving reach from City Hall)
echo -e "${YELLOW}[TEST 5] Testing isochrone (30-min driving from City Hall)...${NC}"
ISO_RESPONSE=$(curl -s --request POST \
  --url "${VALHALLA_URL}/isochrone" \
  --header 'Content-Type: application/json' \
  --data '{
    "locations": [
      {"lat": 1.2930, "lon": 103.8558}
    ],
    "costing": "auto",
    "contours": [
      {"time": 30}
    ],
    "polygons": true
  }')

if echo "$ISO_RESPONSE" | grep -q "features"; then
    echo -e "${GREEN}✓ Isochrone calculated${NC}"
    echo "  30-minute reachability polygon generated"
else
    echo -e "${RED}✗ Isochrone calculation failed${NC}"
fi
echo ""

# Test 6: Matrix (Distance matrix for multiple locations)
echo -e "${YELLOW}[TEST 6] Testing distance matrix (multiple locations)...${NC}"
MATRIX_RESPONSE=$(curl -s --request POST \
  --url "${VALHALLA_URL}/sources_to_targets" \
  --header 'Content-Type: application/json' \
  --data '{
    "sources": [
      {"lat": 1.3521, "lon": 103.8198},
      {"lat": 1.2897, "lon": 103.8467}
    ],
    "targets": [
      {"lat": 1.3644, "lon": 103.9915},
      {"lat": 1.3044, "lon": 103.8318}
    ],
    "costing": "auto"
  }')

if echo "$MATRIX_RESPONSE" | grep -q "sources_to_targets"; then
    echo -e "${GREEN}✓ Distance matrix calculated${NC}"
    echo "$MATRIX_RESPONSE" | python -m json.tool | head -20
else
    echo -e "${RED}✗ Matrix calculation failed${NC}"
fi
echo ""

echo "=========================================="
echo -e "${GREEN}All tests completed!${NC}"
echo "=========================================="

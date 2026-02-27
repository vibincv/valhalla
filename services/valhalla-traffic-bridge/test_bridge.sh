#!/bin/bash
# Test script for Valhalla-Traffic Bridge

echo "=== Valhalla-Traffic Bridge Test Suite ==="
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

BASE_URL="http://localhost:8805"

# Test 1: Health check
echo "1. Testing health endpoint..."
HEALTH=$(curl -s ${BASE_URL}/health)
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Health check passed${NC}"
    echo "$HEALTH" | jq .
else
    echo -e "${RED}✗ Health check failed${NC}"
fi
echo ""

# Test 2: Basic route with traffic
echo "2. Testing /route/live..."
ROUTE=$(curl -s -X POST ${BASE_URL}/route/live \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto"
  }')

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Route with traffic successful${NC}"
    echo "$ROUTE" | jq '.traffic_info'
else
    echo -e "${RED}✗ Route with traffic failed${NC}"
fi
echo ""

# Test 3: Avoid incidents
echo "3. Testing /route/avoid-incidents..."
AVOID=$(curl -s -X POST ${BASE_URL}/route/avoid-incidents \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto"
  }')

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Avoid incidents successful${NC}"
    AVOIDED=$(echo "$AVOID" | jq -r '.avoided_incidents // 0')
    echo "  Avoided incidents: $AVOIDED"
else
    echo -e "${RED}✗ Avoid incidents failed${NC}"
fi
echo ""

# Test 4: Alternative routes
echo "4. Testing /route/alternatives..."
ALTS=$(curl -s -X POST ${BASE_URL}/route/alternatives \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto"
  }')

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Alternative routes successful${NC}"
    echo "$ALTS" | jq '.comparison'
else
    echo -e "${RED}✗ Alternative routes failed${NC}"
fi
echo ""

echo "=== Test Suite Complete ==="

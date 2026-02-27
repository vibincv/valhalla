#!/bin/bash

# Test Traffic Flag - Simple Demo
# Shows how to enable/disable traffic with the with_traffic flag

echo "=========================================="
echo "Traffic Flag Test"
echo "=========================================="
echo ""

# Test locations (Orchard to Marina Bay)
LOCATIONS='[
  {"lat": 1.3521, "lon": 103.8198},
  {"lat": 1.2897, "lon": 103.8501}
]'

echo "Test 1: WITH traffic (default)"
echo "----------------------------------------------"
curl -s -X POST http://localhost:8805/route/live \
  -H "Content-Type: application/json" \
  -d "{
    \"locations\": $LOCATIONS,
    \"with_traffic\": true
  }" | jq '{
    traffic_adjusted: .traffic_adjusted,
    traffic_enabled: .traffic_info.confidence > 0,
    base_eta: .traffic_info.base_eta_seconds,
    adjusted_eta: .traffic_info.adjusted_eta_seconds,
    delay_seconds: .traffic_info.delay_seconds,
    confidence: .traffic_info.confidence,
    congestion: .traffic_info.congestion_level
  }'

echo ""
echo ""
echo "Test 2: WITHOUT traffic (flag disabled)"
echo "----------------------------------------------"
curl -s -X POST http://localhost:8805/route/live \
  -H "Content-Type: application/json" \
  -d "{
    \"locations\": $LOCATIONS,
    \"with_traffic\": false
  }" | jq '{
    traffic_adjusted: .traffic_adjusted,
    traffic_enabled: .traffic_info.confidence > 0,
    base_eta: .traffic_info.base_eta_seconds,
    adjusted_eta: .traffic_info.adjusted_eta_seconds,
    delay_seconds: .traffic_info.delay_seconds,
    confidence: .traffic_info.confidence,
    congestion: .traffic_info.congestion_level
  }'

echo ""
echo ""
echo "Test 3: Default (without specifying flag - should use traffic)"
echo "----------------------------------------------"
curl -s -X POST http://localhost:8805/route/live \
  -H "Content-Type: application/json" \
  -d "{
    \"locations\": $LOCATIONS
  }" | jq '{
    traffic_adjusted: .traffic_adjusted,
    traffic_enabled: .traffic_info.confidence > 0,
    base_eta: .traffic_info.base_eta_seconds,
    adjusted_eta: .traffic_info.adjusted_eta_seconds,
    delay_seconds: .traffic_info.delay_seconds,
    confidence: .traffic_info.confidence,
    congestion: .traffic_info.congestion_level
  }'

echo ""
echo ""
echo "=========================================="
echo "Summary"
echo "=========================================="
echo "✓ with_traffic: true  → Uses traffic data"
echo "✓ with_traffic: false → Static speeds only"
echo "✓ Default (omitted)   → Uses traffic data"
echo ""
echo "Response fields to check:"
echo "  - traffic_adjusted: true/false"
echo "  - confidence: 0.0 (no traffic) | >0 (with traffic)"
echo "  - delay_seconds: 0 (no traffic) | >0 (with traffic)"
echo "=========================================="
# Valhalla Testing Examples

Comprehensive examples for testing the Valhalla routing service locally.

---

## Server Information

- **Base URL:** http://localhost:8802
- **Version:** 3.5.1
- **Region:** Singapore
- **Coverage:** Malaysia, Singapore, Brunei

---

## Table of Contents

1. [Check Server Status](#1-check-server-status)
2. [Simple Route (Point A to Point B)](#2-simple-route-point-a-to-point-b)
3. [Different Travel Modes](#3-different-travel-modes)
4. [Multi-Stop Route](#4-multi-stop-route)
5. [Optimized Route (TSP)](#5-optimized-route-traveling-salesman)
6. [Isochrone (Reachability Map)](#6-isochrone-reachability-map)
7. [Distance Matrix](#7-distance-matrix)
8. [Map Matching (Trace Route)](#8-map-matching-trace-route)
9. [Using PowerShell](#9-using-powershell)
10. [Using Python](#10-using-python)
11. [Using JavaScript/Node.js](#11-using-javascriptnodejs)
12. [Popular Singapore Coordinates](#popular-singapore-coordinates)

---

## 1. Check Server Status

### Using curl (Git Bash/WSL)

```bash
curl http://localhost:8802/status
```

### Using PowerShell

```powershell
Invoke-RestMethod http://localhost:8802/status
```

### Using Browser

Open: http://localhost:8802/status

### Expected Response

```json
{
  "version": "3.5.1",
  "tileset_last_modified": 1234567890,
  "available_actions": [
    "route",
    "optimized_route",
    "isochrone",
    "sources_to_targets",
    "trace_route",
    "trace_attributes",
    "height",
    "transit_available"
  ],
  "has_tiles": true,
  "has_admins": true,
  "has_timezones": true,
  "has_live_traffic": false
}
```

---

## 2. Simple Route (Point A to Point B)

### Marina Bay to Orchard Road

**Curl:**
```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3048, "lon": 103.8318}
    ],
    "costing": "auto",
    "units": "kilometers"
  }'
```

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # Marina Bay
        @{lat=1.3048; lon=103.8318}  # Orchard Road
    )
    costing = "auto"
    units = "kilometers"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8802/route" -Method Post -Body $body -ContentType "application/json"
```

### Marina Bay to Changi Airport

**Curl:**
```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto",
    "units": "kilometers"
  }'
```

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # Marina Bay
        @{lat=1.3644; lon=103.9915}  # Changi Airport
    )
    costing = "auto"
    units = "kilometers"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8802/route" -Method Post -Body $body -ContentType "application/json"
```

### Expected Response

```json
{
  "trip": {
    "summary": {
      "length": 3.78,
      "time": 365,
      "min_lat": 1.2897,
      "max_lat": 1.3048,
      "min_lon": 103.8318,
      "max_lon": 103.8501
    },
    "legs": [
      {
        "summary": {
          "length": 3.78,
          "time": 365
        },
        "maneuvers": [
          {
            "instruction": "Drive northeast on...",
            "length": 0.5,
            "time": 45
          }
        ]
      }
    ],
    "locations": [...],
    "units": "kilometers"
  }
}
```

---

## 3. Different Travel Modes

### Bicycle Route

**Curl:**
```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3048, "lon": 103.8318}
    ],
    "costing": "bicycle"
  }'
```

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}
        @{lat=1.3048; lon=103.8318}
    )
    costing = "bicycle"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8802/route" -Method Post -Body $body -ContentType "application/json"
```

### Pedestrian/Walking Route

**Curl:**
```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3048, "lon": 103.8318}
    ],
    "costing": "pedestrian"
  }'
```

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}
        @{lat=1.3048; lon=103.8318}
    )
    costing = "pedestrian"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8802/route" -Method Post -Body $body -ContentType "application/json"
```

### Motorcycle Route

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}
        @{lat=1.3048; lon=103.8318}
    )
    costing = "motorcycle"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8802/route" -Method Post -Body $body -ContentType "application/json"
```

### Truck Route with Restrictions

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}
        @{lat=1.3329; lon=103.7436}
    )
    costing = "truck"
    costing_options = @{
        truck = @{
            height = 4.0
            width = 2.5
            length = 18.0
            weight = 30.0
            axle_load = 8.0
            use_highways = 1.0
            use_tolls = 1.0
        }
    }
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Uri "http://localhost:8802/route" -Method Post -Body $body -ContentType "application/json"
```

---

## 4. Multi-Stop Route

### Singapore Tour Route (3+ Stops)

**Curl:**
```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.2800, "lon": 103.8640},
      {"lat": 1.3048, "lon": 103.8318}
    ],
    "costing": "auto"
  }'
```

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # Marina Bay
        @{lat=1.2800; lon=103.8640}  # Gardens by the Bay
        @{lat=1.3048; lon=103.8318}  # Orchard Road
    )
    costing = "auto"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8802/route" -Method Post -Body $body -ContentType "application/json"
```

### 5-Stop Tourist Route

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # Marina Bay
        @{lat=1.2834; lon=103.8607}  # Marina Bay Sands
        @{lat=1.2816; lon=103.8636}  # Gardens by the Bay
        @{lat=1.3048; lon=103.8318}  # Orchard Road
        @{lat=1.3644; lon=103.9915}  # Changi Airport
    )
    costing = "auto"
    units = "kilometers"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8802/route" -Method Post -Body $body -ContentType "application/json"
```

---

## 5. Optimized Route (Traveling Salesman)

Find the optimal order to visit multiple locations.

**Curl:**
```bash
curl -X POST http://localhost:8802/optimized_route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.2800, "lon": 103.8640},
      {"lat": 1.3521, "lon": 103.8198},
      {"lat": 1.3048, "lon": 103.8318}
    ],
    "costing": "auto"
  }'
```

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # Marina Bay
        @{lat=1.2800; lon=103.8640}  # Gardens by the Bay
        @{lat=1.3521; lon=103.8198}  # Ang Mo Kio
        @{lat=1.3048; lon=103.8318}  # Orchard Road
    )
    costing = "auto"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8802/optimized_route" -Method Post -Body $body -ContentType "application/json"
```

---

## 6. Isochrone (Reachability Map)

Show areas reachable within specific time limits.

**Curl:**
```bash
curl -X POST http://localhost:8802/isochrone \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501}
    ],
    "costing": "auto",
    "contours": [
      {"time": 5},
      {"time": 10},
      {"time": 15}
    ]
  }'
```

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # Marina Bay
    )
    costing = "auto"
    contours = @(
        @{time=5}   # 5 minutes
        @{time=10}  # 10 minutes
        @{time=15}  # 15 minutes
    )
    polygons = $true
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Uri "http://localhost:8802/isochrone" -Method Post -Body $body -ContentType "application/json"
```

### With Distance Contours

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}
    )
    costing = "auto"
    contours = @(
        @{distance=5}   # 5 km
        @{distance=10}  # 10 km
        @{distance=15}  # 15 km
    )
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Uri "http://localhost:8802/isochrone" -Method Post -Body $body -ContentType "application/json"
```

---

## 7. Distance Matrix

Calculate distances/times between multiple origins and destinations.

**Curl:**
```bash
curl -X POST http://localhost:8802/sources_to_targets \
  -H "Content-Type: application/json" \
  -d '{
    "sources": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3048, "lon": 103.8318}
    ],
    "targets": [
      {"lat": 1.2800, "lon": 103.8640},
      {"lat": 1.3521, "lon": 103.8198}
    ],
    "costing": "auto"
  }'
```

**PowerShell:**
```powershell
$body = @{
    sources = @(
        @{lat=1.2897; lon=103.8501}  # Marina Bay
        @{lat=1.3048; lon=103.8318}  # Orchard Road
    )
    targets = @(
        @{lat=1.2800; lon=103.8640}  # Gardens by the Bay
        @{lat=1.3521; lon=103.8198}  # Ang Mo Kio
    )
    costing = "auto"
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Uri "http://localhost:8802/sources_to_targets" -Method Post -Body $body -ContentType "application/json"
```

### Expected Response

```json
{
  "sources_to_targets": [
    [
      {"distance": 2.5, "time": 180},
      {"distance": 8.3, "time": 720}
    ],
    [
      {"distance": 3.8, "time": 240},
      {"distance": 6.5, "time": 540}
    ]
  ]
}
```

---

## 8. Map Matching (Trace Route)

Match GPS points to roads.

**Curl:**
```bash
curl -X POST http://localhost:8802/trace_route \
  -H "Content-Type: application/json" \
  -d '{
    "shape": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.2920, "lon": 103.8520},
      {"lat": 1.2950, "lon": 103.8540}
    ],
    "costing": "auto",
    "shape_match": "map_snap"
  }'
```

**PowerShell:**
```powershell
$body = @{
    shape = @(
        @{lat=1.2897; lon=103.8501}
        @{lat=1.2920; lon=103.8520}
        @{lat=1.2950; lon=103.8540}
        @{lat=1.2980; lon=103.8560}
    )
    costing = "auto"
    shape_match = "map_snap"
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Uri "http://localhost:8802/trace_route" -Method Post -Body $body -ContentType "application/json"
```

---

## 9. Using PowerShell

### Save as Script

Create `test-valhalla.ps1`:

```powershell
# Configuration
$VALHALLA_URL = "http://localhost:8802"

# Test 1: Check Status
Write-Host "Testing Valhalla Status..." -ForegroundColor Cyan
$status = Invoke-RestMethod -Uri "$VALHALLA_URL/status"
Write-Host "Version: $($status.version)" -ForegroundColor Green
Write-Host "Actions Available: $($status.available_actions.Count)" -ForegroundColor Green

# Test 2: Calculate Route
Write-Host "`nCalculating route..." -ForegroundColor Cyan
$routeRequest = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}
        @{lat=1.3644; lon=103.9915}
    )
    costing = "auto"
    units = "kilometers"
} | ConvertTo-Json

$route = Invoke-RestMethod -Uri "$VALHALLA_URL/route" -Method Post -Body $routeRequest -ContentType "application/json"

$distance = $route.trip.summary.length
$time = [math]::Round($route.trip.summary.time / 60, 1)

Write-Host "Distance: $distance km" -ForegroundColor Green
Write-Host "Time: $time minutes" -ForegroundColor Green
Write-Host "Maneuvers: $($route.trip.legs[0].maneuvers.Count)" -ForegroundColor Green
```

Run it:
```powershell
.\test-valhalla.ps1
```

---

## 10. Using Python

### Installation

```bash
pip install requests
```

### Example Script

Save as `test_valhalla.py`:

```python
import requests
import json

VALHALLA_URL = "http://localhost:8802"

def test_status():
    """Test service status"""
    print("Testing Valhalla Status...")
    response = requests.get(f"{VALHALLA_URL}/status")
    status = response.json()
    print(f"✓ Version: {status['version']}")
    print(f"✓ Actions Available: {len(status['available_actions'])}")
    return status

def test_route():
    """Test route calculation"""
    print("\nCalculating route...")

    route_request = {
        "locations": [
            {"lat": 1.2897, "lon": 103.8501},  # Marina Bay
            {"lat": 1.3644, "lon": 103.9915}   # Changi Airport
        ],
        "costing": "auto",
        "units": "kilometers"
    }

    response = requests.post(
        f"{VALHALLA_URL}/route",
        json=route_request
    )

    route = response.json()
    summary = route['trip']['summary']

    distance = summary['length']
    time = summary['time'] / 60  # Convert to minutes
    maneuvers = len(route['trip']['legs'][0]['maneuvers'])

    print(f"✓ Distance: {distance:.2f} km")
    print(f"✓ Time: {time:.1f} minutes")
    print(f"✓ Maneuvers: {maneuvers}")

    return route

def test_directions():
    """Print turn-by-turn directions"""
    print("\nTurn-by-turn directions:")

    route_request = {
        "locations": [
            {"lat": 1.2897, "lon": 103.8501},
            {"lat": 1.3048, "lon": 103.8318}
        ],
        "costing": "auto",
        "units": "kilometers"
    }

    response = requests.post(
        f"{VALHALLA_URL}/route",
        json=route_request
    )

    route = response.json()

    for leg in route['trip']['legs']:
        for i, maneuver in enumerate(leg['maneuvers'], 1):
            instruction = maneuver.get('instruction', 'Unknown')
            length = maneuver.get('length', 0)
            print(f"{i}. {instruction} ({length:.2f} km)")

if __name__ == "__main__":
    test_status()
    test_route()
    test_directions()
```

Run it:
```bash
python test_valhalla.py
```

---

## 11. Using JavaScript/Node.js

### Installation

```bash
npm install axios
```

### Example Script

Save as `test_valhalla.js`:

```javascript
const axios = require('axios');

const VALHALLA_URL = 'http://localhost:8802';

async function testStatus() {
  console.log('Testing Valhalla Status...');
  const response = await axios.get(`${VALHALLA_URL}/status`);
  const status = response.data;
  console.log(`✓ Version: ${status.version}`);
  console.log(`✓ Actions Available: ${status.available_actions.length}`);
  return status;
}

async function testRoute() {
  console.log('\nCalculating route...');

  const routeRequest = {
    locations: [
      { lat: 1.2897, lon: 103.8501 },  // Marina Bay
      { lat: 1.3644, lon: 103.9915 }   // Changi Airport
    ],
    costing: 'auto',
    units: 'kilometers'
  };

  const response = await axios.post(
    `${VALHALLA_URL}/route`,
    routeRequest
  );

  const route = response.data;
  const summary = route.trip.summary;

  const distance = summary.length;
  const time = summary.time / 60;
  const maneuvers = route.trip.legs[0].maneuvers.length;

  console.log(`✓ Distance: ${distance.toFixed(2)} km`);
  console.log(`✓ Time: ${time.toFixed(1)} minutes`);
  console.log(`✓ Maneuvers: ${maneuvers}`);

  return route;
}

async function testDirections() {
  console.log('\nTurn-by-turn directions:');

  const routeRequest = {
    locations: [
      { lat: 1.2897, lon: 103.8501 },
      { lat: 1.3048, lon: 103.8318 }
    ],
    costing: 'auto',
    units: 'kilometers'
  };

  const response = await axios.post(
    `${VALHALLA_URL}/route`,
    routeRequest
  );

  const route = response.data;

  route.trip.legs.forEach(leg => {
    leg.maneuvers.forEach((maneuver, i) => {
      const instruction = maneuver.instruction || 'Unknown';
      const length = maneuver.length || 0;
      console.log(`${i + 1}. ${instruction} (${length.toFixed(2)} km)`);
    });
  });
}

async function runTests() {
  try {
    await testStatus();
    await testRoute();
    await testDirections();
  } catch (error) {
    console.error('Error:', error.message);
  }
}

runTests();
```

Run it:
```bash
node test_valhalla.js
```

---

## Popular Singapore Coordinates

Use these for testing:

| Location | Latitude | Longitude | Description |
|----------|----------|-----------|-------------|
| **Marina Bay Sands** | 1.2834 | 103.8607 | Iconic hotel & casino |
| **Changi Airport** | 1.3644 | 103.9915 | Main airport |
| **Orchard Road** | 1.3048 | 103.8318 | Shopping district |
| **Raffles Place** | 1.2897 | 103.8501 | Financial district |
| **Sentosa** | 1.2494 | 103.8303 | Resort island |
| **Gardens by the Bay** | 1.2816 | 103.8636 | Nature park |
| **Singapore Zoo** | 1.4043 | 103.7930 | Zoo |
| **Jurong East** | 1.3329 | 103.7436 | Western hub |
| **Woodlands** | 1.4382 | 103.7891 | Northern area |
| **Tampines** | 1.3496 | 103.9568 | Eastern hub |
| **Ang Mo Kio** | 1.3521 | 103.8198 | Central area |
| **Chinatown** | 1.2838 | 103.8446 | Cultural district |
| **Little India** | 1.3065 | 103.8521 | Cultural district |
| **Clarke Quay** | 1.2906 | 103.8467 | Riverside area |
| **East Coast Park** | 1.3008 | 103.9122 | Beach park |

---

## Costing Options

Available vehicle types:

| Costing | Description |
|---------|-------------|
| `auto` | Standard car routing |
| `bicycle` | Bicycle routing with bike lanes |
| `pedestrian` | Walking routes |
| `motorcycle` | Motorcycle routing |
| `bus` | Bus routes |
| `truck` | Truck routing with restrictions |

---

## Advanced Options

### Request with All Options

```json
{
  "locations": [
    {"lat": 1.2897, "lon": 103.8501},
    {"lat": 1.3644, "lon": 103.9915}
  ],
  "costing": "auto",
  "units": "kilometers",
  "language": "en-US",
  "directions_options": {
    "units": "kilometers"
  },
  "costing_options": {
    "auto": {
      "maneuver_penalty": 5,
      "use_highways": 1.0,
      "use_tolls": 1.0,
      "shortest": false
    }
  },
  "alternates": 2,
  "exclude_polygons": []
}
```

---

## Tips

1. **Use `units: "kilometers"`** for metric measurements
2. **Add `directions_type: "instructions"`** for turn-by-turn
3. **Use `language: "en-US"`** to specify language
4. **Set `alternates: 2`** to get alternative routes
5. **Verify coordinates** are within Singapore bounds:
   - Lat: 1.15 to 1.48
   - Lon: 103.6 to 104.0

---

## Next Steps

- Check `LOCAL-SETUP.md` for installation guide
- Review `docs/api-examples.md` for more API details
- Read `docs/troubleshooting.md` if you encounter issues

---

**Server URL:** http://localhost:8802
**Status Endpoint:** http://localhost:8802/status

# Getting Started with Valhalla

## Introduction

This guide will help you set up and run Valhalla routing engine for Singapore from scratch. Choose the deployment method that best fits your needs.

## Prerequisites

### For Docker Deployment (Recommended for beginners)
- Windows 10/11 with WSL2 or Linux/macOS
- Docker Desktop installed and running
- 16GB+ RAM
- 20GB+ free disk space
- Internet connection

### For Native Deployment (Advanced users)
- Ubuntu 20.04+ or WSL2 with Ubuntu
- Build tools (gcc, g++, cmake)
- 16GB+ RAM
- 20GB+ free disk space
- Internet connection

## Quick Start (Docker - 5 minutes)

The fastest way to get started:

### Step 1: Start the Service

```bash
cd {basepath}\valhalla
docker-compose up -d
```

This will:
1. Download the Valhalla Docker image
2. Download Singapore OSM data (~200MB)
3. Build routing tiles (30-60 minutes first time)
4. Start the HTTP API service

### Step 2: Monitor Progress

```bash
docker-compose logs -f valhalla
```

Wait for these messages:
```
[INFO] Tile building complete
[INFO] Starting Valhalla service on port 8002
```

### Step 3: Test Your First Route

Once the service is running:

```bash
curl -X POST http://localhost:8002/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto",
    "directions_options": {"units": "kilometers"}
  }'
```

Expected response:
```json
{
  "trip": {
    "summary": {
      "length": 22.5,
      "time": 1350
    },
    "legs": [...],
    "status": 0
  }
}
```

🎉 **Congratulations!** Your Valhalla instance is now running.

## Detailed Setup (Native Build)

For better performance and full control:

### Step 1: Install Valhalla

```bash
cd {basepath}\valhalla
./scripts/setup/install-valhalla-wsl.sh
```

This script will:
- Install all system dependencies
- Build Valhalla from source
- Install Valhalla tools
- Set up project directories

Expected time: 20-30 minutes

### Step 2: Download Singapore OSM Data

```bash
./scripts/data/download-singapore.sh
```

This downloads the latest Singapore OSM extract from Geofabrik (~200MB).

### Step 3: Build Valhalla Tiles

```bash
./scripts/data/build-tiles.sh
```

This creates routing tiles from the OSM data:
- Parses road network
- Builds graph structure
- Creates hierarchical tiles
- Builds admin boundaries

Expected time: 5-15 minutes

### Step 4: Start Valhalla Service

```bash
./scripts/run-valhalla-service.sh --background
```

The service will start on port 8002.

### Step 5: Validate Installation

```bash
./scripts/validation/validate-routing.sh
```

This runs a comprehensive test suite covering:
- Service status check
- Car routing
- Bicycle routing
- Pedestrian routing
- Long-distance routes

## Understanding the API

### Basic Route Request

**Endpoint:** `POST /route`

**Request:**
```json
{
  "locations": [
    {"lat": 1.3521, "lon": 103.8198},
    {"lat": 1.2897, "lon": 103.8501}
  ],
  "costing": "auto",
  "directions_options": {
    "units": "kilometers",
    "language": "en-US"
  }
}
```

**Response:**
```json
{
  "trip": {
    "summary": {
      "length": 8.5,
      "time": 720,
      "min_lat": 1.2897,
      "max_lat": 1.3521,
      "min_lon": 103.8198,
      "max_lon": 103.8501
    },
    "legs": [
      {
        "summary": {...},
        "maneuvers": [
          {
            "type": 1,
            "instruction": "Drive north on Raffles Boulevard.",
            "length": 0.5,
            "time": 45
          },
          ...
        ],
        "shape": "encoded_polyline_string"
      }
    ]
  }
}
```

### Costing Models (Routing Profiles)

Choose the appropriate profile for your use case:

#### Auto (Car)
```json
{
  "costing": "auto",
  "costing_options": {
    "auto": {
      "use_highways": 1.0,
      "use_tolls": 0.5,
      "use_ferry": 0.5
    }
  }
}
```

#### Bicycle
```json
{
  "costing": "bicycle",
  "costing_options": {
    "bicycle": {
      "use_roads": 0.5,
      "use_hills": 0.3,
      "cycling_speed": 20.0
    }
  }
}
```

#### Pedestrian
```json
{
  "costing": "pedestrian",
  "costing_options": {
    "pedestrian": {
      "walking_speed": 5.0,
      "max_distance": 10000
    }
  }
}
```

### Advanced Features

#### Optimized Route (TSP - Traveling Salesman Problem)

For multiple waypoints in optimal order:

```json
{
  "locations": [
    {"lat": 1.3521, "lon": 103.8198},
    {"lat": 1.3048, "lon": 103.8318},
    {"lat": 1.2806, "lon": 103.8636},
    {"lat": 1.2897, "lon": 103.8501}
  ],
  "costing": "auto"
}
```

POST to `/optimized_route`

#### Isochrone (Reachability Analysis)

Show area reachable within time limit:

```json
{
  "locations": [
    {"lat": 1.3521, "lon": 103.8198}
  ],
  "costing": "auto",
  "contours": [
    {"time": 10},
    {"time": 20},
    {"time": 30}
  ],
  "polygons": true
}
```

POST to `/isochrone`

#### Matrix (Distance/Time Matrix)

Calculate distances between multiple points:

```json
{
  "sources": [
    {"lat": 1.3521, "lon": 103.8198},
    {"lat": 1.3048, "lon": 103.8318}
  ],
  "targets": [
    {"lat": 1.2806, "lon": 103.8636},
    {"lat": 1.2897, "lon": 103.8501}
  ],
  "costing": "auto"
}
```

POST to `/sources_to_targets`

## Integration Examples

### Python Client

```python
import requests
import json

class ValhallaClient:
    def __init__(self, base_url="http://localhost:8002"):
        self.base_url = base_url

    def route(self, start, end, costing="auto"):
        """Calculate route between two points"""
        payload = {
            "locations": [
                {"lat": start[0], "lon": start[1]},
                {"lat": end[0], "lon": end[1]}
            ],
            "costing": costing,
            "directions_options": {"units": "kilometers"}
        }

        response = requests.post(
            f"{self.base_url}/route",
            json=payload,
            headers={"Content-Type": "application/json"}
        )

        return response.json()

    def isochrone(self, location, time_minutes, costing="auto"):
        """Calculate reachable area"""
        payload = {
            "locations": [{"lat": location[0], "lon": location[1]}],
            "costing": costing,
            "contours": [{"time": time_minutes}],
            "polygons": true
        }

        response = requests.post(
            f"{self.base_url}/isochrone",
            json=payload
        )

        return response.json()

# Usage
client = ValhallaClient()

# Get route
route = client.route(
    start=(1.3521, 103.8198),  # Marina Bay
    end=(1.3644, 103.9915),    # Changi Airport
    costing="auto"
)

print(f"Distance: {route['trip']['summary']['length']} km")
print(f"Time: {route['trip']['summary']['time'] / 60:.1f} minutes")

# Get isochrone
isochrone = client.isochrone(
    location=(1.3521, 103.8198),
    time_minutes=20,
    costing="auto"
)
```

### JavaScript/Node.js Client

```javascript
const axios = require('axios');

class ValhallaClient {
  constructor(baseURL = 'http://localhost:8002') {
    this.baseURL = baseURL;
    this.client = axios.create({ baseURL });
  }

  async route(start, end, costing = 'auto') {
    const response = await this.client.post('/route', {
      locations: [
        { lat: start[0], lon: start[1] },
        { lat: end[0], lon: end[1] }
      ],
      costing,
      directions_options: { units: 'kilometers' }
    });

    return response.data;
  }

  async matrix(sources, targets, costing = 'auto') {
    const response = await this.client.post('/sources_to_targets', {
      sources: sources.map(s => ({ lat: s[0], lon: s[1] })),
      targets: targets.map(t => ({ lat: t[0], lon: t[1] })),
      costing
    });

    return response.data;
  }
}

// Usage
(async () => {
  const client = new ValhallaClient();

  const route = await client.route(
    [1.3521, 103.8198],  // Marina Bay
    [1.3644, 103.9915],  // Changi Airport
    'auto'
  );

  console.log(`Distance: ${route.trip.summary.length} km`);
  console.log(`Time: ${(route.trip.summary.time / 60).toFixed(1)} minutes`);
})();
```

## Performance Testing

Run the benchmark suite to measure performance:

```bash
./scripts/benchmark/run-benchmarks.sh
```

This tests:
- Short routes (<10km)
- Medium routes (10-25km)
- Long routes (>25km)
- Different costing models

Results saved to `logs/benchmark/`

## Troubleshooting

### Service Won't Start

**Docker:**
```bash
# Check container status
docker-compose ps

# View logs
docker-compose logs valhalla

# Restart
docker-compose restart valhalla
```

**Native:**
```bash
# Check if process is running
ps aux | grep valhalla_service

# Check logs
tail -f logs/valhalla-service.log
```

### Tiles Not Building

**Symptoms:**
- Build process takes too long
- Build process crashes
- No tiles created

**Solutions:**
```bash
# Check RAM availability
free -h

# Check disk space
df -h

# Clean and rebuild
rm -rf data/tiles/*
./scripts/data/build-tiles.sh --clean
```

### API Returns Errors

**Common issues:**

1. **Coordinates outside Singapore:**
   - Ensure lat/lon are within Singapore bounds
   - Lat: 1.15 to 1.48
   - Lon: 103.6 to 104.0

2. **Invalid costing model:**
   - Use: auto, bicycle, pedestrian, motorcycle, truck

3. **Tiles not loaded:**
   - Wait for tile building to complete
   - Check `/status` endpoint

## Next Steps

1. **Explore the API** - Try different endpoints and parameters
2. **Integrate into your app** - Use the client libraries
3. **Set up monitoring** - See `docs/deployment.md`
4. **Plan traffic integration** - See `scripts/traffic_integration_architecture.md`
5. **Expand regions** - Add more countries

## Resources

- [Full Documentation](../README.md)
- [Architecture Guide](architecture.md)
- [Deployment Guide](deployment.md)
- [Valhalla API Reference](https://valhalla.github.io/valhalla/api/)
- [OpenStreetMap Wiki](https://wiki.openstreetmap.org/)

## Getting Help

- Check the [troubleshooting section](#troubleshooting)
- Review logs in `logs/` directory
- Check Valhalla GitHub issues
- Verify prerequisites are met

---

**Ready to route!** 🗺️

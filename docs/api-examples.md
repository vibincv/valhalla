# API Examples and Integration Guide

Complete examples for integrating with Valhalla routing API.

## Base URL

**Docker (default):**
```
http://localhost:8802
```

**Native/WSL:**
```
http://localhost:8002
```

> Note: This guide uses port 8802 (Docker default). Adjust to 8002 if running native.

## Authentication

Currently no authentication required. For production, add API key authentication via reverse proxy (nginx).

---

## 1. Route Calculation

### Basic Route Request

**Endpoint:** `POST /route`

```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto",
    "directions_options": {
      "units": "kilometers",
      "language": "en-US"
    }
  }'
```

**Response:**
```json
{
  "trip": {
    "summary": {
      "length": 22.5,
      "time": 1350,
      "min_lat": 1.2897,
      "max_lat": 1.3644,
      "min_lon": 103.8501,
      "max_lon": 103.9915
    },
    "legs": [{
      "maneuvers": [
        {
          "type": 1,
          "instruction": "Drive north on East Coast Parkway.",
          "length": 5.2,
          "time": 300
        }
      ],
      "shape": "encoded_polyline_string"
    }]
  }
}
```

### Multiple Waypoints

```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3048, "lon": 103.8318},
      {"lat": 1.2806, "lon": 103.8636},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto"
  }'
```

### Route with Options

```bash
curl -X POST http://localhost:8002/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto",
    "costing_options": {
      "auto": {
        "use_highways": 0.5,
        "use_tolls": 0.8,
        "use_ferry": 0.3
      }
    },
    "directions_options": {
      "units": "kilometers",
      "narrative": true
    }
  }'
```

---

## 2. Optimized Route (TSP)

**Endpoint:** `POST /optimized_route`

Solves Traveling Salesman Problem for multiple stops.

```bash
curl -X POST http://localhost:8002/optimized_route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.3521, "lon": 103.8198},
      {"lat": 1.3048, "lon": 103.8318},
      {"lat": 1.2806, "lon": 103.8636},
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3329, "lon": 103.7436}
    ],
    "costing": "auto"
  }'
```

**Use Case:** Delivery route optimization

---

## 3. Isochrone (Reachability)

**Endpoint:** `POST /isochrone`

Calculate area reachable within time/distance limits.

```bash
curl -X POST http://localhost:8002/isochrone \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.3521, "lon": 103.8198}
    ],
    "costing": "auto",
    "contours": [
      {"time": 10},
      {"time": 20},
      {"time": 30}
    ],
    "polygons": true,
    "denoise": 1.0
  }'
```

**Response:**
```json
{
  "features": [
    {
      "type": "Feature",
      "geometry": {
        "type": "Polygon",
        "coordinates": [[[...]]]
      },
      "properties": {
        "contour": 0,
        "time": 10,
        "color": "ff0000"
      }
    }
  ]
}
```

**Use Case:** Service area calculation

---

## 4. Distance Matrix

**Endpoint:** `POST /sources_to_targets`

Calculate distances/times between multiple origins and destinations.

```bash
curl -X POST http://localhost:8002/sources_to_targets \
  -H "Content-Type: application/json" \
  -d '{
    "sources": [
      {"lat": 1.3521, "lon": 103.8198},
      {"lat": 1.3048, "lon": 103.8318},
      {"lat": 1.2806, "lon": 103.8636}
    ],
    "targets": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915},
      {"lat": 1.3329, "lon": 103.7436}
    ],
    "costing": "auto"
  }'
```

**Response:**
```json
{
  "sources_to_targets": [
    [
      {"distance": 5.2, "time": 720},
      {"distance": 12.5, "time": 1350},
      {"distance": 18.3, "time": 1800}
    ],
    ...
  ]
}
```

**Use Case:** Fleet routing, proximity search

---

## 5. Map Matching

**Endpoint:** `POST /trace_route`

Match GPS trace to road network.

```bash
curl -X POST http://localhost:8002/trace_route \
  -H "Content-Type: application/json" \
  -d '{
    "shape": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.2908, "lon": 103.8512},
      {"lat": 1.2920, "lon": 103.8525},
      {"lat": 1.2935, "lon": 103.8540}
    ],
    "costing": "auto",
    "shape_match": "map_snap"
  }'
```

**Use Case:** GPS trace cleanup, trip reconstruction

---

## Costing Models

### Auto (Car)

```json
{
  "costing": "auto",
  "costing_options": {
    "auto": {
      "maneuver_penalty": 5,
      "gate_cost": 30,
      "toll_booth_cost": 15,
      "use_ferry": 0.5,
      "use_highways": 1.0,
      "use_tolls": 0.5
    }
  }
}
```

### Bicycle

```json
{
  "costing": "bicycle",
  "costing_options": {
    "bicycle": {
      "bicycle_type": "Road",
      "cycling_speed": 20.0,
      "use_roads": 0.5,
      "use_hills": 0.3,
      "avoid_bad_surfaces": 0.8
    }
  }
}
```

### Pedestrian

```json
{
  "costing": "pedestrian",
  "costing_options": {
    "pedestrian": {
      "walking_speed": 5.1,
      "max_distance": 10000,
      "step_penalty": 30,
      "use_ferry": 1.0
    }
  }
}
```

### Truck

```json
{
  "costing": "truck",
  "costing_options": {
    "truck": {
      "height": 3.5,
      "width": 2.5,
      "length": 12.0,
      "weight": 25.0,
      "axle_load": 9.0,
      "hazmat": false
    }
  }
}
```

---

## Client Libraries

### Python Client

```python
import requests

class ValhallaClient:
    def __init__(self, base_url="http://localhost:8002"):
        self.base_url = base_url

    def route(self, locations, costing="auto", options=None):
        """Calculate route between locations."""
        payload = {
            "locations": [{"lat": lat, "lon": lon} for lat, lon in locations],
            "costing": costing,
            "directions_options": {"units": "kilometers"}
        }

        if options:
            payload["costing_options"] = {costing: options}

        response = requests.post(
            f"{self.base_url}/route",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        response.raise_for_status()
        return response.json()

    def isochrone(self, location, times, costing="auto"):
        """Calculate isochrone polygons."""
        payload = {
            "locations": [{"lat": location[0], "lon": location[1]}],
            "costing": costing,
            "contours": [{"time": t} for t in times],
            "polygons": True
        }

        response = requests.post(
            f"{self.base_url}/isochrone",
            json=payload
        )
        response.raise_for_status()
        return response.json()

    def matrix(self, sources, targets, costing="auto"):
        """Calculate distance matrix."""
        payload = {
            "sources": [{"lat": lat, "lon": lon} for lat, lon in sources],
            "targets": [{"lat": lat, "lon": lon} for lat, lon in targets],
            "costing": costing
        }

        response = requests.post(
            f"{self.base_url}/sources_to_targets",
            json=payload
        )
        response.raise_for_status()
        return response.json()

# Usage
client = ValhallaClient()

# Get route
route = client.route([
    (1.2897, 103.8501),  # Marina Bay
    (1.3644, 103.9915)   # Changi Airport
])

print(f"Distance: {route['trip']['summary']['length']} km")
print(f"Time: {route['trip']['summary']['time'] / 60:.1f} minutes")

# Get isochrone
isochrone = client.isochrone(
    location=(1.3521, 103.8198),
    times=[10, 20, 30]
)

# Get matrix
matrix = client.matrix(
    sources=[(1.3521, 103.8198), (1.3048, 103.8318)],
    targets=[(1.2897, 103.8501), (1.3644, 103.9915)]
)
```

### JavaScript/Node.js Client

```javascript
const axios = require('axios');

class ValhallaClient {
  constructor(baseURL = 'http://localhost:8002') {
    this.client = axios.create({ baseURL });
  }

  async route(locations, costing = 'auto', options = null) {
    const payload = {
      locations: locations.map(([lat, lon]) => ({ lat, lon })),
      costing,
      directions_options: { units: 'kilometers' }
    };

    if (options) {
      payload.costing_options = { [costing]: options };
    }

    const response = await this.client.post('/route', payload);
    return response.data;
  }

  async isochrone(location, times, costing = 'auto') {
    const payload = {
      locations: [{ lat: location[0], lon: location[1] }],
      costing,
      contours: times.map(time => ({ time })),
      polygons: true
    };

    const response = await this.client.post('/isochrone', payload);
    return response.data;
  }

  async matrix(sources, targets, costing = 'auto') {
    const payload = {
      sources: sources.map(([lat, lon]) => ({ lat, lon })),
      targets: targets.map(([lat, lon]) => ({ lat, lon })),
      costing
    };

    const response = await this.client.post('/sources_to_targets', payload);
    return response.data;
  }
}

// Usage
(async () => {
  const client = new ValhallaClient();

  // Get route
  const route = await client.route([
    [1.2897, 103.8501],  // Marina Bay
    [1.3644, 103.9915]   // Changi Airport
  ]);

  console.log(`Distance: ${route.trip.summary.length} km`);
  console.log(`Time: ${(route.trip.summary.time / 60).toFixed(1)} minutes`);

  // Get isochrone
  const isochrone = await client.isochrone(
    [1.3521, 103.8198],
    [10, 20, 30]
  );

  // Get matrix
  const matrix = await client.matrix(
    [[1.3521, 103.8198], [1.3048, 103.8318]],
    [[1.2897, 103.8501], [1.3644, 103.9915]]
  );
})();
```

---

## Error Handling

### Common Error Codes

| Code | Meaning |
|------|---------|
| 400 | Bad request - Invalid parameters |
| 404 | Location not found in tile data |
| 500 | Internal server error |

### Example Error Response

```json
{
  "error": "No suitable edges near location",
  "error_code": 171,
  "status_code": 400,
  "status": "Bad Request"
}
```

### Python Error Handling

```python
try:
    route = client.route([(1.2897, 103.8501), (1.3644, 103.9915)])
except requests.exceptions.HTTPError as e:
    error = e.response.json()
    print(f"Error: {error.get('error')}")
    print(f"Error code: {error.get('error_code')}")
except requests.exceptions.ConnectionError:
    print("Cannot connect to Valhalla service")
```

---

## Performance Tips

1. **Batch Requests** - Use matrix endpoint for multiple routes
2. **Cache Results** - Cache common routes
3. **Use Appropriate Costing** - Match profile to use case
4. **Limit Search Radius** - Constrain search area for faster results
5. **Tune Timeouts** - Set appropriate HTTP timeouts

---

## Integration Patterns

### REST API Wrapper Service

```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()
valhalla = ValhallaClient()

class RouteRequest(BaseModel):
    origin: tuple[float, float]
    destination: tuple[float, float]
    profile: str = "auto"

@app.post("/api/route")
async def calculate_route(request: RouteRequest):
    try:
        route = valhalla.route(
            [request.origin, request.destination],
            costing=request.profile
        )
        return {
            "distance": route['trip']['summary']['length'],
            "duration": route['trip']['summary']['time'],
            "geometry": route['trip']['legs'][0]['shape']
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

### Message Queue Consumer

```python
import pika
import json

def process_routing_request(ch, method, properties, body):
    request = json.loads(body)

    client = ValhallaClient()
    route = client.route(
        request['locations'],
        costing=request.get('profile', 'auto')
    )

    # Publish result
    result = {
        'request_id': request['id'],
        'route': route
    }

    ch.basic_publish(
        exchange='',
        routing_key='routing_results',
        body=json.dumps(result)
    )

    ch.basic_ack(delivery_tag=method.delivery_tag)

# Connect to RabbitMQ
connection = pika.BlockingConnection(pika.ConnectionParameters('localhost'))
channel = connection.channel()
channel.basic_consume(
    queue='routing_requests',
    on_message_callback=process_routing_request
)
channel.start_consuming()
```

---

## Testing

```python
import pytest

def test_basic_route():
    client = ValhallaClient()
    route = client.route([
        (1.2897, 103.8501),
        (1.3644, 103.9915)
    ])

    assert 'trip' in route
    assert route['trip']['summary']['length'] > 0
    assert route['trip']['summary']['time'] > 0

def test_isochrone():
    client = ValhallaClient()
    isochrone = client.isochrone(
        (1.3521, 103.8198),
        [10, 20]
    )

    assert 'features' in isochrone
    assert len(isochrone['features']) == 2

def test_invalid_location():
    client = ValhallaClient()
    with pytest.raises(requests.exceptions.HTTPError):
        # Location outside Singapore
        client.route([(0, 0), (1, 1)])
```

---

For more examples, see:
- [Valhalla API Docs](https://valhalla.github.io/valhalla/api/)
- [Getting Started Guide](getting-started.md)
- [Example Scripts](../scripts/)

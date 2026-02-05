# Valhalla Architecture

## Overview

This document describes the architecture of the Valhalla routing engine setup for Singapore, including system components, data flow, and integration patterns.

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Client Applications                      │
│           (Web, Mobile, Backend Services)                    │
└───────────────────┬─────────────────────────────────────────┘
                    │ HTTP/REST API
                    │ (Port 8002)
┌───────────────────▼─────────────────────────────────────────┐
│                  Valhalla HTTP Service                       │
│                  (valhalla_service)                          │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │   Loki   │  │   Thor   │  │   Odin   │  │  Skadi   │   │
│  │ Location │  │  Routing │  │Directions│  │Elevation │   │
│  │ Service  │  │  Engine  │  │ Builder  │  │ Service  │   │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘   │
└───────┼─────────────┼─────────────┼─────────────┼──────────┘
        │             │             │             │
        └─────────────┴─────────────┴─────────────┘
                      │
        ┌─────────────▼──────────────┐
        │     Valhalla Tile Data     │
        │    (Graph Data Store)      │
        ├────────────────────────────┤
        │  • Routing Tiles (.gph)    │
        │  • Admin Boundaries        │
        │  • Timezones               │
        │  • Elevation Data          │
        └────────────────────────────┘
                      │
        ┌─────────────▼──────────────┐
        │   OpenStreetMap Data       │
        │   (singapore-latest.pbf)   │
        └────────────────────────────┘
```

## Core Components

### 1. Valhalla Service (HTTP API)

The main HTTP service that exposes routing functionality via REST API.

**Endpoints:**
- `/route` - Turn-by-turn directions
- `/optimized_route` - Multi-waypoint optimization (TSP)
- `/isochrone` - Reachability analysis
- `/sources_to_targets` - Distance/time matrix
- `/trace_route` - GPS trace map matching
- `/status` - Service health check

**Technology:**
- C++ HTTP service
- ZeroMQ for inter-process communication
- Prime Server framework
- JSON request/response format

### 2. Loki (Location Service)

Handles location-based operations and geocoding.

**Responsibilities:**
- Snap coordinates to road network
- Validate input locations
- Handle search radius and tolerances
- Edge filtering and road class selection

**Configuration:**
- `minimum_reachability`: Minimum road network size
- `search_cutoff`: Maximum snap distance (meters)
- `node_snap_tolerance`: Snap precision
- `heading_tolerance`: Direction matching tolerance

### 3. Thor (Routing Engine)

Core routing algorithm implementation.

**Algorithms:**
- A* for optimal routes
- Bidirectional A* for long distances
- Multi-modal routing
- Time-dependent routing (future)

**Features:**
- Contraction hierarchies for speed
- Turn cost modeling
- Road class penalties
- Traffic-aware routing (planned)

**Configuration:**
- `source_to_target_algorithm`: Algorithm selection
- `extended_search`: Enable thorough search

### 4. Odin (Directions Builder)

Generates turn-by-turn narrative directions.

**Responsibilities:**
- Maneuver generation
- Instruction text generation
- Distance and time formatting
- Multi-language support

**Output:**
- Text instructions
- Maneuver types
- Distance and time per step
- Road names and references

### 5. Skadi (Elevation Service)

Provides elevation data for routes (optional).

**Data Sources:**
- SRTM elevation data
- Custom elevation tiles

**Features:**
- Elevation profile generation
- Grade calculation
- Elevation-aware routing

## Data Pipeline

### OSM Data Processing

```
┌──────────────────┐
│ OSM PBF Download │  Geofabrik Singapore Extract
└────────┬─────────┘
         │
┌────────▼─────────┐
│  OSM2Valhalla    │  Parse OSM data
│    (mjolnir)     │  Extract road network
└────────┬─────────┘
         │
┌────────▼─────────┐
│  Tile Building   │  Create routing tiles
│                  │  Build graph structure
└────────┬─────────┘
         │
┌────────▼─────────┐
│  Admin Builder   │  Administrative boundaries
└────────┬─────────┘
         │
┌────────▼─────────┐
│  Timezone Build  │  Timezone information
└────────┬─────────┘
         │
┌────────▼─────────┐
│ Valhalla Tiles   │  Ready for routing
└──────────────────┘
```

### Tile Structure

Valhalla uses a hierarchical tile structure:

```
tiles/
├── 0/              # Level 0 (local roads)
├── 1/              # Level 1 (arterial roads)
├── 2/              # Level 2 (highways)
└── metadata/       # Tile metadata
```

Each tile contains:
- **Nodes**: Intersections and route points
- **Edges**: Road segments with attributes
- **Turn restrictions**: Junction turn rules
- **Speed data**: Road speeds by class
- **Access rules**: Vehicle access restrictions

## Costing Models

Valhalla supports multiple costing models (routing profiles):

### Auto (Car)

**Optimizes for:**
- Shortest time
- Highway preference
- Turn restrictions
- One-way streets

**Parameters:**
- `maneuver_penalty`: Turn cost
- `gate_cost`: Gate crossing penalty
- `toll_booth_cost`: Toll road penalty
- `use_ferry`: Ferry usage
- `use_highways`: Highway preference

### Bicycle

**Optimizes for:**
- Bike lanes and paths
- Low traffic roads
- Flat terrain (if elevation data available)
- Bicycle-accessible roads

**Parameters:**
- `cycling_speed`: Average speed
- `use_roads`: Road usage willingness
- `use_hills`: Hill avoidance

### Pedestrian

**Optimizes for:**
- Sidewalks and footpaths
- Shortest distance
- Pedestrian-only areas
- Crosswalks

**Parameters:**
- `walking_speed`: Average walking speed
- `max_distance`: Maximum walk distance
- `step_penalty`: Stair penalty

### Truck/Bus

**Optimizes for:**
- Truck-accessible roads
- Height/weight restrictions
- Turn radius constraints
- Loading zones

**Parameters:**
- `height`: Vehicle height
- `width`: Vehicle width
- `length`: Vehicle length
- `weight`: Vehicle weight
- `hazmat`: Hazardous materials

## Performance Optimization

### Tile Hierarchies

Valhalla uses a 3-level hierarchy:

1. **Level 0**: Local roads (< 70 km/h)
2. **Level 1**: Arterial roads (70-100 km/h)
3. **Level 2**: Highways (> 100 km/h)

Long-distance routing uses higher-level tiles for speed.

### Shortcuts

Pre-computed shortcuts speed up common routes:
- Calculated during tile building
- Stored in tile data
- Used automatically by Thor

### Caching

- **Tile cache**: Recently accessed tiles kept in memory
- **Route cache**: Common routes cached (future)
- **Location cache**: Frequently snapped locations

## Deployment Patterns

### Docker Deployment (Current)

```yaml
services:
  valhalla:
    image: valhalla:latest
    ports:
      - "8002:8002"
    volumes:
      - ./data:/custom_files
      - ./config:/config
```

**Advantages:**
- Easy deployment
- Consistent environment
- Automatic updates
- Resource isolation

### Native Deployment

```bash
valhalla_service config.json 1
```

**Advantages:**
- Better performance
- Direct system access
- Custom builds
- Easier debugging

### High-Availability Deployment

```
┌──────────────┐
│ Load Balancer│ (nginx/HAProxy)
└──────┬───────┘
       │
   ┌───┴────┬─────────┬─────────┐
   │        │         │         │
┌──▼───┐ ┌─▼────┐ ┌──▼───┐ ┌───▼───┐
│Val-1 │ │Val-2 │ │Val-3 │ │Val-N │
└──────┘ └──────┘ └──────┘ └───────┘
   │        │         │         │
   └────────┴─────────┴─────────┘
            │
     ┌──────▼───────┐
     │ Shared Tiles │ (NFS/EBS)
     └──────────────┘
```

## Future Enhancements

### Real-Time Traffic Integration

Architecture for LTA traffic overlay:

```
┌──────────────┐
│  LTA DataMall│
│     APIs     │
└──────┬───────┘
       │
┌──────▼───────┐
│Traffic Fetcher│ (Python Service)
└──────┬───────┘
       │
┌──────▼───────┐
│  Redis Cache │ (Live Traffic Data)
└──────┬───────┘
       │
┌──────▼───────┐
│Traffic Overlay│ (Cost Adjustment Service)
└──────┬───────┘
       │
┌──────▼───────┐
│   Valhalla   │ (Modified Thor Algorithm)
└──────────────┘
```

### gRPC Service

High-performance binary protocol:

```protobuf
service ValhallaRouting {
  rpc Route(RouteRequest) returns (RouteResponse);
  rpc Matrix(MatrixRequest) returns (MatrixResponse);
  rpc Isochrone(IsochroneRequest) returns (IsochroneResponse);
}
```

### Multi-Region Support

Expanding beyond Singapore:

```
tiles/
├── sg/          # Singapore
├── my/          # Malaysia
├── th/          # Thailand
└── id/          # Indonesia
```

## Monitoring and Observability

### Metrics to Track

- Request rate (requests/second)
- Response time (p50, p95, p99)
- Error rate
- Tile cache hit rate
- Memory usage
- CPU usage

### Logging

Log levels and categories:
- `ERROR`: Failures and exceptions
- `WARN`: Degraded performance
- `INFO`: Request summaries
- `DEBUG`: Detailed execution traces

### Health Checks

Endpoints for monitoring:
- `/status` - Service status
- `/metrics` - Performance metrics (future)
- `/health` - Kubernetes health probe

## Security Considerations

### API Security

- **Rate limiting**: Prevent abuse
- **Authentication**: API key validation
- **HTTPS**: TLS encryption
- **Input validation**: Prevent injection

### Data Security

- **Tile integrity**: Verify checksums
- **Access control**: File permissions
- **Secrets management**: Environment variables

## References

- [Valhalla Documentation](https://valhalla.github.io/valhalla/)
- [Valhalla GitHub](https://github.com/valhalla/valhalla)
- [OSM Wiki](https://wiki.openstreetmap.org/)
- [Prime Server](https://github.com/kevinkreiser/prime_server)

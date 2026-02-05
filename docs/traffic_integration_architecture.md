# Real-Time Traffic Integration Architecture

## Overview

Architecture design for integrating Singapore LTA DataMall traffic data with Valhalla routing engine to provide real-time, traffic-aware routing.

## System Components

### 1. Traffic Data Fetcher Service

**Responsibilities:**
- Poll LTA DataMall APIs for real-time traffic data
- Normalize and validate traffic data
- Store in cache layer with TTL

**LTA DataMall APIs:**
- Traffic Incidents API
- Traffic Speed Bands API
- Road Works API
- VMS/EMAS API (Variable Message Signs)
- ERP Rates API

**Implementation:**
```python
# Python service (FastAPI)
class LTATrafficFetcher:
    def fetch_traffic_incidents()
    def fetch_speed_bands()
    def fetch_road_works()
    def process_traffic_data()
    def map_to_valhalla_edges()
```

**Update Frequency:**
- Traffic Speeds: Every 1-2 minutes
- Incidents: Every 1-2 minutes (or webhooks if available)
- Road Works: Every 15 minutes
- ERP Rates: Daily

### 2. Traffic Data Storage

**Primary Cache: Redis**
```
traffic:speeds:{road_id} -> {speed, timestamp, confidence}
traffic:incidents:{incident_id} -> {type, location, severity, start_time}
traffic:roadworks:{work_id} -> {location, lanes_affected, duration}
```

**TTL Strategy:**
- Speed data: 5 minutes
- Incidents: Until cleared
- Road works: Duration of work

**Historical Data: PostgreSQL/TimescaleDB**
- Store historical traffic patterns
- Enable ML-based prediction
- Analytics and reporting

### 3. OSM to LTA Road Segment Mapping

**Challenge:**
- LTA uses proprietary road segment IDs
- Valhalla uses OSM way IDs
- Need bidirectional mapping

**Mapping Strategy:**
```
1. Export Valhalla road network to GeoJSON
2. Fetch LTA road network geometry
3. Spatial matching:
   - Buffer LTA segments (±10m)
   - Intersect with OSM ways
   - Score matches by overlap ratio
4. Store mapping table:
   osm_way_id | lta_road_id | confidence | geometry
```

**Implementation:**
```python
class RoadMatcher:
    def match_osm_to_lta(osm_ways, lta_segments)
    def calculate_overlap_score(osm_geom, lta_geom)
    def build_mapping_table()
```

### 4. Traffic Cost Calculator

**Dynamic Edge Costing:**
```python
class TrafficCostCalculator:
    def get_base_cost(edge_id):
        # From Valhalla tile data
        return base_speed, base_time

    def get_live_cost(edge_id, timestamp):
        # Fetch from Redis cache
        live_speed = redis.get(f"traffic:speeds:{edge_id}")

        if live_speed:
            return calculate_time(edge_length, live_speed)
        else:
            # Fallback to historical or base cost
            return get_historical_cost(edge_id, timestamp)

    def apply_incident_penalty(edge_id):
        incidents = redis.get(f"traffic:incidents:nearby:{edge_id}")

        penalties = {
            'accident': 5.0,      # 5x normal time
            'roadwork': 2.0,      # 2x normal time
            'closure': float('inf')  # Avoid entirely
        }

        return max([penalties[i.type] for i in incidents])
```

### 5. Modified Valhalla Routing

**Option A: External Cost Service (Recommended for POC)**
```
Client -> Valhalla API -> Post-process with traffic
                       -> Recalculate with live costs
                       -> Return modified route
```

**Pros:**
- No Valhalla code modification
- Easier to test and iterate
- Can be toggled on/off

**Cons:**
- Not as accurate (post-processing vs. during routing)
- Additional API call overhead

**Option B: Valhalla Custom Costing (Production)**
```
Modify Thor's costing models:
1. Add custom `auto_live_traffic` costing
2. Query Redis during edge relaxation
3. Apply live costs in pathfinding
```

**Pros:**
- Most accurate routes
- Native performance

**Cons:**
- Requires Valhalla C++ modification
- More complex deployment

### 6. API Gateway

**Endpoints:**

```
POST /route/live
Body:
{
  "locations": [...],
  "costing": "auto",
  "traffic_mode": "live",
  "departure_time": "2024-02-15T08:30:00+08:00"
}

Response:
{
  "trip": {...},
  "traffic_info": {
    "incidents": [...],
    "avg_congestion_level": 0.65,
    "travel_time_without_traffic": 1200,
    "travel_time_with_traffic": 1850,
    "savings_percent": 54
  }
}
```

## Data Flow

```
┌─────────────────┐
│  LTA DataMall   │
│      APIs       │
└────────┬────────┘
         │ Poll every 1-2 min
         ▼
┌─────────────────┐
│ Traffic Fetcher │
│    (Python)     │
└────────┬────────┘
         │ Process & map
         ▼
┌─────────────────┐     ┌─────────────────┐
│  Redis Cache    │────▶│  PostgreSQL     │
│ (Live Traffic)  │     │  (Historical)   │
└────────┬────────┘     └─────────────────┘
         │
         │ Query during routing
         ▼
┌─────────────────┐
│  Traffic Cost   │
│   Calculator    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐     ┌─────────────────┐
│    Valhalla     │────▶│   Route with    │
│  Routing Engine │     │  Live Traffic   │
└─────────────────┘     └─────────────────┘
```

## Implementation Phases

### Phase 1: Foundation (Week 1-2)
- [ ] Set up LTA DataMall API access
- [ ] Implement traffic data fetcher
- [ ] Set up Redis cache
- [ ] Create OSM to LTA mapping table

### Phase 2: Integration (Week 3-4)
- [ ] Implement traffic cost calculator
- [ ] Build external cost service (Option A)
- [ ] Create modified routing API
- [ ] Test with sample traffic data

### Phase 3: Production (Week 5-6)
- [ ] Optimize Redis queries
- [ ] Add monitoring and alerting
- [ ] Load testing
- [ ] Deploy to production

### Phase 4: Enhancement (Week 7-8)
- [ ] Historical pattern analysis
- [ ] ML-based traffic prediction
- [ ] Implement custom Valhalla costing (Option B)
- [ ] Mobile app integration

## Performance Considerations

**Caching Strategy:**
- Cache routing results with traffic snapshot ID
- Invalidate cache when traffic changes significantly
- Pre-calculate popular routes during low traffic

**Redis Optimization:**
- Use Redis Cluster for high availability
- Implement read replicas
- Use pipelining for batch queries

**Edge Cost Lookup:**
- Pre-load speed data for common corridors
- Use geohashing for spatial queries
- Batch Redis calls during routing

## Monitoring

**Metrics:**
- LTA API response time
- Redis hit rate
- Route calculation time
- Traffic data freshness
- API error rate

**Alerts:**
- LTA API downtime
- Stale traffic data (>5 min)
- Redis memory threshold
- Route calculation timeout

## Example: Route with Live Traffic

```python
# 1. Client requests route
request = {
    "locations": [
        {"lat": 1.3521, "lon": 103.8198},  # Marina Bay
        {"lat": 1.3644, "lon": 103.9915}   # Changi Airport
    ],
    "costing": "auto",
    "traffic_mode": "live"
}

# 2. Fetch base route from Valhalla
base_route = valhalla.route(request)

# 3. Extract edges from route
edges = extract_edges(base_route)

# 4. Query live traffic for each edge
for edge in edges:
    live_cost = redis.get(f"traffic:speeds:{edge.id}")
    edge.cost = calculate_cost(edge.length, live_cost)

# 5. Check for incidents along route
incidents = redis.georadius(
    "traffic:incidents:spatial",
    route.geometry,
    radius=100  # meters
)

# 6. Recalculate if major incidents found
if has_major_incidents(incidents):
    # Re-route avoiding incidents
    modified_request = add_avoid_polygons(request, incidents)
    new_route = valhalla.route(modified_request)
    return new_route

# 7. Return route with traffic metadata
return {
    "route": base_route,
    "traffic": {
        "incidents": incidents,
        "congestion_level": calculate_congestion(edges)
    }
}
```

## References

- [LTA DataMall API Documentation](https://datamall.lta.gov.sg/content/datamall/en/dynamic-data.html)
- [Valhalla Custom Costing](https://valhalla.github.io/valhalla/api/turn-by-turn/api-reference/#costing-models)
- [Redis Geospatial Commands](https://redis.io/commands/geoadd/)

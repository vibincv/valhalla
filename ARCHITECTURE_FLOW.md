# Complete Architecture Flow - File-Level Detail

> **📌 Architecture Update (2026-02-23):**
> - System uses **4 provider interfaces** (not 5)
> - **IExpresswayDetector removed** - expressway detection now internal to EstimateProvider
> - Follows YAGNI principle - simpler, cleaner architecture

---

## 🎯 System Overview

```
User Request
    ↓
Traffic Bridge (FastAPI) - Port 8805
    ↓
Traffic Providers (SOLID Architecture)
    ↓
Traffic Plugin (LTA APIs) - Port 8804
    ↓
Valhalla Routing Engine - Port 8802
    ↓
Response with Traffic-Aware Route
```

---

## 📋 Complete Request Flow (File-by-File)

### **Step 1: User Makes Request**

```http
POST http://localhost:8805/route/live
Content-Type: application/json

{
  "locations": [
    {"lat": 1.3521, "lon": 103.8198},
    {"lat": 1.2897, "lon": 103.8501}
  ],
  "with_traffic": true
}
```

---

### **Step 2: Request Hits FastAPI Endpoint**

**File:** `services/valhalla-traffic-bridge/src/main.py`
- **Line:** 148-184
- **Function:** `route_with_live_traffic()`
- **Responsibilities:**
  - Receives HTTP request
  - Validates request schema
  - Checks `with_traffic` flag
  - Calls route_processor

```python
# services/valhalla-traffic-bridge/src/main.py

@app.post("/route/live", response_model=TrafficRouteResponse)
async def route_with_live_traffic(request: RouteRequest):
    # Check if traffic is disabled
    if not request.with_traffic:
        result = await route_processor.route_without_traffic(request.dict())
        return result

    # Process with traffic
    result = await route_processor.route_with_traffic(request.dict())
    return result
```

---

### **Step 3: Route Processor Orchestrates**

**File:** `services/valhalla-traffic-bridge/src/services/route_processor.py`
- **Function:** `route_with_traffic()`
- **Responsibilities:**
  - Gets base route from Valhalla
  - Extracts route polyline
  - Calls cost calculator for traffic
  - Combines results

```python
# services/valhalla-traffic-bridge/src/services/route_processor.py

class RouteProcessor:
    async def route_with_traffic(self, request: Dict) -> TrafficRouteResponse:
        # 1. Get base route from Valhalla
        base_route = await self._get_valhalla_route(request)

        # 2. Extract polyline
        polyline = base_route["trip"]["legs"][0]["shape"]

        # 3. Calculate traffic cost
        traffic_cost = await self.cost_calculator.calculate_route_traffic_cost(
            polyline=polyline,
            base_time=base_time,
            route_data=base_route
        )

        # 4. Build response
        return TrafficRouteResponse(...)
```

---

### **Step 4: Cost Calculator (Legacy - Being Replaced)**

**File:** `services/valhalla-traffic-bridge/src/services/cost_calculator.py`
- **Class:** `TrafficCostCalculator`
- **Function:** `calculate_route_traffic_cost()`
- **Responsibilities:**
  - Detects expressways
  - Fetches traffic data
  - Combines sources
  - Calculates delays

**⚠️ Note:** This is the OLD monolithic approach. Being replaced by SOLID architecture.

---

### **Step 5: SOLID Architecture (NEW) - Traffic Service**

**File:** `services/valhalla-traffic-bridge/src/application/traffic_service.py`
- **Class:** `TrafficService`
- **Function:** `calculate_traffic_cost()`
- **Responsibilities:**
  - Orchestrates all providers (using dependency injection)
  - Follows Single Responsibility Principle
  - Uses interfaces, not concrete implementations

```python
# services/valhalla-traffic-bridge/src/application/traffic_service.py

class TrafficService:
    def __init__(
        self,
        incident_provider: ITrafficIncidentProvider,
        speed_provider: ITrafficSpeedProvider,
        estimate_provider: ITrafficEstimateProvider,  # Detects expressways internally
        data_combiner: ITrafficDataCombiner,
    ):
        # Dependency injection - 4 dependencies (reduced from 5)
        self._incident_provider = incident_provider
        self._speed_provider = speed_provider
        self._estimate_provider = estimate_provider  # Handles expressway detection
        self._data_combiner = data_combiner

    async def calculate_traffic_cost(self, polyline, base_time, route_data):
        # Step 1: Fetch incidents
        incidents = await self._incident_provider.get_incidents(polyline)

        # Step 2: Detect expressways
        expressways = self._expressway_detector.detect_expressways(route_data)

        # Step 3: Get traffic data
        if expressways:
            expressway_info = await self._estimate_provider.get_estimates(expressways)
            speed_info = await self._speed_provider.get_speeds(route_data)
            combined = self._data_combiner.combine_sources(...)
        else:
            combined = await self._speed_provider.get_speeds(route_data)

        # Step 4: Calculate delays
        delay = self._calculate_incident_delay(incidents, base_time)
        # ...
```

---

## 🏗️ SOLID Architecture - File Structure

### **Domain Layer (Interfaces)**

**File:** `services/valhalla-traffic-bridge/src/domain/interfaces.py`
- **What:** Abstract interfaces (contracts)
- **Why:** Dependency Inversion Principle
- **Contains:**

```python
# 4 Core Interfaces (reduced from 5 - IExpresswayDetector removed)

class ITrafficIncidentProvider(ABC):
    """Interface for incident providers"""
    @abstractmethod
    async def get_incidents(self, polyline: str) -> List[Dict]:
        pass

class ITrafficSpeedProvider(ABC):
    """Interface for speed providers"""
    @abstractmethod
    async def get_speeds(self, route_data: Dict) -> Dict:
        pass

class ITrafficEstimateProvider(ABC):
    """
    Interface for travel time estimates.
    Providers handle expressway/highway detection internally.
    """
    @abstractmethod
    async def get_estimates(self, route_data: Dict) -> Dict:
        # Detects expressways/highways internally
        # Returns estimates for detected segments
        pass

class ITrafficDataCombiner(ABC):
    """Interface for combining data sources"""
    @abstractmethod
    def combine_sources(self, expressway_info, speed_info, route_data) -> Dict:
        pass
```

**Note:** The `IExpresswayDetector` interface was removed (over-engineered). Expressway detection is now handled internally by each `ITrafficEstimateProvider` implementation as a private method.

---

### **Infrastructure Layer (Implementations)**

#### **Singapore Incident Provider**
**File:** `services/valhalla-traffic-bridge/src/infrastructure/providers/singapore/incident_provider.py`
- **Class:** `SingaporeIncidentProvider`
- **Implements:** `ITrafficIncidentProvider`
- **Responsibilities:**
  - Fetches incidents from traffic-plugin
  - Converts to standard format
  - Maps severity levels

```python
class SingaporeIncidentProvider(ITrafficIncidentProvider):
    async def get_incidents(self, polyline: str) -> List[Dict]:
        response = await self._client.post(
            f"{self.traffic_api_url}/traffic/incidents/along-route",
            json={"polyline": polyline}
        )
        # Returns standardized incident format
```

---

#### **Singapore Speed Provider**
**File:** `services/valhalla-traffic-bridge/src/infrastructure/providers/singapore/speed_provider.py`
- **Class:** `SingaporeSpeedProvider`
- **Implements:** `ITrafficSpeedProvider`
- **Responsibilities:**
  - Fetches speed bands from LTA
  - Matches roads by name
  - Queries OSM-LTA mapping database
  - Calculates average speeds

```python
class SingaporeSpeedProvider(ITrafficSpeedProvider):
    async def get_speeds(self, route_data: Dict) -> Dict:
        # Extract road names from route
        road_names = self._extract_road_names(route_data)

        # Match to LTA speed data via database
        speed_info = await self._match_by_road_names(road_names)

        # Return speed factor + congestion level
```

---

#### **Singapore Estimate Provider**
**File:** `services/valhalla-traffic-bridge/src/infrastructure/providers/singapore/estimate_provider.py`
- **Class:** `SingaporeEstimateProvider`
- **Implements:** `ITrafficEstimateProvider`
- **Responsibilities:**
  - Fetches expressway estimates from LTA
  - Matches segments to route
  - Returns travel times

```python
class SingaporeEstimateProvider(ITrafficEstimateProvider):
    async def get_estimates(self, segments: List[Dict]) -> Dict:
        # Fetch all expressway estimates
        response = await self._client.get(
            f"{self.traffic_api_url}/api/v1/traffic/expressway-estimates"
        )

        # Match our segments to LTA data
        # Return total time
```

---

~~#### **Singapore Expressway Detector** (REMOVED - See note below)~~
**Previous File:** ~~`expressway_detector.py`~~ **DELETED**

**Refactored Into:** `estimate_provider.py` as private method `_detect_expressways()`

**Reason:** Over-engineered interface for single-use case (YAGNI principle violation)
- Only EstimateProvider needed expressway detection
- No other provider required it
- Reduced interfaces from 5 to 4
- Detection logic now encapsulated with the provider that uses it

---

#### **Singapore Data Combiner**
**File:** `services/valhalla-traffic-bridge/src/infrastructure/providers/singapore/data_combiner.py`
- **Class:** `SingaporeDataCombiner`
- **Implements:** `ITrafficDataCombiner`
- **Responsibilities:**
  - Combines expressway estimates with speed bands
  - Uses distance-weighted average
  - Calculates confidence scores

```python
class SingaporeDataCombiner(ITrafficDataCombiner):
    def combine_sources(self, expressway_info, speed_info, route_data) -> Dict:
        # Calculate expressway vs regular road ratio
        # Weight by distance
        # Return combined speed factor
```

---

### **Factory (Dependency Injection)**

**File:** `services/valhalla-traffic-bridge/src/infrastructure/factory.py`
- **Class:** `TrafficProviderFactory`
- **Responsibilities:**
  - Creates region-specific services
  - Wires dependencies
  - Follows Open/Closed Principle

```python
class TrafficProviderFactory:
    PROVIDERS = {
        "singapore": {
            "incident": SingaporeIncidentProvider,
            "speed": SingaporeSpeedProvider,
            "estimate": SingaporeEstimateProvider,  # Now includes expressway detection
            "data_combiner": SingaporeDataCombiner,
        },
        # To add New York, just add 4 providers (not 5!):
        # "newyork": {
        #     "incident": NewYorkIncidentProvider,
        #     "speed": NewYorkSpeedProvider,
        #     "estimate": NewYorkEstimateProvider,  # Highway detection built-in
        #     "data_combiner": NewYorkDataCombiner,
        # }
    }

    @classmethod
    def create_traffic_service(cls, region: str, traffic_api_url: str):
        # Create all providers
        # Inject into TrafficService
        # Return ready-to-use service
```

---

## 🔄 Traffic Plugin Flow (LTA API Integration)

### **Entry Point**

**File:** `services/routing-plugins/traffic-plugin/src/main.py`
- **Port:** 8804
- **Responsibilities:**
  - Fetches data from LTA every 5 minutes
  - Stores in Redis cache
  - Stores in PostgreSQL history
  - Exposes REST endpoints

```python
# services/routing-plugins/traffic-plugin/src/main.py

async def fetch_and_cache_traffic_data():
    # Fetch incidents from LTA
    incidents = await lta_client.fetch_incidents()
    cache.store_incidents(incidents)

    # Fetch speed bands from LTA
    speed_bands = await lta_client.fetch_speed_bands()
    cache.store_speed_bands(speed_bands)

    # Fetch travel times from LTA
    travel_times = await lta_client.fetch_travel_times()
    cache.store_travel_times(travel_times)
```

---

### **LTA Client**

**File:** `services/routing-plugins/traffic-plugin/src/lta_client.py`
- **Class:** `LTATrafficClient`
- **Responsibilities:**
  - Calls LTA DataMall APIs
  - Handles authentication (API key)
  - Parses responses

```python
class LTATrafficClient:
    async def fetch_incidents(self):
        response = await self._client.get(
            "http://datamall2.mytransport.sg/ltaodataservice/TrafficIncidents",
            headers={"AccountKey": self.api_key}
        )
        return response.json()["value"]
```

---

### **Sub-Plugins (Endpoints)**

#### **Incidents Router**
**File:** `services/routing-plugins/traffic-plugin/src/plugins/incidents/router.py`
- **Endpoints:**
  - `GET /api/v1/traffic/incidents` - All incidents
  - `POST /api/v1/traffic/impact` - Incidents along route

---

#### **Speed Bands Router**
**File:** `services/routing-plugins/traffic-plugin/src/plugins/speed_bands/router.py`
- **Endpoints:**
  - `GET /api/v1/traffic/speed-bands` - All 500 roads
  - `POST /api/v1/traffic/speed-factor` - Speed for specific road
  - `GET /api/v1/traffic/summary` - Overall congestion

```python
@router.get("/api/v1/traffic/speed-bands", response_model=SpeedBandListResponse)
def get_speed_bands():
    raw = cache.get_speed_bands()  # From Redis
    speed_bands = [TrafficSpeedBand(...) for band in raw]
    return SpeedBandListResponse(...)
```

---

#### **Travel Times Router**
**File:** `services/routing-plugins/traffic-plugin/src/plugins/travel_times/router.py`
- **Endpoints:**
  - `GET /api/v1/traffic/travel-times` - All 192 segments
  - `GET /api/v1/traffic/travel-times/{name}` - Specific expressway
  - `POST /api/v1/traffic/travel-times/estimate` - Estimate for route

```python
@router.get("/api/v1/traffic/travel-times", response_model=TravelTimeListResponse)
def get_all_travel_times():
    raw = cache.get_travel_times()  # From Redis
    travel_times = [ExpresswayTravelTime(...) for seg in raw]
    return TravelTimeListResponse(...)
```

---

### **Cache Layer**

**File:** `services/routing-plugins/traffic-plugin/src/cache.py`
- **Responsibilities:**
  - Redis connection management
  - 5-minute TTL for all data
  - Get/Set operations

```python
# services/routing-plugins/traffic-plugin/src/cache.py

def store_incidents(incidents: List[Dict]):
    redis_client.setex("traffic:incidents", 300, json.dumps(incidents))

def get_incidents() -> List[Dict]:
    data = redis_client.get("traffic:incidents")
    return json.loads(data) if data else []
```

---

### **Database Layer**

**File:** `services/routing-plugins/traffic-plugin/src/database.py`
- **Tables:**
  - `osm_lta_road_mappings` - OSM ↔ LTA road name mapping
  - `traffic_speed_bands_history` - Historical speed data
  - `traffic_incidents_history` - Historical incidents
  - `traffic_travel_times_history` - Historical expressway times

```python
# services/routing-plugins/traffic-plugin/src/database.py

class OSMLTARoadMapping(Base):
    __tablename__ = "osm_lta_road_mappings"

    osm_way_id = Column(BigInteger, primary_key=True)
    osm_road_name = Column(String)
    lta_road_name = Column(String)
    current_speed_kmh = Column(Float)
    # Used for matching route roads to LTA speed data
```

---

## 🎯 Valhalla Integration

**File:** Valhalla runs in Docker container
- **Port:** 8802
- **Responsibilities:**
  - Core routing engine
  - Loads 735 pre-generated tiles
  - Returns base routes (without traffic)

**Tile Location:** `data/valhalla_tiles/` (619 MB, 735 files)

---

## 📊 Data Flow Summary (All Files)

```
┌─────────────────────────────────────────────────────────────┐
│ 1. USER REQUEST                                             │
│    → POST http://localhost:8805/route/live                  │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 2. TRAFFIC BRIDGE - FastAPI Entry Point                     │
│    File: services/valhalla-traffic-bridge/src/main.py       │
│    Function: route_with_live_traffic()                      │
│    Line: 148                                                 │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 3. ROUTE PROCESSOR - Orchestration                          │
│    File: src/services/route_processor.py                    │
│    Function: route_with_traffic()                           │
│    • Gets base route from Valhalla                          │
│    • Calls cost calculator                                  │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 4. TRAFFIC SERVICE (SOLID) - Business Logic                 │
│    File: src/application/traffic_service.py                 │
│    Function: calculate_traffic_cost()                       │
│    Uses 4 interfaces (simplified from 5):                   │
│    • ITrafficIncidentProvider (interface)                   │
│    • ITrafficSpeedProvider (interface)                      │
│    • ITrafficEstimateProvider (interface - detects expwy)   │
│    • ITrafficDataCombiner (interface)                       │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 5. SINGAPORE PROVIDERS - Concrete Implementations           │
│    ┌──────────────────────────────────────────────────────┐│
│    │ SingaporeIncidentProvider                            ││
│    │ File: infrastructure/providers/singapore/            ││
│    │       incident_provider.py                           ││
│    │ → Calls: http://traffic-plugin:8804/incidents        ││
│    └──────────────────────────────────────────────────────┘│
│    ┌──────────────────────────────────────────────────────┐│
│    │ SingaporeSpeedProvider                               ││
│    │ File: infrastructure/providers/singapore/            ││
│    │       speed_provider.py                              ││
│    │ → Queries: PostgreSQL OSM-LTA mappings               ││
│    │ → Calls: http://traffic-plugin:8804/speed-bands      ││
│    └──────────────────────────────────────────────────────┘│
│    ┌──────────────────────────────────────────────────────┐│
│    │ SingaporeEstimateProvider                            ││
│    │ File: infrastructure/providers/singapore/            ││
│    │       estimate_provider.py                           ││
│    │ → Calls: http://traffic-plugin:8804/travel-times     ││
│    │ → Detects: AYE, BKE, CTE, ECP, KJE, PIE, SLE, TPE   ││
│    │   (expressway detection now internal - refactored)   ││
│    └──────────────────────────────────────────────────────┘│
│    ┌──────────────────────────────────────────────────────┐│
│    │ SingaporeDataCombiner                                ││
│    │ File: infrastructure/providers/singapore/            ││
│    │       data_combiner.py                               ││
│    │ → Combines expressway + speed data                   ││
│    └──────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 6. TRAFFIC PLUGIN - LTA API Integration                     │
│    File: services/routing-plugins/traffic-plugin/           │
│          src/main.py                                         │
│    Port: 8804                                                │
│                                                              │
│    ┌──────────────────────────────────────────────────────┐│
│    │ Incidents Router                                     ││
│    │ File: src/plugins/incidents/router.py               ││
│    │ GET /api/v1/traffic/incidents                        ││
│    │ → Returns: Redis cache (19 incidents)               ││
│    └──────────────────────────────────────────────────────┘│
│    ┌──────────────────────────────────────────────────────┐│
│    │ Speed Bands Router                                   ││
│    │ File: src/plugins/speed_bands/router.py             ││
│    │ GET /api/v1/traffic/speed-bands                      ││
│    │ → Returns: Redis cache (500 roads)                  ││
│    └──────────────────────────────────────────────────────┘│
│    ┌──────────────────────────────────────────────────────┐│
│    │ Travel Times Router                                  ││
│    │ File: src/plugins/travel_times/router.py            ││
│    │ GET /api/v1/traffic/travel-times                     ││
│    │ → Returns: Redis cache (192 segments)               ││
│    └──────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 7. LTA CLIENT - External API Calls                          │
│    File: services/routing-plugins/traffic-plugin/           │
│          src/lta_client.py                                   │
│                                                              │
│    → GET https://datamall2.mytransport.sg/ltaodataservice/  │
│       TrafficIncidents                                       │
│    → GET ...TrafficSpeedBands                               │
│    → GET ...EstTravelTimes                                  │
│                                                              │
│    Auth: AccountKey header (LTA API key)                    │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 8. CACHE LAYER - Redis                                      │
│    File: services/routing-plugins/traffic-plugin/           │
│          src/cache.py                                        │
│    Port: 6380                                                │
│                                                              │
│    Keys:                                                     │
│    • traffic:incidents (TTL: 300s)                          │
│    • traffic:speed_bands (TTL: 300s)                        │
│    • traffic:travel_times (TTL: 300s)                       │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 9. DATABASE - PostgreSQL                                     │
│    File: services/routing-plugins/traffic-plugin/           │
│          src/database.py                                     │
│    Port: 5434                                                │
│                                                              │
│    Tables:                                                   │
│    • osm_lta_road_mappings (road name matching)            │
│    • traffic_speed_bands_history                            │
│    • traffic_incidents_history                              │
│    • traffic_travel_times_history                           │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 10. VALHALLA - Routing Engine                               │
│     Docker Container                                         │
│     Port: 8802                                               │
│                                                              │
│     GET /route                                               │
│     • Reads: data/valhalla_tiles/ (735 tiles, 619 MB)      │
│     • Returns: Base route with maneuvers                    │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 11. RESPONSE ASSEMBLY                                        │
│     File: src/services/route_processor.py                   │
│                                                              │
│     Combines:                                                │
│     • Valhalla route (trip, legs, maneuvers)                │
│     • Traffic info (delays, confidence, sources)            │
│     • Incidents list                                         │
│                                                              │
│     Returns: TrafficRouteResponse                           │
└─────────────────────────────────────────────────────────────┘
                            ↓
                      JSON RESPONSE
```

---

## 📁 Complete File Directory

### **Traffic Bridge Service**

```
services/valhalla-traffic-bridge/
├── src/
│   ├── main.py                           # FastAPI app, endpoints
│   ├── config.py                         # Settings
│   ├── models.py                         # Request/Response schemas
│   │
│   ├── domain/                           # SOLID - Domain Layer
│   │   ├── __init__.py
│   │   └── interfaces.py                 # 5 abstract interfaces
│   │
│   ├── application/                      # SOLID - Application Layer
│   │   ├── __init__.py
│   │   └── traffic_service.py           # Orchestrates providers
│   │
│   ├── infrastructure/                   # SOLID - Infrastructure Layer
│   │   ├── __init__.py
│   │   ├── factory.py                   # Dependency injection factory
│   │   └── providers/
│   │       └── singapore/
│   │           ├── __init__.py
│   │           ├── incident_provider.py  # LTA incidents
│   │           ├── speed_provider.py     # LTA speed bands
│   │           ├── estimate_provider.py  # LTA travel times
│   │           ├── expressway_detector.py # SG expressways
│   │           └── data_combiner.py      # Combine sources
│   │
│   └── services/                         # Legacy (pre-SOLID)
│       ├── route_processor.py            # Route orchestration
│       ├── cost_calculator.py            # Traffic cost calculation
│       └── speed_lookup.py               # Speed matching
│
├── Dockerfile
├── requirements.txt
└── SOLID_REFACTORING.md
```

### **Traffic Plugin Service**

```
services/routing-plugins/traffic-plugin/
├── src/
│   ├── main.py                           # FastAPI app, data fetcher
│   ├── config.py                         # Settings
│   ├── models.py                         # Data models (fixed!)
│   ├── lta_client.py                     # LTA API client
│   ├── cache.py                          # Redis operations
│   ├── database.py                       # PostgreSQL tables
│   │
│   ├── plugins/
│   │   ├── incidents/
│   │   │   └── router.py                 # Incidents endpoints
│   │   ├── speed_bands/
│   │   │   └── router.py                 # Speed bands endpoints
│   │   └── travel_times/
│   │       └── router.py                 # Travel times endpoints
│   │
│   └── services/
│       ├── historical_data.py            # Store to PostgreSQL
│       └── speed_analyzer.py             # Speed calculations
│
├── Dockerfile
└── requirements.txt
```

---

## 🎯 Key Files Doing What

| File | Responsibility | Lines of Code |
|------|----------------|---------------|
| **main.py** (traffic-bridge) | HTTP endpoints, FastAPI app | ~400 |
| **traffic_service.py** | SOLID orchestration | ~150 |
| **interfaces.py** | 5 abstract interfaces | ~120 |
| **incident_provider.py** | Fetch incidents from LTA | ~70 |
| **speed_provider.py** | Fetch/match speed bands | ~180 |
| **estimate_provider.py** | Fetch expressway estimates | ~110 |
| **expressway_detector.py** | Detect SG expressways | ~80 |
| **data_combiner.py** | Combine traffic sources | ~120 |
| **factory.py** | Dependency injection | ~100 |
| **main.py** (traffic-plugin) | LTA data fetcher | ~300 |
| **lta_client.py** | Call LTA APIs | ~200 |
| **cache.py** | Redis operations | ~100 |
| **database.py** | PostgreSQL models | ~150 |

**Total SOLID Architecture:** ~1,280 lines of clean, maintainable code

---

## ✅ SOLID Principles Applied

| Principle | File(s) | How |
|-----------|---------|-----|
| **Single Responsibility** | All providers | Each has one job |
| **Open/Closed** | factory.py | Add regions without modification |
| **Liskov Substitution** | All providers | Swap implementations freely |
| **Interface Segregation** | interfaces.py | Small, focused interfaces |
| **Dependency Inversion** | traffic_service.py | Depends on abstractions |

---

## 🎉 Summary

**Complete architecture with 20+ files working together:**

1. **User request** → main.py (FastAPI)
2. **Route processing** → route_processor.py
3. **Traffic calculation** → traffic_service.py (SOLID)
4. **Data providers** → 5 Singapore implementations
5. **LTA integration** → traffic-plugin (3 sub-plugins)
6. **Caching** → Redis (5-min TTL)
7. **Storage** → PostgreSQL (history + mappings)
8. **Routing** → Valhalla (735 tiles)
9. **Response** → JSON with traffic-aware route

**All following SOLID principles and Clean Architecture!** 🎯

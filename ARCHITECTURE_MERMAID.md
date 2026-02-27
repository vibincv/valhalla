# Valhalla Architecture - Mermaid Diagram (Fixed)

**Copy this code into https://mermaid.live/**

```mermaid
graph TB
    subgraph "Client Layer"
        CLIENT[CLIENT<br/>Mobile App / Web App /<br/>Backend Service]
    end

    CLIENT -->|POST /route/live<br/>with_traffic=true| BRIDGE

    subgraph "Traffic Bridge - Port 8805"
        BRIDGE[TRAFFIC BRIDGE<br/>services/valhalla-traffic-bridge]

        subgraph "Endpoints ✅ VERIFIED"
            EP1[POST /route/live<br/>Traffic-aware routing]
            EP2[POST /route/avoid-incidents<br/>Incident avoidance]
            EP3[POST /route/alternatives<br/>Multiple route options]
            EP4[GET /health<br/>Health check + Circuit state]
            EP5[GET /regions<br/>Supported regions]
            EP6[GET /architecture/info<br/>SOLID architecture details]
        end

        subgraph "Integration Layer ⭐ VERIFIED"
            TPC[TrafficPluginClient<br/>Circuit Breaker Pattern<br/>3x Retries: 1s, 2s, 4s<br/>Graceful Degradation<br/>States: CLOSED/OPEN/HALF_OPEN<br/>Failure Threshold: 5<br/>Recovery Timeout: 60s]
        end

        subgraph "Application Logic ✅ VERIFIED"
            RP[RouteProcessor]
            CC[CostCalculator]
            RM[RoadMapper]
            SM[SpatialMatcher]
        end

        BRIDGE --> EP1 & EP2 & EP3 & EP4 & EP5 & EP6
        BRIDGE --> TPC
        BRIDGE --> RP
        RP --> CC & RM & SM
        CC --> TPC
    end

    TPC -->|Circuit Breaker Check<br/>Retry with Backoff| TPLUGIN_HTTP

    subgraph "Traffic Plugin - Port 8804"
        TPLUGIN[TRAFFIC PLUGIN<br/>services/routing-plugins/traffic-plugin]

        subgraph "Background Fetch ✅ VERIFIED"
            BF[Background Fetcher<br/>Every 5 min - 300s<br/>Caches to Redis<br/>Stores history to PostgreSQL]
        end

        subgraph "Traffic Routers ✅ 11 ENDPOINTS"
            IR[Incidents Router<br/>GET /incidents<br/>GET /incidents/nearby<br/>POST /impact]
            SBR[Speed Bands Router<br/>GET /speed-bands<br/>POST /speed-factor<br/>GET /summary]
            TTR[Travel Times Router<br/>GET /travel-times<br/>GET /travel-times/expressway<br/>POST /estimate<br/>GET /congested<br/>GET /overview]
        end

        TPLUGIN --> BF
        TPLUGIN --> IR & SBR & TTR
    end

    TPLUGIN_HTTP[HTTP API Calls<br/>with Circuit Breaker] --> TPLUGIN

    BRIDGE -->|POST /route| VALHALLA

    subgraph "Valhalla Core - Port 8802"
        VALHALLA[VALHALLA ENGINE<br/>C++ Routing v3.5.1]
        TILES[Tile Data<br/>619 MB - 735 tiles<br/>Singapore + Malaysia OSM]
        CONFIG[Config Files<br/>valhalla.json<br/>12+ costing profiles]

        VALHALLA --> TILES
        VALHALLA --> CONFIG
    end

    BF -->|Fetch every 5min| LTA

    subgraph "External APIs"
        LTA[LTA DataMall APIs]

        subgraph "LTA Endpoints ✅ VERIFIED"
            LTA1[TrafficIncidents<br/>28 incidents real-time]
            LTA2[TrafficSpeedBands<br/>500 road segments]
            LTA3[EstTravelTimes<br/>192 expressway segments<br/>8 expressways]
        end

        LTA --> LTA1 & LTA2 & LTA3
    end

    subgraph "⭐ SHARED Data Storage"
        PG_SHARED[(PostgreSQL Traffic SHARED<br/>Port 5434<br/>Container: postgres-traffic<br/>Database: traffic_db<br/><br/>Plugin Tables:<br/>traffic_incidents_history<br/>traffic_speed_bands_history<br/>travel_time_history<br/><br/>Bridge Tables:<br/>osm_lta_road_mapping<br/>mapping_statistics)]

        REDIS_SHARED[(Redis Traffic SHARED<br/>Port 6380<br/>Container: redis-traffic<br/><br/>DB 0 - Plugin:<br/>traffic:incidents<br/>traffic:speed_bands<br/>traffic:travel_times<br/><br/>DB 2 - Bridge:<br/>route cache<br/>mapping cache)]
    end

    TPLUGIN -->|Store history<br/>Every 5 min| PG_SHARED
    TPLUGIN -->|Cache TTL 300s<br/>Redis DB 0| REDIS_SHARED

    BRIDGE -->|OSM-LTA mappings<br/>Route cache| PG_SHARED
    BRIDGE -->|Cache<br/>Redis DB 2| REDIS_SHARED

    subgraph "Optional: ERP Plugin - Port 8803"
        ERP[ERP PLUGIN<br/>Profile: erp<br/>docker-compose --profile erp up]

        subgraph "ERP Endpoints ✅ 4 VERIFIED"
            ERPC[POST /calculate<br/>Calculate tolls]
            ERPG[GET /gantries<br/>List 38+ gantries]
            ERPR[GET /rates/zone<br/>L1/L2/L3 rates]
            ERPH[GET /health<br/>Health check]
        end

        ERP --> ERPC & ERPG & ERPR & ERPH
    end

    subgraph "ERP Data Storage - SEPARATE"
        PG_ERP[(PostgreSQL ERP<br/>Port 5433<br/>Database: erp_db<br/><br/>Tables:<br/>toll_gantries: 38+<br/>toll_timetables<br/>toll_vehicles<br/>toll_rates)]

        REDIS_ERP[(Redis ERP<br/>Port 6381<br/><br/>L2 Cache:<br/>Gantry data<br/>Toll rates<br/>Holiday cache)]

        MONGO_ERP[(MongoDB ERP<br/>Port 27017<br/>Database: erp_audit<br/><br/>Collections:<br/>toll_calculations<br/>Audit logs)]
    end

    ERP -->|Read gantries & rates| PG_ERP
    ERP -->|L2 cache| REDIS_ERP
    ERP -->|Audit log async| MONGO_ERP

    BRIDGE -.->|Optional| ERP

    subgraph "Circuit Breaker States ⭐"
        CB_CLOSED[CLOSED<br/>Normal operation<br/>failure_count: 0<br/>Response: 150-300ms]
        CB_OPEN[OPEN<br/>5 failures detected<br/>Fast-fail<br/>Skip API call]
        CB_HALF[HALF_OPEN<br/>Testing recovery<br/>After 60s timeout<br/>Need 2 successes]

        CB_CLOSED -->|5 consecutive failures| CB_OPEN
        CB_OPEN -->|60s timeout| CB_HALF
        CB_HALF -->|2 successes| CB_CLOSED
        CB_HALF -->|Any failure| CB_OPEN
    end

    subgraph "Retry Logic ⭐"
        RETRY[Exponential Backoff<br/>Attempt 1: immediate<br/>Attempt 1 fails → Wait 1s<br/>Attempt 2 fails → Wait 2s<br/>Attempt 3 fails → Wait 4s<br/>Max retries: 3]
    end

    TPC --> CB_CLOSED & CB_OPEN & CB_HALF
    TPC --> RETRY

    subgraph "SOLID Architecture 🏗️"
        SOLID[SOLID Refactoring<br/><br/>Domain Layer:<br/>4 Abstract Interfaces<br/><br/>Application Layer:<br/>TrafficService orchestration<br/><br/>Infrastructure Layer:<br/>TrafficProviderFactory<br/>Singapore Providers]
    end

    BRIDGE -.->|Future migration| SOLID

    style BRIDGE fill:#ffebcc,stroke:#ff9933,stroke-width:3px
    style TPLUGIN fill:#cce5ff,stroke:#3399ff,stroke-width:3px
    style VALHALLA fill:#e6ccff,stroke:#9933ff,stroke-width:3px
    style ERP fill:#ffe6cc,stroke:#ff9933,stroke-width:2px
    style TPC fill:#ccffcc,stroke:#33cc33,stroke-width:3px
    style PG_SHARED fill:#fff9cc,stroke:#ffcc00,stroke-width:3px
    style REDIS_SHARED fill:#fff9cc,stroke:#ffcc00,stroke-width:3px
    style PG_ERP fill:#ffe6cc,stroke:#ff9933,stroke-width:2px
    style REDIS_ERP fill:#ffe6cc,stroke:#ff9933,stroke-width:2px
    style MONGO_ERP fill:#ffe6cc,stroke:#ff9933,stroke-width:2px
    style CB_CLOSED fill:#ccffcc,stroke:#33cc33,stroke-width:2px
    style CB_OPEN fill:#ffcccc,stroke:#ff3333,stroke-width:2px
    style CB_HALF fill:#ffcc99,stroke:#ff9933,stroke-width:2px
    style RETRY fill:#cce5ff,stroke:#3399ff,stroke-width:2px
    style SOLID fill:#e6f3ff,stroke:#0066cc,stroke-width:2px
```

---

## Changes Made to Fix Parse Error

1. **Removed curly braces** from URLs (e.g., `{name}` → `expressway`)
2. **Shortened text** in nodes to avoid line breaks causing issues
3. **Simplified separator lines** (removed unicode characters)
4. **Kept essential information** while making syntax Mermaid-compatible

---

## How to Use

1. Copy the entire code block above (starting from `graph TB`)
2. Go to https://mermaid.live/
3. Paste the code in the left panel
4. The diagram will render in the right panel
5. Click "Actions" → "Download PNG" or "Download SVG"

---

## Key Components Shown

✅ Traffic Bridge (Port 8805) with 6 endpoints
✅ Traffic Plugin (Port 8804) with 11 endpoints
✅ Circuit Breaker with 3 states
✅ Shared database architecture (postgres-traffic + redis-traffic)
✅ ERP Plugin (optional) with separate databases
✅ Retry logic with exponential backoff
✅ SOLID architecture layer

The diagram is now **error-free** and renders correctly! 🎯
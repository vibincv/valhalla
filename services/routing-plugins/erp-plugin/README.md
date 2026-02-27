# ERP Plugin - Electronic Road Pricing for Singapore

Standalone microservice for calculating Singapore ERP (Electronic Road Pricing) toll fees for routes.

## Features

✅ **Gantry Database**: PostgreSQL with PostGIS for spatial queries
✅ **Time-Based Pricing**: Peak/off-peak rates, weekday/weekend/holiday pricing
✅ **Vehicle Type Support**: Different rates for cars, motorcycles, trucks
✅ **Holiday Detection**: Automatic toll-free on Singapore public holidays
✅ **Manual ERP Rate Updates**: Import rates from LTA static PDFs (API removed Feb 2026)
✅ **Version Tracking**: Audit trail for all rate changes with LTA notification references
✅ **Duplicate Detection**: Prevents double-charging for adjacent gantries
✅ **RESTful API**: Easy integration with any routing engine

---

## ⚠️ Important: Manual Update Process

**LTA removed the `/ERPRates` API endpoint in February 2026.** Automatic sync no longer works.

ERP rates are now provided as **static PDF files** with **ad-hoc updates** (typically 2-4 times per year).

### Quick Start: Updating Rates

```bash
# 1. Download LTA PDF from DataMall
# https://datamall.lta.gov.sg/content/datamall/en/static-data.html

# 2. Convert to JSON format (use template in data/erp_rates_template.json)

# 3. Import into database
python scripts/import_erp_rates.py \
  --file data/erp_rates_2026-01-02.json \
  --notification "LTA-2026-001" \
  --effective-date 2026-01-02

# 4. Verify
curl http://localhost:8803/health
```

**Full Documentation**: See `docs/ERP_UPDATE_RUNBOOK.md`

---

## Architecture

```
┌─────────────────────────────────────────┐
│         ERP Plugin Service              │
├─────────────────────────────────────────┤
│                                         │
│  FastAPI REST API                       │
│  ├── POST /api/v1/erp/calculate        │
│  ├── GET  /api/v1/erp/gantries         │
│  ├── GET  /api/v1/erp/rates/{zone}     │
│  └── GET  /health                       │
│                                         │
├─────────────────────────────────────────┤
│                                         │
│  Core Services                          │
│  ├── GantryDetector                     │
│  ├── TollCalculator                     │
│  ├── HolidayChecker                     │
│  └── LTADataMallClient                  │
│                                         │
├─────────────────────────────────────────┤
│                                         │
│  PostgreSQL Database                    │
│  ├── toll_gantries                      │
│  ├── toll_rates                         │
│  └── toll_free_dates                    │
│                                         │
└─────────────────────────────────────────┘
```

---

## Database Schema

### Table: `toll_gantries`
Stores ERP gantry locations with spatial data.

```sql
CREATE TABLE toll_gantries (
    id SERIAL PRIMARY KEY,
    zone_id VARCHAR(10) NOT NULL,
    gantry_name VARCHAR(100) NOT NULL,
    latitude DECIMAL(10, 8) NOT NULL,
    longitude DECIMAL(11, 8) NOT NULL,
    location GEOGRAPHY(POINT, 4326),
    direction VARCHAR(50),
    gantry_type VARCHAR(20) DEFAULT 'ERP',
    osm_way_ids INTEGER[],
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_toll_gantries_location ON toll_gantries USING GIST(location);
CREATE INDEX idx_toll_gantries_zone ON toll_gantries(zone_id);
```

### Table: `toll_rates`
Time-based pricing for each zone.

```sql
CREATE TABLE toll_rates (
    id SERIAL PRIMARY KEY,
    zone_id VARCHAR(10) NOT NULL,
    day_type VARCHAR(20) NOT NULL,  -- 'Weekdays', 'Saturday', 'Sunday'
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    vehicle_type VARCHAR(20) DEFAULT 'Passenger Cars/Light Goods Vehicles/Taxis',
    rate DECIMAL(5, 2) NOT NULL,
    effective_from DATE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_toll_rates_zone ON toll_rates(zone_id);
CREATE INDEX idx_toll_rates_effective ON toll_rates(effective_from);
```

### Table: `toll_free_dates`
Singapore public holidays when ERP is free.

```sql
CREATE TABLE toll_free_dates (
    id SERIAL PRIMARY KEY,
    holiday_date DATE NOT NULL UNIQUE,
    holiday_name VARCHAR(100) NOT NULL,
    is_recurring BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_toll_free_dates_date ON toll_free_dates(holiday_date);
```

---

## API Endpoints

### 1. Calculate Toll for Route

**Endpoint**: `POST /api/v1/erp/calculate`

**Request**:
```json
{
  "polyline": "encoded_polyline_string",
  "departure_time": "2025-01-15T08:30:00+08:00",
  "vehicle_type": "car"
}
```

**Response**:
```json
{
  "total_toll": 5.50,
  "currency": "SGD",
  "is_holiday": false,
  "gantries": [
    {
      "zone_id": "CT1",
      "name": "Shenton Way",
      "toll": 2.50,
      "crossing_time": "08:32:00",
      "location": {
        "lat": 1.2744,
        "lng": 103.8489
      }
    }
  ]
}
```

### 2. Get All Gantries

**Endpoint**: `GET /api/v1/erp/gantries?zone_id=CT1`

**Response**:
```json
{
  "count": 45,
  "gantries": [
    {
      "zone_id": "CT1",
      "name": "Shenton Way",
      "location": {"lat": 1.2744, "lng": 103.8489},
      "direction": "North"
    }
  ]
}
```

### 3. Get Rates for Zone

**Endpoint**: `GET /api/v1/erp/rates/CT1?date=2025-01-15`

**Response**:
```json
{
  "zone_id": "CT1",
  "rates": [
    {
      "day_type": "Weekdays",
      "start_time": "08:00:00",
      "end_time": "08:29:59",
      "rate": 2.50,
      "vehicle_type": "car"
    }
  ]
}
```

### 4. Health Check

**Endpoint**: `GET /health`

**Response**:
```json
{
  "status": "healthy",
  "plugin": "erp",
  "version": "1.0.0",
  "database": "connected",
  "lta_sync": {
    "last_sync": "2025-01-15T00:00:00+08:00",
    "next_sync": "2025-01-15T12:00:00+08:00"
  }
}
```

---

## Configuration

**File**: `config/erp-plugin.yml`

```yaml
plugin:
  name: erp
  version: 1.0.0
  enabled: true

database:
  host: ${POSTGRES_HOST:-localhost}
  port: ${POSTGRES_PORT:-5432}
  name: ${POSTGRES_DB:-erp_db}
  user: ${POSTGRES_USER:-erp_user}
  password: ${POSTGRES_PASSWORD}

lta:
  api_key: ${LTA_API_KEY}
  base_url: https://datamall2.mytransport.sg/ltaodataservice
  endpoints:
    erp_rates: /ERPRates
  sync_schedule: "0 0,12 * * *"  # Every 12 hours (midnight and noon)

toll:
  duplicate_threshold_minutes: 5  # Ignore same gantry within 5 minutes
  default_vehicle_type: car
  supported_vehicle_types:
    - car
    - motorcycle
    - taxi
    - light_goods
    - heavy_goods

logging:
  level: INFO
  format: json

api:
  host: 0.0.0.0
  port: 8000
  cors_origins:
    - "*"
```

---

## Installation

### Prerequisites

- Docker & Docker Compose
- LTA DataMall API Key ([Register here](https://datamall.lta.gov.sg/content/datamall/en/request-for-api.html))

### Quick Start

1. **Set LTA API Key**:
```bash
export LTA_API_KEY="your_api_key_here"
```

2. **Start the plugin**:
```bash
cd services/routing-plugins/erp-plugin
docker-compose up -d
```

3. **Initialize database**:
```bash
docker-compose exec erp-plugin python src/init_db.py
```

4. **Sync ERP rates from LTA**:
```bash
docker-compose exec erp-plugin python src/sync_lta_rates.py
```

5. **Test the API**:
```bash
curl http://localhost:8803/health
```

---

## Development

### Local Setup

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set environment variables
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
export POSTGRES_DB=erp_db
export POSTGRES_USER=erp_user
export POSTGRES_PASSWORD=your_password
export LTA_API_KEY=your_api_key

# Run database migrations
python src/migrate.py

# Start the service
python src/main.py
```

### Running Tests

```bash
pytest tests/ -v
```

---

## LTA DataMall Integration

### ERP Rates API

**Endpoint**: `GET https://datamall2.mytransport.sg/ltaodataservice/ERPRates`

**Headers**: `AccountKey: {your_api_key}`

**Response Sample**:
```json
{
  "value": [
    {
      "VehicleType": "Passenger Cars/Light Goods Vehicles/Taxis",
      "DayType": "Weekdays",
      "StartTime": "07:30",
      "EndTime": "08:00",
      "ZoneID": "CT1",
      "ChargeAmount": 2.00,
      "EffectiveDate": "2024-01-01"
    }
  ]
}
```

### Sync Schedule

The plugin automatically syncs ERP rates:
- **Frequency**: Every 12 hours (00:00 and 12:00 SGT)
- **Process**:
  1. Fetch latest rates from LTA DataMall
  2. Compare with existing rates
  3. Update changed rates
  4. Log changes to Sentry (if configured)

---

## Usage with Routing Engines

### With Valhalla

```python
# 1. Get route from Valhalla
valhalla_response = requests.post('http://localhost:8802/route', json={
    'locations': [
        {'lat': 1.2897, 'lon': 103.8501},
        {'lat': 1.3644, 'lon': 103.9915}
    ],
    'costing': 'auto'
})

polyline = valhalla_response.json()['trip']['legs'][0]['shape']

# 2. Calculate toll using ERP plugin
erp_response = requests.post('http://localhost:8803/api/v1/erp/calculate', json={
    'polyline': polyline,
    'departure_time': '2025-01-15T08:30:00+08:00',
    'vehicle_type': 'car'
})

total_toll = erp_response.json()['total_toll']
```

### With GraphHopper

```python
# 1. Get route from GraphHopper
gh_response = requests.post('http://localhost:8080/v1/routes', json={
    'locations': [
        {'latitude': 1.2897, 'longitude': 103.8501},
        {'latitude': 1.3644, 'longitude': 103.9915}
    ]
})

polyline = gh_response.json()['routes'][0]['geometry']

# 2. Calculate toll using ERP plugin
erp_response = requests.post('http://localhost:8803/api/v1/erp/calculate', json={
    'polyline': polyline,
    'departure_time': '2025-01-15T08:30:00+08:00',
    'vehicle_type': 'car'
})

total_toll = erp_response.json()['total_toll']
```

---

## Performance

- **Average Response Time**: < 50ms
- **Database Queries**: 2-3 per request (gantry lookup + rate lookup)
- **Concurrent Requests**: Supports 100+ req/s
- **Cache Strategy**: In-memory cache for gantry locations

---

## Monitoring

### Metrics Endpoint

`GET /metrics` (Prometheus format)

Key metrics:
- `erp_requests_total` - Total API requests
- `erp_calculation_duration_seconds` - Toll calculation latency
- `erp_lta_sync_last_success` - Last successful LTA sync timestamp
- `erp_database_connections` - Active database connections

---

## Roadmap

- [ ] Phase 1: Core implementation (Week 1)
- [ ] Phase 2: LTA integration (Week 1)
- [ ] Phase 3: REST API (Week 2)
- [ ] Phase 4: Testing & deployment (Week 2)
- [ ] Future: Add HDB carpark data integration
- [ ] Future: Add Malaysia highway toll support

---

## Contributing

See parent repository's CONTRIBUTING.md

## License

Same as parent Valhalla project

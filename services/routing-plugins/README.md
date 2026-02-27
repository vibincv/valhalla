# Routing Plugins Architecture

This directory contains plugin-based services that enhance routing functionality with real-time data and pricing information.

## Plugin Architecture

Each plugin is an independent microservice that:
- ✅ Has its own database/cache
- ✅ Exposes REST API endpoints
- ✅ Can be enabled/disabled independently
- ✅ Works with ANY routing engine (Valhalla, GraphHopper, etc.)
- ✅ Follows standardized plugin interface

## Available Plugins

### 1. ERP Plugin (Electronic Road Pricing)
**Status**: 🚧 In Development

**Purpose**: Calculate toll fees for Singapore ERP gantries

**Features**:
- Gantry location database
- Time-based pricing (peak/off-peak)
- Vehicle type discrimination
- Holiday toll-free detection
- LTA DataMall API sync (every 12 hours)

**Endpoints**:
- `POST /api/v1/erp/calculate` - Calculate toll for route
- `GET /api/v1/erp/gantries` - List all gantries
- `GET /api/v1/erp/rates/{zone_id}` - Get rates for zone

**Tech Stack**: Python, PostgreSQL, FastAPI, Docker

---

### 2. Traffic Plugin (Coming Soon)
**Status**: 📋 Planned

**Purpose**: Real-time traffic speed overlay for dynamic routing

**Features**:
- LTA TrafficSpeedBands API integration
- Traffic incident detection
- Speed factor calculation
- Redis caching (5-min TTL)

---

### 3. Future Plugins
- Parking fees plugin
- Weather-aware routing plugin
- Road closure plugin
- Fuel price optimization plugin

---

## Plugin Interface Standard

All plugins must implement:

```python
class RoutingPlugin:
    """Base interface for routing plugins"""

    def get_name(self) -> str:
        """Plugin name (e.g., 'erp', 'traffic')"""
        pass

    def get_version(self) -> str:
        """Plugin version (e.g., '1.0.0')"""
        pass

    def initialize(self, config: dict) -> bool:
        """Initialize plugin with configuration"""
        pass

    def health_check(self) -> dict:
        """Return plugin health status"""
        pass

    def get_endpoints(self) -> list:
        """Return list of API endpoints"""
        pass
```

---

## Configuration

Each plugin has its own configuration file:

```yaml
# config/erp-plugin.yml
enabled: true
lta_api_key: ${LTA_API_KEY}
sync_schedule: "0 0,12 * * *"  # Every 12 hours
database:
  host: postgres-erp
  port: 5432
  name: erp_db
```

---

## Docker Compose Integration

```yaml
services:
  erp-plugin:
    build: ./services/routing-plugins/erp-plugin
    ports:
      - "8803:8000"
    environment:
      - LTA_API_KEY=${LTA_API_KEY}
    depends_on:
      - postgres-erp
```

---

## Usage Example

```bash
# Calculate toll for a route
curl -X POST http://localhost:8803/api/v1/erp/calculate \
  -H "Content-Type: application/json" \
  -d '{
    "polyline": "encoded_polyline_here",
    "vehicle_type": "car",
    "departure_time": "2025-01-15T08:30:00+08:00"
  }'

# Response
{
  "total_toll": 5.50,
  "currency": "SGD",
  "gantries": [
    {
      "name": "Shenton Way",
      "zone_id": "CT1",
      "toll": 2.50,
      "time": "08:32:00",
      "location": {"lat": 1.2744, "lng": 103.8489}
    },
    {
      "name": "Bencoolen Street",
      "zone_id": "CT3",
      "toll": 3.00,
      "time": "08:45:00",
      "location": {"lat": 1.3011, "lng": 103.8510}
    }
  ],
  "is_holiday": false
}
```

---

## Development Guidelines

1. **Independence**: Each plugin should be fully independent
2. **Stateless**: Plugins should be stateless where possible
3. **API First**: Design REST API before implementation
4. **Testing**: Include unit tests and integration tests
5. **Documentation**: Document all endpoints with OpenAPI/Swagger
6. **Logging**: Use structured logging (JSON format)
7. **Monitoring**: Expose metrics endpoint (`/metrics`)
8. **Health Check**: Implement `/health` endpoint

---

## Adding a New Plugin

1. Create plugin directory: `services/routing-plugins/{plugin-name}/`
2. Implement plugin interface
3. Create `Dockerfile` and `requirements.txt`
4. Add database migrations if needed
5. Update `docker-compose.yml`
6. Add configuration file
7. Write tests
8. Update this README

---

## License

Same as parent Valhalla project
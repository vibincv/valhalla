# ERP Plugin - Quick Start Guide

Get the ERP plugin up and running in 10 minutes!

## Prerequisites

✅ Docker & Docker Compose installed
✅ LTA DataMall API Key ([Get it here](https://datamall.lta.gov.sg/content/datamall/en/request-for-api.html))

---

## Step 1: Set Environment Variables

Create `.env` file from template:

```bash
cp .env.example .env
```

Edit `.env` and set your LTA API key:

```bash
LTA_API_KEY=your_actual_api_key_here
POSTGRES_PASSWORD=your_secure_password
```

---

## Step 2: Start the Services

```bash
docker-compose up -d
```

This starts:
- PostgreSQL database with PostGIS (port 5433)
- ERP Plugin API (port 8803)

Check logs:
```bash
docker-compose logs -f erp-plugin
```

---

## Step 3: Verify Health

```bash
curl http://localhost:8803/health
```

Expected response:
```json
{
  "status": "healthy",
  "plugin": "erp",
  "version": "1.0.0",
  "database": "connected",
  "lta_sync": {
    "last_sync": null,
    "next_sync": null,
    "status": "pending"
  }
}
```

---

## Step 4: Load Singapore Gantry Data

The database initialization script already loaded 2025 Singapore holidays.

Now you need to:

### Option A: Sync from LTA DataMall (Recommended)

```bash
docker-compose exec erp-plugin python src/sync_lta_rates.py
```

This fetches latest ERP rates from LTA and populates the database.

### Option B: Load Sample Gantry Data

If you have sample gantry location data, load it:

```bash
docker-compose exec postgres-erp psql -U erp_user -d erp_db -f /app/db/seed_gantries.sql
```

---

## Step 5: Test Toll Calculation

### Get Route from Valhalla

```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto"
  }' | jq -r '.trip.legs[0].shape'
```

Save the polyline output.

### Calculate Toll

```bash
curl -X POST http://localhost:8803/api/v1/erp/calculate \
  -H "Content-Type: application/json" \
  -d '{
    "polyline": "YOUR_POLYLINE_HERE",
    "departure_time": "2025-01-15T08:30:00+08:00",
    "vehicle_type": "car"
  }' | jq
```

Expected response:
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
  ],
  "calculation_id": "123e4567-e89b-12d3-a456-426614174000"
}
```

---

## Step 6: Explore API

Visit interactive documentation:

**Swagger UI**: http://localhost:8803/docs
**ReDoc**: http://localhost:8803/redoc

---

## Common Commands

### View Logs
```bash
docker-compose logs -f erp-plugin
```

### Access Database
```bash
docker-compose exec postgres-erp psql -U erp_user -d erp_db
```

### Check Gantries
```bash
curl http://localhost:8803/api/v1/erp/gantries | jq
```

### Get Rates for Zone
```bash
curl http://localhost:8803/api/v1/erp/rates/CT1 | jq
```

### Manual Rate Sync
```bash
docker-compose exec erp-plugin python src/sync_lta_rates.py
```

### Restart Services
```bash
docker-compose restart
```

### Stop Services
```bash
docker-compose down
```

### Clean Everything
```bash
docker-compose down -v  # WARNING: Deletes database!
```

---

## Troubleshooting

### Database Connection Failed

Check if PostgreSQL is running:
```bash
docker-compose ps postgres-erp
```

Check logs:
```bash
docker-compose logs postgres-erp
```

### LTA Sync Failed

1. Verify API key is correct in `.env`
2. Check if LTA DataMall is accessible:
   ```bash
   curl -H "AccountKey: YOUR_KEY" \
     https://datamall2.mytransport.sg/ltaodataservice/ERPRates
   ```
3. Check sync logs in database:
   ```sql
   SELECT * FROM lta_sync_log ORDER BY created_at DESC LIMIT 5;
   ```

### No Gantries Detected

1. Check if gantry data is loaded:
   ```sql
   SELECT COUNT(*) FROM toll_gantries WHERE is_active = true;
   ```
2. If zero, you need to load gantry location data
3. Run LTA sync or load seed data

---

## Next Steps

1. ✅ **Load Real Gantry Data**: Contact LTA or use OSM data to populate gantry locations
2. ✅ **Set Up Scheduler**: Configure cron job for automatic rate sync
3. ✅ **Integrate with Routing**: Use this plugin in your routing service
4. ✅ **Add Monitoring**: Set up Prometheus metrics and Grafana dashboards
5. ✅ **Production Deployment**: Deploy to Kubernetes or cloud platform

---

## Production Checklist

- [ ] Change default passwords
- [ ] Use secrets management (not .env)
- [ ] Enable HTTPS
- [ ] Set up database backups
- [ ] Configure rate limiting
- [ ] Add authentication
- [ ] Set up monitoring and alerts
- [ ] Test failover scenarios
- [ ] Document SLAs

---

## Support

- **Documentation**: See README.md
- **API Docs**: http://localhost:8803/docs
- **Issues**: Create issue in parent repository
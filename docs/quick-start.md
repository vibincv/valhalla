# Valhalla Quick Start Guide

Get your Valhalla routing engine running in 5 minutes!

## Prerequisites Check

Before starting, ensure you have:
- ✅ Docker Desktop installed and running
- ✅ 16GB+ RAM available
- ✅ 10GB+ free disk space
- ✅ Internet connection (for OSM data download)

## Step 1: Start the Service

### Option A: Using PowerShell (Windows - Recommended)

```powershell
cd {basepath}\valhalla
.\scripts\start_service.ps1
```

This script will:
1. Check Docker status
2. Start the Valhalla container
3. Wait for the service to be ready
4. Run a test route

### Option B: Using Docker Compose (Manual)

```bash
cd {basepath}\valhalla
docker-compose up -d
```

Then monitor the logs:
```bash
docker-compose logs -f valhalla
```

**Wait for this message:**
```
[INFO] Tile building complete
[INFO] Starting Valhalla service on port 8002
```

⏱️ **Initial Setup Time:** 30-60 minutes (tile building from OSM data)

## Step 2: Verify Service is Running

### Check Status Endpoint

**PowerShell:**
```powershell
Invoke-RestMethod -Uri "http://localhost:8002/status" -Method Get | ConvertTo-Json
```

**Bash:**
```bash
curl http://localhost:8002/status | python -m json.tool
```

**Expected Response:**
```json
{
  "version": "3.x.x",
  "available_actions": [
    "route",
    "optimized_route",
    "isochrone",
    "sources_to_targets",
    ...
  ]
}
```

## Step 3: Test Your First Route

### Example: Route from Marina Bay to Changi Airport

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{ lat = 1.3521; lon = 103.8198 }
        @{ lat = 1.3644; lon = 103.9915 }
    )
    costing = "auto"
    directions_options = @{
        units = "kilometers"
    }
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Uri "http://localhost:8002/route" -Method Post -Body $body -ContentType "application/json" | ConvertTo-Json
```

**Bash/cURL:**
```bash
curl --request POST \
  --url http://localhost:8002/route \
  --header 'Content-Type: application/json' \
  --data '{
    "locations": [
      {"lat": 1.3521, "lon": 103.8198},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto",
    "directions_options": {
      "units": "kilometers"
    }
  }'
```

**Expected Response:**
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

## Step 4: Run Comprehensive Tests

### Using Python Test Script

```bash
python scripts/test_api.py
```

This will test:
- ✅ Service status
- ✅ Auto routing
- ✅ Bicycle routing
- ✅ Pedestrian routing
- ✅ Isochrone calculation
- ✅ Distance matrix
- ✅ Optimized routes (TSP)

### Using Bash Test Script

```bash
bash scripts/test_routing.sh
```

## Common Commands

### View Logs
```bash
docker-compose logs -f valhalla
```

### Stop Service
```bash
docker-compose stop
```

### Restart Service
```bash
docker-compose restart valhalla
```

### Stop and Remove Everything
```bash
docker-compose down -v
```

### Rebuild from Scratch
```bash
docker-compose down -v
docker-compose up -d
```

## Troubleshooting

### Service Won't Start

**Check Docker is running:**
```bash
docker info
```

**Check container status:**
```bash
docker-compose ps
```

**View detailed logs:**
```bash
docker-compose logs valhalla | tail -100
```

### Tile Building Fails

Common causes:
1. **Insufficient RAM**: Need 16GB+
2. **Disk space**: Need 10GB+
3. **Network issue**: OSM download failed

**Solution:** Check logs and restart:
```bash
docker-compose down -v
docker-compose up -d
```

### API Returns Errors

**Verify service is ready:**
```bash
curl http://localhost:8002/status
```

**Common issues:**
- ⏳ Tiles still building (wait longer)
- 📍 Invalid coordinates (must be in Singapore)
- 🔒 Port 8002 already in use

### Port Already in Use

**Find process using port 8002:**

Windows PowerShell:
```powershell
Get-NetTCPConnection -LocalPort 8002 | Select-Object OwningProcess | ForEach-Object { Get-Process -Id $_.OwningProcess }
```

**Change port in docker-compose.yml:**
```yaml
ports:
  - "8003:8002"  # Use port 8003 instead
```

## Next Steps

### 1. Explore More Routing Options

See `README.md` for:
- Different costing models (truck, motorcycle, etc.)
- Advanced routing parameters
- Isochrone visualization
- Matrix calculations

### 2. Integrate with Your Application

**Python Example:**
```python
import requests

def get_route(start_lat, start_lon, end_lat, end_lon):
    response = requests.post(
        "http://localhost:8002/route",
        json={
            "locations": [
                {"lat": start_lat, "lon": start_lon},
                {"lat": end_lat, "lon": end_lon}
            ],
            "costing": "auto"
        }
    )
    return response.json()

route = get_route(1.3521, 103.8198, 1.3644, 103.9915)
print(f"Distance: {route['trip']['summary']['length']} km")
```

**JavaScript Example:**
```javascript
async function getRoute(startLat, startLon, endLat, endLon) {
  const response = await fetch('http://localhost:8002/route', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      locations: [
        { lat: startLat, lon: startLon },
        { lat: endLat, lon: endLon }
      ],
      costing: 'auto'
    })
  });
  return response.json();
}
```

### 3. Plan Traffic Integration

See `scripts/traffic_integration_architecture.md` for:
- LTA DataMall integration
- Real-time traffic overlay
- Dynamic routing with live data

## Resources

- 📚 [Full Documentation](README.md)
- 🌐 [Valhalla Official Docs](https://valhalla.github.io/valhalla/)
- 🗺️ [API Reference](https://valhalla.github.io/valhalla/api/)
- 🚦 [Traffic Integration Plan](scripts/traffic_integration_architecture.md)

## Support

If you encounter issues:

1. Check logs: `docker-compose logs valhalla`
2. Verify prerequisites (RAM, disk space, Docker)
3. Review troubleshooting section above
4. Check Valhalla GitHub issues

---

**🎉 Ready to route? Your Valhalla instance is now running on http://localhost:8002**

# Local Setup Guide - Run Valhalla on Your Machine

Complete guide to run Valhalla routing engine locally on Windows, macOS, or Linux.

---

## Quick Start (5 Minutes) - Recommended Method

### Prerequisites

**macOS:**
- ✅ macOS 10.15 (Catalina) or later
- ✅ Docker Desktop installed and running
- ✅ 16GB+ RAM
- ✅ 20GB+ free disk space

**Windows:**
- ✅ Windows 10/11
- ✅ Docker Desktop installed and running
- ✅ 16GB+ RAM
- ✅ 20GB+ free disk space

**Linux:**
- ✅ Ubuntu 20.04+ or similar distribution
- ✅ Docker and docker-compose installed
- ✅ 16GB+ RAM
- ✅ 20GB+ free disk space

### Step 1: Start Docker Desktop

**macOS/Linux:**
1. Open Docker Desktop (macOS) or start Docker daemon (Linux)
2. Wait until it shows "Docker is running"
3. Verify: Open Terminal and run `docker --version`

**Windows:**
1. Open Docker Desktop
2. Wait until it shows "Docker Desktop is running"
3. Verify: Open PowerShell and run `docker --version`

### Step 2: Navigate to Project

**macOS/Linux:**
```bash
cd /path/to/valhalla
```

**Windows:**
```powershell
cd C:\path\to\valhalla
```

### Step 3: Start Valhalla (One Command!)

**macOS/Linux:**
```bash
docker-compose up -d
```

**Windows (PowerShell script):**
```powershell
.\start-valhalla.ps1
```

**Windows (docker-compose):**
```powershell
docker-compose up -d
```

**What happens:**
- Checks Docker is running ✓
- Pulls Valhalla Docker image (first time only, ~500MB)
- Downloads Singapore OSM data (~230MB, first time only)
- Builds routing tiles (30-60 min, first time only)
- Starts service on port 8802

**First run:** 45-75 minutes (downloads + tile building)
**Subsequent runs:** <30 seconds (tiles are cached)

### Step 4: Monitor Progress (Optional)

While tiles are building:

```powershell
.\monitor-logs.ps1
```

Press `Ctrl+C` to exit log view.

**Look for this message:**
```
[INFO] Starting Valhalla service on port 8802
```

### Step 5: Test the Service

```powershell
.\test-service.ps1
```

**Expected output:**
```
=====================================
Valhalla Service Test
=====================================

[Test 1] Checking container status...
V Container is running: Up X minutes

[Test 2] Checking service status...
V Service is responding
  Version: 3.5.1
  Available actions: 12

[Test 3] Testing route calculation...
V Route calculated successfully
  Distance: 3.78 km
  Time: 6.1 minutes
  Maneuvers: 11

=====================================
All Tests Passed!
=====================================
```

### Step 6: Use the API

**Service URL:** `http://localhost:8802`

Test in your browser:
```
http://localhost:8802/status
```

Or use curl/PowerShell (see API Examples section below).

---

## Method 1: Docker (Recommended)

### Advantages

✅ **Easiest setup** - One command to start
✅ **Consistent environment** - Works the same everywhere
✅ **No dependencies** - Everything is containerized
✅ **Easy cleanup** - Remove container, no traces left

### Full Commands

#### Start Service

```powershell
# Using PowerShell script (recommended)
.\start-valhalla.ps1

# Or using docker-compose directly
docker-compose up -d
```

#### Monitor Logs

```powershell
# Using PowerShell script
.\monitor-logs.ps1

# Or using docker-compose
docker-compose logs -f valhalla

# Or using docker directly
docker logs -f valhalla-singapore
```

#### Check Status

```powershell
# Using PowerShell script
.\test-service.ps1

# Or using docker-compose
docker-compose ps

# Or check URL
curl http://localhost:8802/status
```

#### Stop Service

```powershell
# Using PowerShell script (keeps container)
.\stop-valhalla.ps1

# Stop and remove container
.\stop-valhalla.ps1 -Remove

# Or using docker-compose
docker-compose stop          # Stop but keep container
docker-compose down          # Stop and remove container
```

#### Restart Service

```powershell
docker-compose restart valhalla

# Or
.\stop-valhalla.ps1
.\start-valhalla.ps1
```

### Configuration

**Port:** 8802 (host) → 8002 (container)

Change port by editing `docker-compose.yml`:
```yaml
ports:
  - "9000:8002"  # Change 9000 to your preferred port
```

### Data Location

All data is stored in the `data/` directory:

```
data/
├── malaysia-singapore-brunei-latest.osm.pbf  # OSM source data
├── valhalla_tiles/                           # Built tiles (619MB)
├── admin_data/                               # Admin boundaries
└── timezone_data/                            # Timezone info
```

### Troubleshooting Docker

#### Issue: Docker not running

```powershell
# Start Docker Desktop manually
# Then verify
docker info
```

#### Issue: Port already in use

```powershell
# Find what's using port 8802
netstat -ano | findstr :8802

# Change port in docker-compose.yml
```

#### Issue: Container won't start

```powershell
# Check logs
docker logs valhalla-singapore

# Remove and recreate
.\stop-valhalla.ps1 -Remove
.\start-valhalla.ps1
```

#### Issue: Tiles not building

```powershell
# Check available resources
docker stats valhalla-singapore

# Increase Docker Desktop resources:
# Settings → Resources → Memory (set to 16GB)
```

---

## Method 2: Native WSL/Linux (Advanced)

### Advantages

✅ **Best performance** - Direct system access
✅ **More control** - Configure everything
✅ **Development friendly** - Easier debugging

### Prerequisites

1. **Windows Subsystem for Linux (WSL2)**
   ```powershell
   # Install WSL2 (PowerShell as Administrator)
   wsl --install
   wsl --set-default-version 2

   # Install Ubuntu
   wsl --install -d Ubuntu
   ```

2. **System Requirements**
   - Ubuntu 20.04+ in WSL2
   - 16GB+ RAM
   - 20GB+ disk space

### Step 1: Open WSL Terminal

```powershell
# Open Ubuntu in WSL
wsl
```

### Step 2: Navigate to Project

```bash
# Adjust the path to match your Windows username
cd /mnt/c/{basepath}/valhalla
```

### Step 3: Install Valhalla from Source

```bash
./scripts/setup/install-valhalla-wsl.sh
```

**What it does:**
- Installs all dependencies (Boost, protobuf, etc.)
- Clones Valhalla from GitHub
- Compiles from source (~15-20 minutes)
- Installs to `/usr/local/bin`
- Verifies installation

**Duration:** 15-20 minutes

### Step 4: Download OSM Data

```bash
./scripts/data/download-singapore.sh
```

**What it does:**
- Downloads Singapore OSM data from Geofabrik
- Verifies MD5 checksum
- Saves to `data/osm/singapore-latest.osm.pbf`

**Duration:** 5-15 minutes (depending on connection)

### Step 5: Build Tiles

```bash
./scripts/data/build-tiles.sh
```

**What it does:**
- Processes OSM data
- Builds routing graph
- Creates tile files
- Builds admin boundaries
- Generates statistics

**Duration:** 5-15 minutes

### Step 6: Start Valhalla Service

```bash
./scripts/run-valhalla-service.sh --background
```

**Options:**
- `--background` - Run in background
- `--port 8002` - Specify port
- `--config path/to/config.json` - Custom config

**Service runs on:** `http://localhost:8002`

### Step 7: Test

```bash
# Check service status
curl http://localhost:8002/status

# Run validation tests
./scripts/validation/validate-routing.sh

# Run performance benchmarks
./scripts/benchmark/run-benchmarks.sh
```

### Stop Native Service

```bash
# Find process
ps aux | grep valhalla_service

# Kill process
pkill valhalla_service

# Or if you have the PID
kill <PID>
```

### Rebuild Tiles (Native)

```bash
# Clean rebuild
./scripts/data/build-tiles.sh --clean

# Or manually
rm -rf data/valhalla_tiles/*
./scripts/data/build-tiles.sh
```

---

## API Usage Examples

### Test 1: Service Status

**PowerShell:**
```powershell
Invoke-RestMethod http://localhost:8802/status | ConvertTo-Json
```

**Curl:**
```bash
curl http://localhost:8802/status
```

**Expected Response:**
```json
{
  "version": "3.5.1",
  "tileset_last_modified": 1234567890,
  "available_actions": [
    "route",
    "optimized_route",
    "isochrone",
    "sources_to_targets",
    "trace_route",
    ...
  ]
}
```

### Test 2: Simple Route

**Route from Marina Bay to Changi Airport**

**PowerShell:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # Marina Bay
        @{lat=1.3644; lon=103.9915}  # Changi Airport
    )
    costing = "auto"
    units = "kilometers"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8802/route" `
    -Method Post `
    -Body $body `
    -ContentType "application/json" | ConvertTo-Json
```

**Curl:**
```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto",
    "units": "kilometers"
  }'
```

**Expected Response:**
```json
{
  "trip": {
    "summary": {
      "length": 22.5,
      "time": 1110,
      "min_lat": 1.2897,
      "max_lat": 1.3644,
      "min_lon": 103.8501,
      "max_lon": 103.9915
    },
    "legs": [...],
    "locations": [...],
    "units": "kilometers"
  }
}
```

### Test 3: Different Vehicle Types

**Motorcycle Route:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}
        @{lat=1.3048; lon=103.8318}
    )
    costing = "motorcycle"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8802/route" `
    -Method Post -Body $body -ContentType "application/json"
```

**Truck Route:**
```powershell
$body = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}
        @{lat=1.3048; lon=103.8318}
    )
    costing = "truck"
    costing_options = @{
        truck = @{
            height = 4.0
            weight = 30.0
            width = 2.5
        }
    }
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Uri "http://localhost:8802/route" `
    -Method Post -Body $body -ContentType "application/json"
```

### Test 4: Multi-Stop Route

**Visit multiple locations:**
```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.2800, "lon": 103.8640},
      {"lat": 1.3048, "lon": 103.8318}
    ],
    "costing": "auto"
  }'
```

### Test 5: Isochrone (Reachability)

**Show area reachable in 10 minutes:**
```bash
curl -X POST http://localhost:8802/isochrone \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501}
    ],
    "costing": "auto",
    "contours": [
      {"time": 5},
      {"time": 10},
      {"time": 15}
    ]
  }'
```

---

## Popular Singapore Test Coordinates

Use these for testing:

| Location | Latitude | Longitude |
|----------|----------|-----------|
| **Marina Bay Sands** | 1.2834 | 103.8607 |
| **Changi Airport** | 1.3644 | 103.9915 |
| **Orchard Road** | 1.3048 | 103.8318 |
| **Raffles Place** | 1.2897 | 103.8501 |
| **Sentosa** | 1.2494 | 103.8303 |
| **Gardens by the Bay** | 1.2816 | 103.8636 |
| **Singapore Zoo** | 1.4043 | 103.7930 |
| **Jurong East** | 1.3329 | 103.7436 |
| **Woodlands** | 1.4382 | 103.7891 |
| **Tampines** | 1.3496 | 103.9568 |

---

## Python Integration

### Install Dependencies

```bash
pip install requests
```

### Example Script

```python
import requests
import json

# Service URL
VALHALLA_URL = "http://localhost:8802"

# Test 1: Check status
response = requests.get(f"{VALHALLA_URL}/status")
print("Status:", response.json())

# Test 2: Calculate route
route_request = {
    "locations": [
        {"lat": 1.2897, "lon": 103.8501},  # Marina Bay
        {"lat": 1.3644, "lon": 103.9915}   # Changi Airport
    ],
    "costing": "auto",
    "units": "kilometers"
}

response = requests.post(
    f"{VALHALLA_URL}/route",
    json=route_request
)

route = response.json()
distance = route['trip']['summary']['length']
time = route['trip']['summary']['time'] / 60  # Convert to minutes

print(f"Distance: {distance:.2f} km")
print(f"Time: {time:.1f} minutes")

# Print turn-by-turn directions
for leg in route['trip']['legs']:
    for maneuver in leg['maneuvers']:
        instruction = maneuver.get('instruction', 'Unknown')
        length = maneuver.get('length', 0)
        print(f"- {instruction} ({length:.2f} km)")
```

---

## JavaScript/Node.js Integration

### Install Dependencies

```bash
npm install axios
```

### Example Script

```javascript
const axios = require('axios');

const VALHALLA_URL = 'http://localhost:8802';

// Test 1: Check status
async function checkStatus() {
  const response = await axios.get(`${VALHALLA_URL}/status`);
  console.log('Status:', response.data);
}

// Test 2: Calculate route
async function calculateRoute() {
  const routeRequest = {
    locations: [
      { lat: 1.2897, lon: 103.8501 },  // Marina Bay
      { lat: 1.3644, lon: 103.9915 }   // Changi Airport
    ],
    costing: 'auto',
    units: 'kilometers'
  };

  const response = await axios.post(
    `${VALHALLA_URL}/route`,
    routeRequest
  );

  const trip = response.data.trip;
  const distance = trip.summary.length;
  const time = trip.summary.time / 60;

  console.log(`Distance: ${distance.toFixed(2)} km`);
  console.log(`Time: ${time.toFixed(1)} minutes`);

  // Print turn-by-turn directions
  trip.legs.forEach(leg => {
    leg.maneuvers.forEach(maneuver => {
      console.log(`- ${maneuver.instruction} (${maneuver.length.toFixed(2)} km)`);
    });
  });
}

// Run tests
checkStatus();
calculateRoute();
```

---

## Common Issues & Solutions

### Issue: Service not responding

**Check if service is running:**
```powershell
# Docker
docker ps | findstr valhalla

# Native
curl http://localhost:8802/status
```

**Solution:**
```powershell
# Docker
docker-compose restart valhalla

# Native
./scripts/run-valhalla-service.sh --background
```

### Issue: "No route found"

**Causes:**
1. Coordinates outside Singapore bounds
2. Tiles not built correctly
3. Invalid coordinates

**Solution:**
```powershell
# Verify coordinates are in Singapore
# Lat: 1.15 to 1.48
# Lon: 103.6 to 104.0

# Rebuild tiles if needed
docker-compose down
rm -rf data/valhalla_tiles/*
docker-compose up -d
```

### Issue: Slow routing performance

**Check:**
1. System resources (RAM, CPU)
2. Tile file location (use SSD)
3. Docker resource allocation

**Solution:**
```powershell
# Docker Desktop → Settings → Resources
# Increase Memory to 16GB
# Increase CPUs to 4+
```

### Issue: Tiles failed to build

**Check:**
1. Sufficient disk space (20GB+)
2. Sufficient RAM (16GB+)
3. Valid OSM file

**Solution:**
```powershell
# Check disk space
Get-PSDrive C

# Check RAM
systeminfo | findstr Memory

# Rebuild with clean slate
docker-compose down
rm -rf data/valhalla_tiles/*
docker-compose up -d
```

---

## Performance Tuning

### Docker Resources

Increase Docker Desktop resources for better performance:

1. Open Docker Desktop
2. Settings → Resources
3. Increase:
   - **Memory:** 16GB
   - **CPUs:** 4+
   - **Disk:** 50GB+

### Valhalla Configuration

Edit `config/valhalla.json` for performance tuning:

```json
{
  "mjolnir": {
    "max_cache_size": 2000000000,  // Increase for better performance
    "use_lru": true
  },
  "loki": {
    "actions": ["route", "locate", "sources_to_targets", "optimized_route", "isochrone", "trace_route"],
    "use_connectivity": true
  }
}
```

---

## Next Steps

### After Local Setup

1. **Integrate into your application**
   - Use API examples above
   - Check `docs/api-examples.md` for more details

2. **Run validation tests**
   ```bash
   ./scripts/validation/validate-routing.sh --report
   ```

3. **Run performance benchmarks**
   ```bash
   ./scripts/benchmark/run-benchmarks.sh --iterations 10
   ```

4. **Explore additional features**
   - Isochrone analysis
   - Distance matrices
   - Map matching
   - Multi-modal routing

### Production Deployment

When ready for production:

1. Review `docs/deployment.md`
2. Configure CI/CD (GitHub Actions included)
3. Set up monitoring
4. Plan weekly OSM updates

---

## Quick Reference

### Docker Commands

```powershell
# Start
.\start-valhalla.ps1
docker-compose up -d

# Stop
.\stop-valhalla.ps1
docker-compose stop

# Restart
docker-compose restart valhalla

# Logs
.\monitor-logs.ps1
docker-compose logs -f valhalla

# Test
.\test-service.ps1
curl http://localhost:8802/status
```

### Native Commands

```bash
# Build
./scripts/setup/install-valhalla-wsl.sh
./scripts/data/download-singapore.sh
./scripts/data/build-tiles.sh

# Run
./scripts/run-valhalla-service.sh --background

# Test
./scripts/validation/validate-routing.sh
./scripts/benchmark/run-benchmarks.sh
```

### API Endpoints

| Endpoint | Purpose |
|----------|---------|
| `GET /status` | Service health check |
| `POST /route` | Turn-by-turn directions |
| `POST /optimized_route` | Multi-waypoint optimization |
| `POST /isochrone` | Reachability analysis |
| `POST /sources_to_targets` | Distance/time matrix |
| `POST /trace_route` | GPS trace map matching |

---

## Support

**Documentation:**
- Main README: `README.md`
- API Examples: `docs/api-examples.md`
- Troubleshooting: `docs/troubleshooting.md`
- Multi-Region: `docs/multi-region-setup.md`

**External Resources:**
- [Valhalla Documentation](https://valhalla.github.io/valhalla/)
- [Valhalla API Reference](https://valhalla.github.io/valhalla/api/)

---

**Ready to start? Run:** `.\start-valhalla.ps1`

# Valhalla Command Reference

Quick reference for all available commands and scripts.

## Docker Deployment

### Start Service
```bash
docker-compose up -d
```

### View Logs
```bash
docker-compose logs -f valhalla
```

### Check Status
```bash
docker-compose ps
```

### Stop Service
```bash
docker-compose stop
```

### Restart Service
```bash
docker-compose restart valhalla
```

### Complete Cleanup
```bash
docker-compose down -v
```

### Rebuild from Scratch
```bash
docker-compose down -v
docker-compose up -d --build
```

## Native Deployment

### Install Valhalla (WSL/Linux)
```bash
./scripts/setup/install-valhalla-wsl.sh
```

### Download Singapore OSM Data
```bash
./scripts/data/download-singapore.sh
```

### Build Valhalla Tiles
```bash
# Normal build
./scripts/data/build-tiles.sh

# Clean rebuild
./scripts/data/build-tiles.sh --clean
```

### Start Valhalla Service
```bash
# Foreground
./scripts/run-valhalla-service.sh

# Background (daemon)
./scripts/run-valhalla-service.sh --background

# Custom port
./scripts/run-valhalla-service.sh --port 8003

# Custom config
./scripts/run-valhalla-service.sh --config /path/to/config.json
```

### Stop Service (Background)
```bash
kill $(cat logs/valhalla.pid)
```

## Testing & Validation

### Run Validation Tests
```bash
# Basic validation
./scripts/validation/validate-routing.sh

# With detailed report
./scripts/validation/validate-routing.sh --report

# Custom URL
./scripts/validation/validate-routing.sh --url http://localhost:8003
```

### Run API Tests (Python)
```bash
python scripts/test_api.py
```

### Run API Tests (Bash)
```bash
bash scripts/test_routing.sh
```

## Performance Benchmarking

### Run Benchmarks
```bash
# Default (10 iterations)
./scripts/benchmark/run-benchmarks.sh

# Custom iterations
./scripts/benchmark/run-benchmarks.sh --iterations 50

# Custom URL
./scripts/benchmark/run-benchmarks.sh --url http://localhost:8003
```

### View Benchmark Results
```bash
# Latest report
cat logs/benchmark/benchmark-*.txt | tail -100

# Latest CSV
cat logs/benchmark/benchmark-*.csv
```

## API Usage Examples

### Check Service Status
```bash
curl http://localhost:8002/status | python -m json.tool
```

### Basic Route (Marina Bay to Changi Airport)
```bash
curl -X POST http://localhost:8002/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto",
    "directions_options": {"units": "kilometers"}
  }' | python -m json.tool
```

### Bicycle Route
```bash
curl -X POST http://localhost:8002/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.3048, "lon": 103.8318},
      {"lat": 1.2806, "lon": 103.8636}
    ],
    "costing": "bicycle"
  }' | python -m json.tool
```

### Isochrone (15-minute drive time)
```bash
curl -X POST http://localhost:8002/isochrone \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [{"lat": 1.3521, "lon": 103.8198}],
    "costing": "auto",
    "contours": [{"time": 15}],
    "polygons": true
  }' | python -m json.tool
```

### Distance Matrix
```bash
curl -X POST http://localhost:8002/sources_to_targets \
  -H "Content-Type: application/json" \
  -d '{
    "sources": [
      {"lat": 1.3521, "lon": 103.8198},
      {"lat": 1.3048, "lon": 103.8318}
    ],
    "targets": [
      {"lat": 1.2806, "lon": 103.8636},
      {"lat": 1.2897, "lon": 103.8501}
    ],
    "costing": "auto"
  }' | python -m json.tool
```

### Optimized Route (TSP)
```bash
curl -X POST http://localhost:8002/optimized_route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.3521, "lon": 103.8198},
      {"lat": 1.3048, "lon": 103.8318},
      {"lat": 1.2806, "lon": 103.8636},
      {"lat": 1.2897, "lon": 103.8501}
    ],
    "costing": "auto"
  }' | python -m json.tool
```

## File Management

### View Logs
```bash
# Docker logs
docker-compose logs valhalla | tail -100

# Native service logs
tail -f logs/valhalla-service.log

# Tile build logs
ls -lh logs/tile-build-*.log
cat logs/tile-build-*.log | tail -100

# Validation reports
cat logs/validation/validation-*.txt
```

### Check Tile Status
```bash
# Count tiles
find data/tiles -name "*.gph" | wc -l

# Tile size
du -sh data/tiles

# List tiles
find data/tiles -name "*.gph" | head -20
```

### Check OSM Data
```bash
# List OSM files
ls -lh data/osm/

# OSM file size
du -h data/osm/*.pbf
```

## Maintenance

### Update OSM Data and Rebuild Tiles
```bash
# Docker
docker-compose down -v
rm -rf data/tiles/*
docker-compose up -d

# Native
./scripts/data/download-singapore.sh
./scripts/data/build-tiles.sh --clean
./scripts/run-valhalla-service.sh --background
```

### Backup Tiles
```bash
tar -czf valhalla-tiles-backup-$(date +%Y%m%d).tar.gz data/tiles/
```

### Restore Tiles
```bash
tar -xzf valhalla-tiles-backup-20260202.tar.gz
```

## Troubleshooting

### Check Docker Status
```bash
docker info
docker-compose ps
docker-compose logs valhalla
```

### Check Service Health
```bash
# Status endpoint
curl http://localhost:8002/status

# Port check
netstat -tuln | grep 8002

# Process check
ps aux | grep valhalla
```

### Restart Everything
```bash
# Docker
docker-compose restart valhalla

# Native
kill $(cat logs/valhalla.pid)
./scripts/run-valhalla-service.sh --background
```

### Clean All Data
```bash
# WARNING: This deletes all tiles and OSM data
rm -rf data/tiles/*
rm -rf data/osm/*
rm -rf logs/*
```

## CI/CD (GitHub Actions)

### Manual OSM Update Trigger
```bash
# Via GitHub CLI
gh workflow run osm-data-update.yml

# Via GitHub UI
# Go to Actions → OSM Data Update → Run workflow
```

### View Workflow Status
```bash
# Via GitHub CLI
gh run list
gh run view <run-id>
gh run watch
```

## System Information

### Check System Requirements
```bash
# RAM
free -h

# Disk space
df -h

# CPU cores
nproc

# Docker version
docker --version
docker-compose --version
```

### Check Valhalla Version (Native)
```bash
valhalla_service --version
```

## Quick Sanity Checks

### Complete Health Check
```bash
# 1. Service status
curl http://localhost:8002/status

# 2. Quick route test
curl -X POST http://localhost:8002/route \
  -H "Content-Type: application/json" \
  -d '{"locations":[{"lat":1.2897,"lon":103.8501},{"lat":1.3644,"lon":103.9915}],"costing":"auto"}'

# 3. Check tiles
find data/tiles -name "*.gph" | wc -l

# 4. Check logs
docker-compose logs valhalla | tail -20
```

### Performance Quick Test
```bash
# Time a route request
time curl -s -X POST http://localhost:8002/route \
  -H "Content-Type: application/json" \
  -d '{"locations":[{"lat":1.2897,"lon":103.8501},{"lat":1.3644,"lon":103.9915}],"costing":"auto"}' \
  > /dev/null
```

## Useful Aliases

Add these to your `.bashrc` or `.zshrc`:

```bash
# Valhalla aliases
alias valhalla-start='cd ~/valhalla && docker-compose up -d'
alias valhalla-stop='cd ~/valhalla && docker-compose stop'
alias valhalla-logs='cd ~/valhalla && docker-compose logs -f valhalla'
alias valhalla-status='curl -s http://localhost:8002/status | python -m json.tool'
alias valhalla-test='cd ~/valhalla && python scripts/test_api.py'
alias valhalla-validate='cd ~/valhalla && ./scripts/validation/validate-routing.sh'
alias valhalla-bench='cd ~/valhalla && ./scripts/benchmark/run-benchmarks.sh'
```

## Documentation

### View Documentation
```bash
# Getting started
cat docs/getting-started.md | less

# Architecture
cat docs/architecture.md | less

# Deployment
cat docs/deployment.md | less

# Quick start
cat QUICK_START.md | less

# Full README
cat README.md | less
```

## Help

For more information:
- **Getting Started:** `docs/getting-started.md`
- **Architecture:** `docs/architecture.md`
- **Deployment:** `docs/deployment.md`
- **API Docs:** https://valhalla.github.io/valhalla/api/
- **Valhalla Docs:** https://valhalla.github.io/valhalla/

---

**Quick Start:**
```bash
docker-compose up -d && docker-compose logs -f valhalla
```

**Quick Test:**
```bash
curl http://localhost:8002/status
```

**Happy Routing! 🗺️**

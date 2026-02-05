# Troubleshooting Guide

Common issues and their solutions.

## Service Issues

### Service Won't Start

#### Docker Deployment

**Check container status:**
```bash
docker-compose ps
```

**View logs:**
```bash
docker-compose logs valhalla
docker-compose logs valhalla | tail -100
```

**Common causes:**
1. Port 8002 already in use
2. Insufficient memory
3. Docker not running
4. Corrupt tiles

**Solutions:**

**Port conflict:**
```bash
# Check what's using port 8002
netstat -tuln | grep 8002

# Change port in docker-compose.yml
ports:
  - "8003:8002"  # Use port 8003 instead
```

**Insufficient memory:**
```bash
# Check available RAM
free -h  # Linux
docker stats  # Docker

# Increase Docker memory limit in Docker Desktop settings
# Minimum: 16GB for tile building
```

**Docker not running:**
```bash
# Check Docker status
docker info

# Start Docker Desktop (Windows)
# or
sudo systemctl start docker  # Linux
```

**Corrupt tiles:**
```bash
# Clean and rebuild
docker-compose down -v
docker-compose up -d
```

#### Native Deployment

**Check if service is running:**
```bash
ps aux | grep valhalla_service
```

**Check logs:**
```bash
tail -f logs/valhalla-service.log
```

**Restart service:**
```bash
kill $(cat logs/valhalla.pid)
./scripts/run-valhalla-service.sh --background
```

---

## Tile Building Issues

### Tile Build Fails

**Symptoms:**
- Build process crashes
- No tiles created
- Corrupt tiles error

**Check system resources:**
```bash
# Memory
free -h

# Disk space
df -h

# CPU usage
top
```

**Solutions:**

**Insufficient RAM (most common):**
- Minimum: 16GB RAM
- Recommended: 32GB for faster builds

**Insufficient disk space:**
```bash
# Clean old logs
rm -f logs/*.log

# Clean old tiles
rm -rf data/tiles/*

# Check space again
df -h
```

**Corrupt OSM data:**
```bash
# Re-download OSM data
rm data/osm/*.pbf
./scripts/data/download-singapore.sh

# Rebuild tiles
./scripts/data/build-tiles.sh --clean
```

### Tile Build Takes Too Long

**Normal times:**
- Singapore: 5-15 minutes (native)
- Singapore: 30-60 minutes (Docker first time)

**If longer:**
1. Check CPU usage (should be high during build)
2. Check memory swapping (should be minimal)
3. Check disk I/O (SSD recommended)

```bash
# Monitor resources
htop

# Check I/O wait
iostat -x 1
```

---

## API Issues

### API Returns Errors

#### Error: "No suitable edges near location"

**Cause:** Location is outside tile coverage or too far from roads.

**Solution:**
```bash
# Verify coordinates are in Singapore
# Lat: 1.15 to 1.48
# Lon: 103.6 to 104.0

# Test with known good location
curl -X POST http://localhost:8002/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto"
  }'
```

#### Error: Connection Refused

**Cause:** Service not running or wrong port.

**Check service:**
```bash
# Docker
docker-compose ps

# Native
ps aux | grep valhalla_service

# Test port
curl http://localhost:8002/status
```

#### Error: 404 Not Found

**Cause:** Wrong endpoint or tiles not loaded.

**Solution:**
```bash
# Verify tiles exist
find data/tiles -name "*.gph" | wc -l

# Check service status
curl http://localhost:8002/status

# Restart service
docker-compose restart valhalla
```

#### Error: Timeout

**Causes:**
1. Long-distance route
2. Complex route (many waypoints)
3. Insufficient resources

**Solutions:**
- Increase HTTP timeout
- Simplify route (fewer waypoints)
- Use appropriate costing model
- Check server resources

---

## Performance Issues

### Slow Route Calculations

**Expected performance (Singapore):**
- Short routes (<10km): <100ms p95
- Medium routes (10-25km): <300ms p95
- Long routes (>25km): <500ms p95

**If slower:**

**Check tile cache:**
```bash
# Tiles should be in memory after first access
# Monitor memory usage
docker stats valhalla-singapore
```

**Check system resources:**
```bash
# CPU should have capacity
top

# Memory should not be swapping
free -h

# Disk I/O should be minimal after tiles load
iostat -x 1
```

**Optimize configuration:**
```json
{
  "mjolnir": {
    "max_cache_size": 1000000000,  // Increase cache
    "tile_extract": "/path/to/tiles"
  }
}
```

### High Memory Usage

**Normal:**
- Tile cache in memory: 500MB-2GB
- Service overhead: 200-500MB

**If excessive (>4GB):**
```bash
# Restart service to clear cache
docker-compose restart valhalla

# Check for memory leaks
docker stats valhalla-singapore --no-stream
```

---

## Data Issues

### OSM Data Download Fails

**Symptoms:**
- Download times out
- Incomplete download
- MD5 checksum fails

**Solutions:**

**Network timeout:**
```bash
# Use wget with retry
wget --continue --tries=5 --timeout=30 \
  https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf
```

**Incomplete download:**
```bash
# Remove partial file
rm data/osm/*.pbf

# Re-download
./scripts/data/download-singapore.sh
```

**MD5 checksum fails:**
```bash
# Re-download
rm data/osm/*.pbf
./scripts/data/download-singapore.sh

# Manual verification
wget https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf.md5
md5sum -c *.md5
```

### Outdated OSM Data

**Check data age:**
```bash
# File modification time
ls -lh data/osm/*.pbf

# Check Geofabrik for latest
curl -I https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf
```

**Update data:**
```bash
# Stop service
docker-compose stop

# Clean old tiles
rm -rf data/tiles/*

# Download new data
./scripts/data/download-singapore.sh

# Rebuild
docker-compose up -d
```

---

## Docker Issues

### Docker Daemon Not Running

```bash
# Check Docker status
docker info

# Start Docker (Linux)
sudo systemctl start docker

# Start Docker Desktop (Windows/Mac)
# Use application menu
```

### Docker Out of Disk Space

```bash
# Check Docker disk usage
docker system df

# Clean unused images
docker system prune -a

# Clean volumes
docker volume prune

# Remove old containers
docker container prune
```

### Docker Container Keeps Restarting

**Check logs for error:**
```bash
docker-compose logs valhalla | tail -100
```

**Common causes:**
1. Memory limit exceeded
2. Tile build failure
3. Configuration error

**Solutions:**
```bash
# Increase memory limit
# Edit docker-compose.yml
deploy:
  resources:
    limits:
      memory: 8G

# Remove and recreate
docker-compose down -v
docker-compose up -d
```

---

## CI/CD Issues

### GitHub Actions Failing

**Build and Test Workflow:**

**Check workflow logs:**
- Go to GitHub Actions tab
- Click on failed workflow
- Review job logs

**Common issues:**
1. Configuration validation fails
2. Docker build timeout
3. Test failures

**Solutions:**

**Config validation:**
```bash
# Test locally
jq empty config/valhalla.json
```

**Docker timeout:**
```bash
# Increase timeout in workflow
timeout-minutes: 120
```

**Test failures:**
```bash
# Run tests locally
./scripts/validation/validate-routing.sh
```

### OSM Update Workflow Failing

**Check OSM URL:**
```bash
# Verify URL is accessible
curl -I https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf
```

**Check MD5:**
```bash
# Compare MD5 sums
curl -s https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf.md5
```

---

## Network Issues

### Cannot Connect to Service

**Check firewall:**
```bash
# Linux
sudo ufw status

# Allow port 8002
sudo ufw allow 8002/tcp
```

**Check port binding:**
```bash
# Verify service is listening
netstat -tuln | grep 8002

# Should show:
# tcp 0 0 0.0.0.0:8002 0.0.0.0:* LISTEN
```

**Check from another machine:**
```bash
# Replace with your IP
curl http://192.168.1.100:8002/status
```

### Slow Network Responses

**Check latency:**
```bash
time curl http://localhost:8002/status
```

**If slow (>1s for status):**
1. Check local network
2. Check reverse proxy (if any)
3. Check DNS resolution

---

## Debugging Tips

### Enable Verbose Logging

**Docker:**
```yaml
# docker-compose.yml
environment:
  - LOG_LEVEL=DEBUG
```

**Native:**
```json
// config/valhalla.json
{
  "mjolnir": {
    "logging": {
      "type": "std_out",
      "color": true,
      "level": "DEBUG"
    }
  }
}
```

### Monitor in Real-Time

**Docker:**
```bash
# Watch logs
docker-compose logs -f valhalla

# Watch stats
watch docker stats valhalla-singapore
```

**Native:**
```bash
# Watch logs
tail -f logs/valhalla-service.log

# Watch system resources
watch -n 1 'free -h && df -h'
```

### Test with Minimal Request

```bash
# Simplest possible request
curl -X POST http://localhost:8002/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.28, "lon": 103.85},
      {"lat": 1.29, "lon": 103.86}
    ],
    "costing": "auto"
  }'
```

---

## Getting Help

### Information to Gather

When reporting issues:

1. **Environment:**
   - OS and version
   - Docker version (if applicable)
   - Available RAM and disk space

2. **Logs:**
   ```bash
   # Docker
   docker-compose logs valhalla > valhalla-logs.txt

   # Native
   tail -1000 logs/valhalla-service.log > valhalla-logs.txt
   ```

3. **Configuration:**
   - Anonymize sensitive data
   - Include relevant config sections

4. **Request:**
   - Exact API request that fails
   - Error response

5. **System Info:**
   ```bash
   # Docker
   docker info
   docker-compose version

   # System
   uname -a
   free -h
   df -h
   ```

### Resources

- [Valhalla GitHub Issues](https://github.com/valhalla/valhalla/issues)
- [Valhalla Documentation](https://valhalla.github.io/valhalla/)
- [Getting Started Guide](getting-started.md)
- [Architecture Guide](architecture.md)

---

## Quick Diagnostics Script

```bash
#!/bin/bash
# diagnose.sh - Quick diagnostics

echo "=== Valhalla Diagnostics ==="
echo ""

echo "1. Service Status:"
curl -s http://localhost:8002/status | jq . || echo "Service not responding"
echo ""

echo "2. Docker Status:"
docker-compose ps
echo ""

echo "3. Tiles:"
echo "Tile count: $(find data/tiles -name '*.gph' 2>/dev/null | wc -l)"
echo "Tile size: $(du -sh data/tiles 2>/dev/null | cut -f1)"
echo ""

echo "4. System Resources:"
echo "RAM:"
free -h
echo "Disk:"
df -h .
echo ""

echo "5. Recent Logs:"
docker-compose logs valhalla | tail -20
```

Run with:
```bash
chmod +x diagnose.sh
./diagnose.sh
```

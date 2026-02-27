# Valhalla Traffic System - Service Management Guide

**Last Updated:** February 26, 2026

---

## Quick Start

### Start All Services

```bash
# Navigate to project directory
cd C:\Users\rohit_mvlchain\Desktop\workdirectory\Backend\valhalla

# Start all services in detached mode
docker-compose up -d

# Wait for services to be healthy (30-60 seconds)
docker-compose ps
```


### Stop All Services

```bash
# Stop and remove all containers
docker-compose down

# Stop additional bridge services if running
docker stop traffic-bridge redis-bridge postgres-bridge 2>/dev/null || true
```

### Restart All Services

```bash
# Restart without recreating containers
docker-compose restart

# Or recreate and restart
docker-compose down && docker-compose up -d
```

---

## Services Overview

### Core Services (Port 8802-8805)

| Service | Port | Container Name | Purpose |
|---------|------|----------------|---------|
| **Valhalla Core** | 8802 | `valhalla-singapore` | Main routing engine |
| **Traffic Plugin** | 8804 | `traffic-plugin` | LTA traffic data API |
| **Traffic Bridge** | 8805 | `traffic-bridge` | Orchestration & routing API |

### Database Services (Port 5433-5435)

| Service | Port | Container Name | Purpose |
|---------|------|----------------|---------|
| **PostgreSQL (Traffic)** | 5434 | `postgres-traffic` | Traffic plugin data |
| **PostgreSQL (Bridge)** | 5435 | `postgres-bridge` | OSM-LTA mappings |

### Cache Services (Port 6380-6382)

| Service | Port | Container Name | Purpose |
|---------|------|----------------|---------|
| **Redis (Traffic)** | 6380 | `redis-traffic` | Traffic data cache (5min TTL) |
| **Redis (Bridge)** | 6382 | `redis-bridge` | Route cache |

---

## Service Management Commands

### Check Service Status

```bash
# View all running services
docker-compose ps

# Check specific service logs
docker-compose logs -f valhalla-singapore
docker-compose logs -f traffic-plugin
docker-compose logs -f traffic-bridge

# Check service health
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

### Start Individual Services

```bash
# Start only specific services
docker-compose up -d valhalla-singapore
docker-compose up -d traffic-plugin
docker-compose up -d traffic-bridge

# Start with dependencies
docker-compose up -d postgres-traffic redis-traffic traffic-plugin
```

### Stop Individual Services

```bash
# Stop specific service
docker-compose stop valhalla-singapore
docker-compose stop traffic-plugin

# Stop and remove
docker-compose rm -sf valhalla-singapore
```

### View Service Logs

```bash
# Follow logs (real-time)
docker-compose logs -f

# View last 100 lines
docker-compose logs --tail=100

# Specific service logs
docker-compose logs -f traffic-bridge
docker-compose logs -f valhalla-singapore

# Save logs to file
docker-compose logs > service_logs_$(date +%Y%m%d_%H%M%S).txt
```

---

## Health Check Endpoints

### Verify All Services Are Running

```bash
# Valhalla Core (Port 8802)
curl http://localhost:8802/status

# Traffic Plugin (Port 8804)
curl http://localhost:8804/health

# Traffic Bridge (Port 8805)
curl http://localhost:8805/health

# Check all at once
echo "=== Valhalla Core ===" && curl -s http://localhost:8802/status | head -n 5
echo -e "\n=== Traffic Plugin ===" && curl -s http://localhost:8804/health
echo -e "\n=== Traffic Bridge ===" && curl -s http://localhost:8805/health
```

### Expected Responses

**Valhalla (8802):**
```json
{
  "available_actions": ["route", "locate", "isochrone", ...],
  "tileset_last_modified": 1708889234,
  "version": "3.x.x"
}
```

**Traffic Plugin (8804):**
```json
{
  "status": "healthy",
  "lta_connection": "ok",
  "cache_status": "connected"
}
```

**Traffic Bridge (8805):**
```json
{
  "status": "healthy",
  "services": {
    "valhalla": "connected",
    "traffic_plugin": "connected"
  }
}
```

---

## Startup Sequence

Services start in this order (managed by docker-compose dependencies):

```
1. PostgreSQL (postgres-traffic, postgres-bridge)     ⏱ ~10s
2. Redis (redis-traffic, redis-bridge)                ⏱ ~5s
3. Valhalla Core (valhalla-singapore)                 ⏱ ~15s
4. Traffic Plugin (traffic-plugin)                    ⏱ ~10s
5. Traffic Bridge (traffic-bridge)                    ⏱ ~10s
```

**Total startup time:** ~50-60 seconds

### Wait for Services to be Ready

```bash
# Wait for all health checks to pass
while ! docker-compose ps | grep -q "healthy"; do
  echo "Waiting for services to be healthy..."
  sleep 5
done

echo "All services are ready!"
```

---

## Common Operations

### 1. Clean Restart (Fresh Start)

```bash
# Stop everything
docker-compose down

# Remove volumes (⚠️ CAUTION: This deletes all data!)
docker-compose down -v

# Start fresh
docker-compose up -d

# Check status
docker-compose ps
```

### 2. Update Configuration

```bash
# After modifying docker-compose.yml or config files
docker-compose down
docker-compose up -d --force-recreate

# Or for specific service
docker-compose up -d --force-recreate valhalla-singapore
```

### 3. Scale Services (if needed)

```bash
# Scale traffic-plugin to 3 instances
docker-compose up -d --scale traffic-plugin=3

# Scale back to 1
docker-compose up -d --scale traffic-plugin=1
```

### 4. Backup Data Volumes

```bash
# Backup Valhalla tiles
docker run --rm -v valhalla_valhalla_tiles:/data -v $(pwd):/backup \
  alpine tar czf /backup/valhalla_tiles_backup_$(date +%Y%m%d).tar.gz -C /data .

# Backup PostgreSQL data
docker exec postgres-traffic pg_dump -U valhalla traffic_db > \
  backup_traffic_db_$(date +%Y%m%d).sql
```

---

## Troubleshooting

### Service Won't Start

**Check logs:**
```bash
docker-compose logs <service-name>
```

**Common issues:**
1. **Port already in use:** Check if port is occupied
   ```bash
   netstat -ano | findstr "8802"
   netstat -ano | findstr "8804"
   netstat -ano | findstr "8805"
   ```

2. **Out of memory:** Check Docker resources
   ```bash
   docker stats
   ```

3. **Dependency not ready:** Wait for dependent services
   ```bash
   docker-compose ps
   ```

### Service is "Unhealthy"

```bash
# Check health check logs
docker inspect <container-name> | grep -A 10 "Health"

# Restart unhealthy service
docker-compose restart <service-name>

# Check if ports are accessible
curl http://localhost:8804/health
```

### Reset Everything

```bash
# Nuclear option: Remove everything and start fresh
docker-compose down -v --remove-orphans
docker system prune -f
docker-compose up -d --build
```

### Check Network Connectivity

```bash
# Test inter-service communication
docker exec traffic-bridge curl -s http://valhalla-singapore:8002/status
docker exec traffic-bridge curl -s http://traffic-plugin:8000/health

# Check DNS resolution
docker exec traffic-bridge ping -c 3 valhalla-singapore
```

---

## Development Workflow

### Starting Development Session

```bash
# 1. Start services
docker-compose up -d

# 2. Watch logs in separate terminal
docker-compose logs -f traffic-bridge traffic-plugin

# 3. Verify services are healthy
curl http://localhost:8805/health

# 4. Start coding!
```

### Hot Reload (Development)

If services support hot reload, mount code as volumes:

```yaml
# In docker-compose.yml
services:
  traffic-bridge:
    volumes:
      - ./services/valhalla-traffic-bridge/src:/app/src
```

Then restart service to pick up changes:
```bash
docker-compose restart traffic-bridge
```

### Debugging

```bash
# Enter container shell
docker exec -it traffic-bridge bash
docker exec -it valhalla-singapore bash

# Check environment variables
docker exec traffic-bridge env

# Test API from inside container
docker exec traffic-bridge curl http://localhost:8805/health
```

---

## Production Deployment

### Pre-Deployment Checklist

- [ ] All services pass health checks
- [ ] Configuration files reviewed (valhalla.json, .env)
- [ ] Traffic tiles loaded (traffic.tar)
- [ ] Database backups created
- [ ] Monitoring/alerting configured
- [ ] Resource limits set in docker-compose.yml

### Production Start Command

```bash
# Start in production mode with resource limits
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Monitor startup
docker-compose logs -f
```

### Graceful Shutdown

```bash
# Send SIGTERM and wait for graceful shutdown (30s timeout)
docker-compose stop -t 30

# Then remove containers
docker-compose down
```

---

## Monitoring

### Service Metrics

```bash
# Real-time resource usage
docker stats

# Container resource limits
docker inspect valhalla-singapore | grep -A 10 "Memory"
```

### Health Check Script

Create `check_services.sh`:

```bash
#!/bin/bash
services=("valhalla-singapore:8802/status" "traffic-plugin:8804/health" "traffic-bridge:8805/health")

for service in "${services[@]}"; do
  name="${service%%:*}"
  url="${service#*:}"

  if curl -sf "http://localhost:$url" > /dev/null; then
    echo "✅ $name is healthy"
  else
    echo "❌ $name is down"
  fi
done
```

Run:
```bash
bash check_services.sh
```

---

## Quick Reference

### Start Services
```bash
docker-compose up -d
```

### Stop Services
```bash
docker-compose down
```

### View Status
```bash
docker-compose ps
```

### View Logs
```bash
docker-compose logs -f
```

### Restart Service
```bash
docker-compose restart <service-name>
```

### Check Health
```bash
curl http://localhost:8805/health
```

---

## Important Notes

### Data Persistence

- **Valhalla tiles:** Stored in Docker volume `valhalla_valhalla_tiles`
- **PostgreSQL data:** Stored in Docker volumes `valhalla_postgres_traffic_data` and `valhalla_postgres_bridge_data`
- **Redis data:** Not persisted (in-memory cache only)

### Network

All services communicate through `valhalla_valhalla-network` Docker network.

Service discovery uses container names:
- `valhalla-singapore:8002`
- `traffic-plugin:8000`
- `postgres-traffic:5432`
- `redis-traffic:6379`

### Ports Summary

**External Access:**
- 8802 → Valhalla Core
- 8804 → Traffic Plugin
- 8805 → Traffic Bridge (Main Entry)
- 5434 → PostgreSQL (Traffic)
- 5435 → PostgreSQL (Bridge)
- 6380 → Redis (Traffic)
- 6382 → Redis (Bridge)

---

## Support

**Documentation:**
- `README.md` - Project overview
- `docs/architecture.md` - System architecture
- `TRAFFIC_TILES_GUIDE.md` - Traffic tile implementation

**Logs Location:**
- View with: `docker-compose logs`
- Export: `docker-compose logs > logs.txt`

**Get Help:**
- Check service logs: `docker-compose logs <service-name>`
- Inspect container: `docker inspect <container-name>`
- GitHub Issues: [Report issues here]

---

**Last Updated:** February 26, 2026
**Status:** Production Ready

# Deployment Guide

## Overview

This guide covers deploying Valhalla routing service for Singapore in various environments: development, staging, and production.

## Deployment Options

### 1. Docker Deployment (Recommended)

Easiest and most consistent deployment method.

#### Quick Start

```bash
cd {basepath}\valhalla
docker-compose up -d
```

#### Advantages
- Consistent environment across systems
- Easy updates and rollbacks
- Resource isolation
- Minimal system dependencies

#### Production Configuration

**docker-compose.yml** enhancements:

```yaml
version: '3.8'

services:
  valhalla:
    image: ghcr.io/gis-ops/docker-valhalla/valhalla:latest
    container_name: valhalla-singapore
    restart: always
    ports:
      - "8002:8002"
    volumes:
      - ./data:/custom_files
      - ./config:/config
      - ./logs:/logs
    environment:
      - tile_urls=https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf
      - build_elevation=false
      - build_admins=true
      - build_time_zones=true
      - force_rebuild=false
      - serve_tiles=true
    deploy:
      resources:
        limits:
          cpus: '4'
          memory: 8G
        reservations:
          cpus: '2'
          memory: 4G
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8002/status"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 300s
    networks:
      - valhalla-network
    logging:
      driver: "json-file"
      options:
        max-size: "100m"
        max-file: "5"

networks:
  valhalla-network:
    driver: bridge
```

### 2. Native Linux/WSL Deployment

For maximum performance and control.

#### Installation Steps

1. **Install Dependencies**
```bash
./scripts/setup/install-valhalla-wsl.sh
```

2. **Download OSM Data**
```bash
./scripts/data/download-singapore.sh
```

3. **Build Tiles**
```bash
./scripts/data/build-tiles.sh
```

4. **Start Service**
```bash
./scripts/run-valhalla-service.sh --background
```

#### System Requirements

**Minimum:**
- Ubuntu 20.04+ or WSL2
- 4 CPU cores
- 8GB RAM
- 20GB disk space

**Recommended:**
- 8 CPU cores
- 16GB RAM
- 50GB disk space (SSD)

#### Service Management

**SystemD Service** (Linux):

Create `/etc/systemd/system/valhalla.service`:

```ini
[Unit]
Description=Valhalla Routing Service
After=network.target

[Service]
Type=simple
User=valhalla
Group=valhalla
WorkingDirectory=/opt/valhalla
ExecStart=/usr/local/bin/valhalla_service /opt/valhalla/config/valhalla.json 1
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

**Enable and start:**
```bash
sudo systemctl enable valhalla
sudo systemctl start valhalla
sudo systemctl status valhalla
```

### 3. Cloud Deployment

#### AWS Deployment

**EC2 Instance Setup:**

```bash
# Launch EC2 instance (t3.xlarge or larger)
# Ubuntu 22.04 AMI
# 50GB EBS volume

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Clone repository
git clone <your-repo-url>
cd valhalla

# Start service
docker-compose up -d
```

**ECS Deployment:**

`task-definition.json`:
```json
{
  "family": "valhalla-singapore",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "4096",
  "memory": "8192",
  "containerDefinitions": [
    {
      "name": "valhalla",
      "image": "ghcr.io/gis-ops/docker-valhalla/valhalla:latest",
      "portMappings": [
        {
          "containerPort": 8002,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {"name": "tile_urls", "value": "https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf"},
        {"name": "build_admins", "value": "true"},
        {"name": "build_time_zones", "value": "true"},
        {"name": "serve_tiles", "value": "true"}
      ],
      "mountPoints": [
        {
          "sourceVolume": "valhalla-data",
          "containerPath": "/custom_files"
        }
      ],
      "healthCheck": {
        "command": ["CMD-SHELL", "curl -f http://localhost:8002/status || exit 1"],
        "interval": 30,
        "timeout": 5,
        "retries": 3,
        "startPeriod": 300
      }
    }
  ],
  "volumes": [
    {
      "name": "valhalla-data",
      "efsVolumeConfiguration": {
        "fileSystemId": "fs-xxxxx",
        "transitEncryption": "ENABLED"
      }
    }
  ]
}
```

#### Azure Deployment

**Azure Container Instances:**

```bash
az container create \
  --resource-group valhalla-rg \
  --name valhalla-singapore \
  --image ghcr.io/gis-ops/docker-valhalla/valhalla:latest \
  --cpu 4 \
  --memory 8 \
  --ports 8002 \
  --environment-variables \
    tile_urls='https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf' \
    build_admins=true \
    build_time_zones=true \
  --azure-file-volume-account-name valhallastore \
  --azure-file-volume-account-key <key> \
  --azure-file-volume-share-name valhalla-data \
  --azure-file-volume-mount-path /custom_files
```

#### Google Cloud Platform

**Cloud Run Deployment:**

```bash
# Build custom image with pre-built tiles
docker build -t gcr.io/PROJECT_ID/valhalla:latest .
docker push gcr.io/PROJECT_ID/valhalla:latest

# Deploy to Cloud Run
gcloud run deploy valhalla-singapore \
  --image gcr.io/PROJECT_ID/valhalla:latest \
  --platform managed \
  --region asia-southeast1 \
  --memory 8Gi \
  --cpu 4 \
  --port 8002 \
  --allow-unauthenticated \
  --max-instances 10
```

## Load Balancing

### NGINX Configuration

`/etc/nginx/sites-available/valhalla`:

```nginx
upstream valhalla_backend {
    least_conn;
    server 10.0.1.10:8002 max_fails=3 fail_timeout=30s;
    server 10.0.1.11:8002 max_fails=3 fail_timeout=30s;
    server 10.0.1.12:8002 max_fails=3 fail_timeout=30s;
}

# Rate limiting
limit_req_zone $binary_remote_addr zone=valhalla_limit:10m rate=10r/s;

server {
    listen 80;
    listen 443 ssl http2;
    server_name routing.example.com;

    ssl_certificate /etc/letsencrypt/live/routing.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/routing.example.com/privkey.pem;

    # Security headers
    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;

    # Rate limiting
    limit_req zone=valhalla_limit burst=20 nodelay;

    location / {
        proxy_pass http://valhalla_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;

        # Timeouts
        proxy_connect_timeout 30s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;

        # Buffer settings
        proxy_buffering on;
        proxy_buffer_size 4k;
        proxy_buffers 8 4k;
    }

    location /status {
        proxy_pass http://valhalla_backend;
        access_log off;
    }
}
```

Enable and reload:
```bash
sudo ln -s /etc/nginx/sites-available/valhalla /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

## Monitoring

### Prometheus Configuration

`prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'valhalla'
    static_configs:
      - targets: ['localhost:8002']
    metrics_path: /metrics
    scrape_interval: 10s
```

### Grafana Dashboard

Import dashboard for Valhalla monitoring:
- Request rate
- Response time (p50, p95, p99)
- Error rate
- Resource usage

### Health Checks

**Kubernetes Liveness Probe:**

```yaml
livenessProbe:
  httpGet:
    path: /status
    port: 8002
  initialDelaySeconds: 300
  periodSeconds: 30
  timeoutSeconds: 10
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /status
    port: 8002
  initialDelaySeconds: 30
  periodSeconds: 10
  timeoutSeconds: 5
  failureThreshold: 3
```

## Security

### Authentication

**API Key Middleware** (nginx):

```nginx
location / {
    # Require API key header
    if ($http_x_api_key = "") {
        return 401;
    }

    # Validate API key (use lua or auth_request)
    auth_request /auth;

    proxy_pass http://valhalla_backend;
}

location = /auth {
    internal;
    proxy_pass http://auth_service;
    proxy_pass_request_body off;
    proxy_set_header Content-Length "";
    proxy_set_header X-Api-Key $http_x_api_key;
}
```

### HTTPS/TLS

**Let's Encrypt:**

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d routing.example.com
```

### Firewall Rules

```bash
# Allow HTTP/HTTPS
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# Allow Valhalla port (internal only)
sudo ufw allow from 10.0.0.0/8 to any port 8002

# Enable firewall
sudo ufw enable
```

## Backup and Recovery

### Tile Backup

```bash
# Backup tiles
tar -czf valhalla-tiles-$(date +%Y%m%d).tar.gz data/tiles/

# Upload to S3
aws s3 cp valhalla-tiles-$(date +%Y%m%d).tar.gz s3://backup-bucket/valhalla/
```

### Automated Backup Script

```bash
#!/bin/bash
# backup-tiles.sh

BACKUP_DIR="/backup/valhalla"
TILE_DIR="/opt/valhalla/data/tiles"
DATE=$(date +%Y%m%d-%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/tiles-${DATE}.tar.gz"

# Create backup
tar -czf "${BACKUP_FILE}" -C "${TILE_DIR}" .

# Upload to cloud storage
aws s3 cp "${BACKUP_FILE}" s3://valhalla-backups/

# Keep only last 7 backups
find "${BACKUP_DIR}" -name "tiles-*.tar.gz" -mtime +7 -delete
```

**Cron job:**
```bash
0 2 * * 0 /opt/valhalla/scripts/backup-tiles.sh
```

## Updates and Maintenance

### OSM Data Updates

```bash
# Weekly update script
#!/bin/bash

# Stop service
docker-compose stop valhalla

# Backup current tiles
tar -czf tiles-backup-$(date +%Y%m%d).tar.gz data/tiles/

# Clean old tiles
rm -rf data/tiles/*

# Download new OSM data
./scripts/data/download-singapore.sh

# Rebuild tiles
docker-compose up -d

# Wait for tiles to build
sleep 1800

# Verify service
curl http://localhost:8002/status
```

### Application Updates

**Docker:**
```bash
docker-compose pull
docker-compose up -d
```

**Native:**
```bash
cd ~/valhalla-build/valhalla
git pull
cd build
make -j$(nproc)
sudo make install
sudo systemctl restart valhalla
```

## Troubleshooting

### Service Won't Start

**Check logs:**
```bash
docker-compose logs -f valhalla
# or
sudo journalctl -u valhalla -f
```

**Common issues:**
- Insufficient memory
- Port conflict
- Missing tiles
- Corrupt config file

### Performance Issues

**Check resource usage:**
```bash
docker stats valhalla-singapore
# or
htop
```

**Optimize:**
- Increase memory allocation
- Add more CPU cores
- Use SSD storage
- Enable caching

### Tile Build Failures

**Symptoms:**
- Build process crashes
- No tiles created
- Corrupt tiles

**Solutions:**
- Increase RAM (16GB minimum)
- Check disk space
- Verify OSM file integrity
- Review build logs

## Production Checklist

Before going live:

- [ ] Resource limits configured
- [ ] Health checks enabled
- [ ] Monitoring setup (Prometheus/Grafana)
- [ ] Logging configured
- [ ] Backups automated
- [ ] Security hardening (firewall, HTTPS, auth)
- [ ] Load testing completed
- [ ] Documentation updated
- [ ] Alerting configured
- [ ] Incident response plan ready

## References

- [Valhalla Documentation](https://valhalla.github.io/valhalla/)
- [Docker Documentation](https://docs.docker.com/)
- [NGINX Documentation](https://nginx.org/en/docs/)
- [AWS ECS Documentation](https://docs.aws.amazon.com/ecs/)

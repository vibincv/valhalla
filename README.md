# Valhalla Routing Engine - Singapore

Production-ready Valhalla routing engine for Singapore with automated tile building, comprehensive testing, and CI/CD pipeline.

[![GitHub Actions](https://github.com/vibincv/valhalla/workflows/Build%20and%20Test/badge.svg)](https://github.com/vibincv/valhalla/actions)
[![Docker Ready](https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white)](https://github.com/vibincv/valhalla/blob/main/docker-compose.yml)
[![Test Coverage](https://img.shields.io/badge/tests-11%2F11%20passing-success?logo=github-actions&logoColor=white)](https://github.com/vibincv/valhalla/blob/main/RIDE_HAILING_TEST_REPORT.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/vibincv/valhalla/blob/main/LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)](https://github.com/vibincv/valhalla)
[![Valhalla](https://img.shields.io/badge/valhalla-3.5.1-blue?logo=openstreetmap&logoColor=white)](https://github.com/valhalla/valhalla)
[![OSM Data](https://img.shields.io/badge/OSM-Singapore-7EBC6F?logo=openstreetmap&logoColor=white)](https://download.geofabrik.de/asia/malaysia-singapore-brunei.html)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/vibincv/valhalla/pulls)

## Features

- 🚀 **Quick Start** - Docker-based deployment, running in minutes
- 🗺️ **Singapore Coverage** - Full OSM data for Singapore and surrounding regions
- 🔧 **Native Build** - WSL/Linux build scripts for optimal performance
- ✅ **Automated Testing** - Comprehensive validation and benchmarking suites
- 📊 **CI/CD Ready** - GitHub Actions workflows for automated updates
- 📚 **Complete Documentation** - Architecture, deployment, and API guides

## Quick Start (5 Minutes)

### macOS/Linux
```bash
# Navigate to project directory
cd /path/to/valhalla
docker-compose up -d

# Monitor progress (30-60 min for first build)
docker-compose logs -f valhalla

# Test the service
curl http://localhost:8802/status
```

### Windows
```powershell
# Navigate to project directory
cd C:\path\to\valhalla
.\start-valhalla.ps1

# Or use docker-compose directly
docker-compose up -d
```

**First Route:**
```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.2897, "lon": 103.8501},
      {"lat": 1.3644, "lon": 103.9915}
    ],
    "costing": "auto"
  }'
```

## Project Structure

```
valhalla/
├── .github/workflows/      # CI/CD automation
├── config/                 # Valhalla configuration
├── data/                   # OSM data and tiles
├── docs/                   # Complete documentation
│   ├── getting-started.md # Detailed setup guide
│   ├── architecture.md    # System architecture
│   └── deployment.md      # Production deployment
├── scripts/
│   ├── setup/             # Installation scripts
│   ├── data/              # Data pipeline
│   ├── validation/        # Testing scripts
│   └── benchmark/         # Performance testing
├── docker-compose.yml
└── README.md              # This file
```

## Documentation

| Document | Description |
|----------|-------------|
| **[Getting Started](docs/getting-started.md)** | Complete setup guide with examples |
| **[Architecture](docs/architecture.md)** | System design and components |
| **[Deployment](docs/deployment.md)** | Production deployment guide |
| **[Commands](docs/commands.md)** | Quick command reference |
| **[API Examples](docs/api-examples.md)** | API usage and integration |

## Deployment Options

### Docker (Recommended)
```bash
docker-compose up -d
```
✅ Easiest setup
✅ Consistent environment
✅ Automatic tile building

### Native (Best Performance)
```bash
./scripts/setup/install-valhalla-wsl.sh
./scripts/data/download-singapore.sh
./scripts/data/build-tiles.sh
./scripts/run-valhalla-service.sh --background
```
✅ Better performance
✅ More control
✅ Direct system access

## Testing & Validation

```bash
# Run validation suite
./scripts/validation/validate-routing.sh

# Run performance benchmarks
./scripts/benchmark/run-benchmarks.sh

# Run API tests
python scripts/test_api.py
```

## API Endpoints

| Endpoint | Purpose |
|----------|---------|
| `POST /route` | Turn-by-turn directions |
| `POST /optimized_route` | Multi-waypoint optimization (TSP) |
| `POST /isochrone` | Reachability analysis |
| `POST /sources_to_targets` | Distance/time matrix |
| `POST /trace_route` | GPS trace map matching |
| `GET /status` | Service health check |

## Routing Profiles

- **auto** - Car routing with highways
- **bicycle** - Bicycle routing with bike lanes
- **pedestrian** - Walking routes
- **motorcycle** - Motorcycle routing
- **truck** - Truck routing with restrictions
- **bus** - Bus routing

## Performance Targets

| Route Type | Target P95 | Distance |
|------------|-----------|----------|
| Short | <100ms | <10km |
| Medium | <300ms | 10-25km |
| Long | <500ms | >25km |

## Requirements

### Docker Deployment
- **macOS**: Docker Desktop 20.10+ (macOS 10.15+)
- **Linux**: Docker 20.10+, docker-compose
- **Windows**: Docker Desktop 20.10+ with WSL2
- 16GB RAM
- 20GB disk space

### Native Deployment
- **macOS**: macOS 10.15+, Homebrew, Xcode Command Line Tools
- **Linux**: Ubuntu 20.04+ or similar
- **Windows**: WSL2 with Ubuntu 20.04+
- 16GB RAM
- 20GB disk space
- gcc 9+, cmake 3.10+

## Development

### Run Tests
```bash
./scripts/validation/validate-routing.sh --report
```

### Rebuild Tiles
```bash
./scripts/data/build-tiles.sh --clean
```

### View Logs
```bash
# Docker
docker-compose logs -f valhalla

# Native
tail -f logs/valhalla-service.log
```

## CI/CD

GitHub Actions workflows:
- **Build & Test** - Automated testing on push/PR
- **OSM Update** - Weekly OSM data refresh

## Future Roadmap

- [ ] Real-time traffic integration (LTA DataMall)
- [ ] Multi-region support (Malaysia, Thailand)
- [ ] gRPC service interface
- [ ] Historical traffic patterns
- [ ] Advanced caching layer

## Contributing

See [CONTRIBUTING.md](docs/contributing.md) for guidelines.

## Troubleshooting

### Service Won't Start
```bash
docker-compose logs valhalla
docker-compose restart valhalla
```

### Tiles Not Building
Check RAM availability and disk space:
```bash
free -h
df -h
```

### API Errors
Verify coordinates are within Singapore bounds:
- Lat: 1.15 to 1.48
- Lon: 103.6 to 104.0

See [Troubleshooting Guide](docs/troubleshooting.md) for more.

## Resources

- [Valhalla Documentation](https://valhalla.github.io/valhalla/)
- [Valhalla API Reference](https://valhalla.github.io/valhalla/api/)
- [OpenStreetMap](https://www.openstreetmap.org/)
- [Geofabrik Downloads](https://download.geofabrik.de/)

## License

This project setup is MIT licensed. Valhalla routing engine is also MIT licensed.

## Support

- **Documentation**: Check `docs/` directory
- **Issues**: Use GitHub Issues
- **Valhalla Docs**: https://valhalla.github.io/valhalla/

---

**Ready to route!** Start with `docker-compose up -d` and check the [Getting Started Guide](docs/getting-started.md).

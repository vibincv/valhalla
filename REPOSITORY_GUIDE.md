# Valhalla Repository Guide

## 📁 Repository Structure

```
valhalla/
├── README.md                    # Main documentation
├── docker-compose.yml           # Service configuration
│
├── scripts/                     # All automation scripts
│   ├── maintenance.py           # Main maintenance script ⭐
│   └── tests/                   # Test scripts
│
├── services/                    # Microservices
│   ├── routing-plugins/         # ERP & Traffic plugins
│   │   ├── erp-plugin/         # Toll calculation
│   │   └── traffic-plugin/     # LTA data fetcher
│   └── valhalla-traffic-bridge/ # Traffic integration layer
│
├── docs/                        # Documentation
│   ├── ARCHITECTURE.md          # System design
│   ├── API_REFERENCE.md         # API documentation
│   ├── TILE_GENERATION_STATUS.md # Tile info
│   └── archived/                # Old documentation
│
├── data/                        # OSM data & tiles
│   ├── valhalla_tiles/         # Routing graph (735 files)
│   └── *.osm.pbf               # OpenStreetMap data
│
└── config/                      # Valhalla configuration
```

---

## 🚀 Quick Start

### **Start Services:**
```bash
# Basic routing
docker compose up

# With traffic integration
docker compose --profile traffic up

# With ERP tolls
docker compose --profile erp up

# Everything
docker compose --profile erp --profile traffic up
```

### **Health Check:**
```bash
python scripts/maintenance.py --check
```

### **Test Routing:**
```bash
python scripts/maintenance.py --test
```

---

## 📋 Key Scripts

### **Main Maintenance Script:** `scripts/maintenance.py`

```bash
# Check system health
python scripts/maintenance.py --check

# Download latest OSM data
python scripts/maintenance.py --update-osm

# Rebuild tiles
python scripts/maintenance.py --rebuild-tiles

# Full update (OSM + tiles)
python scripts/maintenance.py --full-update

# Test routing
python scripts/maintenance.py --test
```

**This is your primary tool for all maintenance tasks!**

---

## 📚 Documentation

### **Essential Docs:**

1. **README.md** - Main overview
2. **docs/ARCHITECTURE.md** - System architecture
3. **docs/API_REFERENCE.md** - API documentation
4. **docs/TILE_GENERATION_STATUS.md** - Tile generation info
5. **This file** - Repository guide

### **Archived Docs:**

Old documentation is in `docs/archived/` for reference.

---

## 🎯 Common Tasks

### **Daily:**
```bash
# Optional: Quick health check
python scripts/maintenance.py --check
```

### **Weekly:**
```bash
# Optional: Test routing
python scripts/maintenance.py --test
```

### **Quarterly (Every 2-3 months):**
```bash
# Update OSM data and rebuild tiles
python scripts/maintenance.py --full-update
```

---

## 🏗️ Services Architecture

### **Core Services:**

| Service | Port | Purpose |
|---------|------|---------|
| **Valhalla** | 8802 | Routing engine |
| **Traffic Plugin** | 8804 | LTA data fetcher |
| **Traffic Bridge** | 8805 | Traffic integration |
| **ERP Plugin** | 8803 | Toll calculation (optional) |

### **Data Flow:**

```
User Request
  ↓
Traffic Bridge (8805)
  ├→ Valhalla (8802) - Base route
  ├→ Traffic Plugin (8804) - Live traffic
  └→ Combined traffic-aware route
```

---

## 📊 System Features

### **Traffic Integration:**
- ✅ All 3 LTA APIs active
  - TrafficIncidents (accidents, breakdowns)
  - TrafficSpeedBands (city road speeds)
  - EstTravelTimes (expressway times)
- ✅ 95-100% confidence routing
- ✅ Real-time updates (every 2-5 minutes)

### **Coverage:**
- ✅ Complete Singapore road network
- ✅ 735 Valhalla tiles (619 MB)
- ✅ 500 roads with speed data
- ✅ 192 expressway segments
- ✅ 364 OSM-LTA mappings

---

## 🔧 Configuration Files

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Service configuration |
| `config/valhalla.json` | Valhalla settings |
| `.env` | Environment variables (LTA API key) |

---

## 📈 Maintenance Schedule

### **Valhalla Tiles:**
- **Update frequency:** Every 2-3 months
- **Method:** `python scripts/maintenance.py --full-update`
- **Duration:** 60 minutes (automatic)

### **LTA Traffic Data:**
- **Update frequency:** Every 2-5 minutes
- **Method:** Automatic (no action needed)
- **Status:** Always fresh

---

## ✅ Repository Status

**Current State:**
- ✅ Clean, organized structure
- ✅ All scripts in scripts/
- ✅ All docs in docs/
- ✅ Services properly organized
- ✅ Production ready

**What Was Cleaned:**
- ❌ Removed 6+ redundant files
- ❌ Archived 4 old docs
- ❌ Consolidated scripts
- ❌ Removed test files from root

---

## 🎓 For Developers

### **Adding New Features:**
1. Services go in `services/`
2. Scripts go in `scripts/`
3. Documentation goes in `docs/`
4. Tests go in `scripts/tests/`

### **Testing:**
```bash
# Test routing
python scripts/maintenance.py --test

# Run specific tests
python scripts/tests/*.py
```

---

## 📞 Quick Reference

```bash
# Health check
python scripts/maintenance.py --check

# Update system (quarterly)
python scripts/maintenance.py --full-update

# Start services
docker compose --profile traffic up

# View logs
docker logs -f valhalla-singapore
docker logs -f traffic-bridge
docker logs -f traffic-plugin

# Stop services
docker compose down
```

---

## 🎯 Next Steps

1. ✅ Repository cleaned and organized
2. ✅ Documentation consolidated
3. ✅ Scripts organized
4. Review README.md
5. Commit changes: `git add . && git commit -m "Reorganize repository"`

---

**Status:** ✅ Clean, Organized, Production Ready
**Last Updated:** February 20, 2026
**Maintainer:** Your Team
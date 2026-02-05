# Multi-Region Setup Guide

Complete guide for configuring and managing multiple geographic regions in Valhalla.

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Configuration Structure](#configuration-structure)
4. [Adding a New Region](#adding-a-new-region)
5. [Region-Specific Vehicle Profiles](#region-specific-vehicle-profiles)
6. [Building Regional Tiles](#building-regional-tiles)
7. [Runtime Region Selection](#runtime-region-selection)
8. [Best Practices](#best-practices)
9. [Troubleshooting](#troubleshooting)

---

## Overview

Valhalla's multi-region system allows you to:

- Configure multiple geographic regions with independent settings
- Define region-specific vehicle profiles and routing preferences
- Build and manage tiles for different regions separately
- Apply region-specific restrictions, speed limits, and penalties

**Currently Configured Regions:**
- Singapore (enabled) - Production ready
- Thailand (disabled) - Ready for future expansion

---

## Architecture

### Configuration Files

```
config/
├── regions.json                    # Master region configuration
├── valhalla.json                   # Base Valhalla configuration
└── profiles/                       # Region-specific vehicle profiles
    ├── auto_singapore.json
    ├── motorcycle_singapore.json
    └── truck_singapore.json
```

### Data Organization

```
data/
├── osm/                            # OSM source data
│   └── singapore/
│       └── singapore-latest.osm.pbf
└── valhalla_tiles/                 # Built routing tiles
    └── singapore/
        └── [tile files]
```

---

## Configuration Structure

### regions.json Format

```json
{
  "regions": {
    "region_id": {
      "name": "Display Name",
      "enabled": true|false,
      "osm_source": "https://download.geofabrik.de/...",
      "bounds": {
        "min_lat": 1.15,
        "max_lat": 1.48,
        "min_lon": 103.6,
        "max_lon": 104.0
      },
      "tile_dir": "valhalla_tiles/region_id",
      "default_costing": "auto",
      "supported_costings": ["auto", "bicycle", ...],
      "costing_options": {
        "auto": { /* vehicle-specific settings */ },
        "motorcycle": { /* ... */ },
        "truck": { /* ... */ }
      },
      "timezone": "Asia/Singapore",
      "locale": "en-SG"
    }
  }
}
```

### Key Configuration Options

| Field | Description | Example |
|-------|-------------|---------|
| `name` | Human-readable region name | "Singapore" |
| `enabled` | Whether region is active | true |
| `osm_source` | Geofabrik download URL | "https://..." |
| `bounds` | Geographic bounding box | lat/lon coordinates |
| `tile_dir` | Relative path to tiles | "valhalla_tiles/singapore" |
| `default_costing` | Default routing profile | "auto" |
| `supported_costings` | Available vehicle types | ["auto", "truck", ...] |
| `timezone` | IANA timezone identifier | "Asia/Singapore" |
| `locale` | Language/region code | "en-SG" |

---

## Adding a New Region

### Method 1: Automated Script (Recommended)

Use the provided script to add a new region interactively:

```bash
./scripts/regions/add-region.sh vietnam
```

The script will prompt for:
- Display name
- OSM download URL
- Geographic bounds (lat/lon)
- Timezone
- Locale

**What it creates:**
- Region entry template
- Directory structure
- Default vehicle profiles
- Download script

### Method 2: Manual Configuration

#### Step 1: Update regions.json

Add a new entry under `regions`:

```json
{
  "regions": {
    "vietnam": {
      "name": "Vietnam",
      "enabled": false,
      "osm_source": "https://download.geofabrik.de/asia/vietnam-latest.osm.pbf",
      "bounds": {
        "min_lat": 8.18,
        "max_lat": 23.39,
        "min_lon": 102.14,
        "max_lon": 109.46
      },
      "tile_dir": "valhalla_tiles/vietnam",
      "default_costing": "auto",
      "supported_costings": ["auto", "bicycle", "pedestrian", "motorcycle", "bus", "truck"],
      "costing_options": {
        "auto": {
          "maneuver_penalty": 5,
          "use_highways": 1.0,
          "top_speed": 120
        },
        "motorcycle": {
          "maneuver_penalty": 5,
          "use_highways": 0.9
        },
        "truck": {
          "maneuver_penalty": 15,
          "height": 4.0,
          "weight": 40.0
        }
      },
      "timezone": "Asia/Ho_Chi_Minh",
      "locale": "vi-VN"
    }
  }
}
```

#### Step 2: Create Directory Structure

```bash
mkdir -p data/valhalla_tiles/vietnam
mkdir -p data/osm/vietnam
```

#### Step 3: Create Vehicle Profiles

Create profile files in `config/profiles/`:

**auto_vietnam.json:**
```json
{
  "costing": "auto",
  "name": "Vietnam Car Profile",
  "costing_options": {
    "auto": {
      "maneuver_penalty": 5,
      "use_highways": 1.0,
      "top_speed": 120
    }
  },
  "region_specific": {
    "speed_limits": {
      "expressway": 120,
      "urban": 60,
      "residential": 40
    }
  }
}
```

Repeat for `motorcycle_vietnam.json` and `truck_vietnam.json`.

#### Step 4: Create Download Script

Create `scripts/data/download-vietnam.sh`:

```bash
#!/bin/bash
set -e

OSM_URL="https://download.geofabrik.de/asia/vietnam-latest.osm.pbf"
OUTPUT_DIR="../../data/osm/vietnam"
mkdir -p "${OUTPUT_DIR}"

wget --continue -O "${OUTPUT_DIR}/vietnam-latest.osm.pbf" "${OSM_URL}"
```

Make it executable:
```bash
chmod +x scripts/data/download-vietnam.sh
```

---

## Region-Specific Vehicle Profiles

### Profile Structure

Each region can have customized vehicle profiles with region-specific characteristics:

```json
{
  "costing": "auto|motorcycle|truck|...",
  "name": "Profile Display Name",
  "costing_options": {
    "auto": {
      /* Standard Valhalla costing options */
    }
  },
  "region_specific": {
    /* Custom region rules */
  }
}
```

### Region-Specific Customizations

#### Singapore Example: ERP Zones

```json
"region_specific": {
  "erp_zones": {
    "enabled": true,
    "peak_hours": ["08:00-09:30", "18:00-20:00"],
    "cost_multiplier": 1.2
  },
  "cbd_restrictions": {
    "enabled": true,
    "restricted_hours": ["07:30-19:00"]
  }
}
```

#### Truck Profile: Height/Weight Restrictions

```json
"region_specific": {
  "weight_restrictions": {
    "urban_roads": {
      "max_weight": 24000,
      "max_axle_load": 7000
    }
  },
  "height_restrictions": {
    "underpasses": [
      {"location": "Chinatown", "max_height": 3.8}
    ]
  },
  "time_windows": {
    "delivery_hours": ["06:00-22:00"]
  }
}
```

### Supported Customizations by Vehicle Type

| Vehicle Type | Customizations |
|--------------|----------------|
| **Auto** | Speed limits, toll preferences, ERP zones, restricted areas |
| **Motorcycle** | Lane restrictions, parking rules, bus lane access |
| **Truck** | Weight/height/length limits, time windows, loading zones |
| **Bicycle** | Bike lane preferences, elevation penalties |
| **Pedestrian** | Crosswalk preferences, elevation penalties |

---

## Building Regional Tiles

### Build Single Region

```bash
./scripts/regions/build-region-tiles.sh singapore
```

### Build with Clean Rebuild

```bash
./scripts/regions/build-region-tiles.sh singapore --clean
```

### Build Multiple Regions

```bash
for region in singapore malaysia thailand; do
  ./scripts/regions/build-region-tiles.sh $region
done
```

### Build Process

1. **Download OSM Data** (if not present)
2. **Create Region-Specific Config** (temporary)
3. **Build Tiles** using `valhalla_build_tiles`
4. **Build Admin Boundaries** (optional)
5. **Verify Tile Count**
6. **Generate Statistics**

### Expected Build Times

| Region | OSM Size | Build Time | Tile Count |
|--------|----------|------------|------------|
| Singapore | 230 MB | 5-10 min | ~100 |
| Malaysia | 230 MB | 10-20 min | ~300 |
| Thailand | 400 MB | 20-30 min | ~500 |
| Indonesia | 800 MB | 30-60 min | ~1000 |

---

## Runtime Region Selection

### Method 1: Bounds-Based Auto-Detection

Valhalla automatically selects the appropriate region based on request coordinates:

```json
POST /route
{
  "locations": [
    {"lat": 1.2897, "lon": 103.8501},
    {"lat": 1.3644, "lon": 103.9915}
  ],
  "costing": "auto"
}
```

Valhalla checks which region's bounds contain the coordinates.

### Method 2: Explicit Region Parameter

Specify the region directly:

```json
POST /route
{
  "locations": [...],
  "costing": "auto",
  "region": "singapore"
}
```

### Method 3: Region-Specific Profiles

Use region-specific costing profiles:

```json
POST /route
{
  "locations": [...],
  "costing": "auto",
  "costing_options": {
    "auto": {
      /* Load from config/profiles/auto_singapore.json */
    }
  }
}
```

---

## Best Practices

### 1. Data Management

- **Keep OSM data updated**: Schedule weekly updates via CI/CD
- **Separate tile directories**: Never mix tiles from different regions
- **Backup tiles**: Store pre-built tiles for quick recovery
- **Version control configs**: Track regions.json and profiles in git

### 2. Profile Configuration

- **Start with defaults**: Use base profiles, customize incrementally
- **Test thoroughly**: Validate each customization with real routes
- **Document changes**: Note why specific penalties/costs were chosen
- **Regional experts**: Consult locals for accurate restrictions

### 3. Performance Optimization

- **Enable only needed regions**: Disable unused regions to save memory
- **Pre-build tiles**: Build tiles offline, don't build on production
- **Cache-friendly structure**: Keep tile directories on fast storage
- **Monitor per-region**: Track routing performance per region

### 4. Deployment Strategy

```bash
# Development
1. Add region configuration
2. Build tiles locally
3. Test routing
4. Validate performance

# Staging
5. Deploy configuration
6. Upload pre-built tiles
7. Run integration tests
8. Performance benchmarks

# Production
9. Blue-green deployment
10. Gradual rollout
11. Monitor metrics
12. Rollback plan ready
```

---

## Troubleshooting

### Region Not Found

**Symptom**: "Region 'xxx' not found in regions.json"

**Solutions:**
1. Check region name spelling in regions.json
2. Verify JSON syntax is valid
3. Ensure region entry exists under "regions" key

### Tiles Not Building

**Symptom**: "No tiles were created"

**Solutions:**
1. Check OSM file exists and is valid
2. Verify sufficient disk space (20GB+)
3. Check RAM availability (8GB+ recommended)
4. Review build logs: `logs/tile-build-[region]-[timestamp].log`
5. Try clean rebuild: `--clean` flag

### Coordinates Out of Bounds

**Symptom**: "No route found" for valid coordinates

**Solutions:**
1. Verify coordinates are within region bounds
2. Check if region is enabled: `"enabled": true`
3. Ensure tiles exist for the region
4. Validate tiles were built successfully

### Profile Not Loading

**Symptom**: Using default profile instead of region-specific

**Solutions:**
1. Check profile file exists: `config/profiles/[type]_[region].json`
2. Verify JSON syntax
3. Ensure profile name matches costing type
4. Restart Valhalla service

### Performance Issues

**Symptom**: Slow routing for specific region

**Solutions:**
1. Check tile size and fragmentation
2. Verify tiles are on fast storage (SSD)
3. Monitor RAM usage
4. Consider rebuilding tiles with optimizations
5. Profile region-specific queries

---

## Example: Adding Philippines

Complete walkthrough:

### Step 1: Run Add Script

```bash
./scripts/regions/add-region.sh philippines
```

Provide information when prompted:
- Display name: **Philippines**
- OSM URL: **https://download.geofabrik.de/asia/philippines-latest.osm.pbf**
- Min lat: **4.58**
- Max lat: **21.12**
- Min lon: **116.93**
- Max lon: **126.60**
- Timezone: **Asia/Manila**
- Locale: **fil-PH**

### Step 2: Update regions.json

Add the generated configuration to regions.json (manually or via script).

### Step 3: Download OSM Data

```bash
./scripts/data/download-philippines.sh
```

### Step 4: Build Tiles

```bash
./scripts/regions/build-region-tiles.sh philippines
```

### Step 5: Enable Region

Edit `config/regions.json`:
```json
"philippines": {
  "enabled": true,
  ...
}
```

### Step 6: Restart Service

```bash
docker-compose restart valhalla
# or
./scripts/run-valhalla-service.sh --restart
```

### Step 7: Test Routing

```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 14.5995, "lon": 120.9842},
      {"lat": 14.6091, "lon": 121.0223}
    ],
    "costing": "auto"
  }'
```

---

## API Examples

### Route with Region Hint

```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": 1.3521, "lon": 103.8198},
      {"lat": 1.2897, "lon": 103.8501}
    ],
    "costing": "auto",
    "region": "singapore",
    "costing_options": {
      "auto": {
        "use_tolls": 0.5
      }
    }
  }'
```

### Truck Routing with Regional Restrictions

```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [...],
    "costing": "truck",
    "region": "singapore",
    "costing_options": {
      "truck": {
        "height": 4.0,
        "weight": 30.0,
        "use_highways": 1.0
      }
    }
  }'
```

---

## Resources

- [Valhalla Costing Options](https://valhalla.github.io/valhalla/api/turn-by-turn/api-reference/)
- [Geofabrik OSM Downloads](https://download.geofabrik.de/)
- [IANA Timezone Database](https://www.iana.org/time-zones)
- [ISO 639 Language Codes](https://en.wikipedia.org/wiki/List_of_ISO_639-1_codes)

---

## Summary

Multi-region support enables:

✅ **Flexible Configuration** - Independent settings per region
✅ **Scalable Architecture** - Add regions without rebuilding everything
✅ **Region-Specific Routing** - Custom profiles for local rules
✅ **Easy Management** - Automated scripts for common operations
✅ **Production Ready** - Battle-tested patterns from GraphHopper

**Next Steps:**
1. Review existing region configurations
2. Add your target regions
3. Build and test tiles
4. Deploy to production
5. Monitor and optimize

For questions or issues, refer to the [Troubleshooting](#troubleshooting) section or check the main documentation.

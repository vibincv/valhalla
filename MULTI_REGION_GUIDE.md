# Multi-Region Support Guide

## 🌍 Adding New Regions to Valhalla

### ✅ **EASY: Basic Routing (No Traffic)**

To add New York routing **without traffic**, you only need:

```bash
# 1. Download New York OSM data
wget https://download.geofabrik.de/north-america/us/new-york-latest.osm.pbf
mv new-york-latest.osm.pbf data/

# 2. Generate New York tiles
docker run -v $(pwd)/data:/data ghcr.io/gis-ops/docker-valhalla/valhalla:latest \
  valhalla_build_tiles \
  --config /data/valhalla.json \
  /data/new-york-latest.osm.pbf

# 3. Restart Valhalla
docker-compose restart valhalla-singapore

# Done! New York routing works immediately
```

**No code changes needed!** Valhalla is region-agnostic.

---

## ⚠️ **CHALLENGING: Traffic Integration**

### **The Problem:**

Singapore uses **LTA DataMall APIs** (government-provided):
```
✅ TrafficIncidents API
✅ TrafficSpeedBands API
✅ EstTravelTimes API
```

New York has **completely different traffic APIs**:
```
❌ No LTA equivalent
🔄 Options:
   - NYC DOT Real-Time Traffic Speed Data
   - Google Maps Traffic API (paid)
   - HERE Traffic API (paid)
   - TomTom Traffic API (paid)
   - INRIX Traffic API (paid)
```

**Different APIs = Different data formats = Code changes needed**

---

## 🏗️ **Architecture for Multi-Region Support**

### **Current Architecture (Singapore-Only):**

```
User Request
    ↓
Valhalla (8802)
    ↓
Traffic Bridge (8805) ← Hardcoded for Singapore
    ↓
Traffic Plugin (8804) ← Hardcoded for LTA APIs
    ↓
LTA DataMall APIs
```

### **Proposed Multi-Region Architecture:**

```
User Request + Region Parameter
    ↓
Valhalla (8802)
    ↓
Traffic Bridge (8805) ← Region-aware router
    ↓
    ├─ Singapore → Traffic Plugin SG (8804)
    │                  ↓
    │              LTA DataMall APIs
    │
    └─ New York → Traffic Plugin NY (8806)
                       ↓
                   NYC DOT / Google APIs
```

---

## 📋 **What Needs to Change**

### **1. Traffic Plugin - Region-Specific Adapters**

**Current:** `services/routing-plugins/traffic-plugin/`
```python
# Hardcoded for Singapore LTA
class LTATrafficClient:
    def fetch_incidents(self):
        url = "http://datamall2.mytransport.sg/ltaodataservice/TrafficIncidents"
        # Singapore-specific logic
```

**Needed:** Region-specific plugins
```
services/routing-plugins/
├── traffic-plugin-singapore/
│   └── src/lta_client.py          ← Keep existing
└── traffic-plugin-newyork/
    └── src/nyc_traffic_client.py  ← New implementation
```

**Changes Required:**
- Create new `traffic-plugin-newyork` service
- Implement NYC traffic API client
- Different authentication (API keys)
- Different data formats

---

### **2. Traffic Bridge - Region Router**

**Current:** `services/valhalla-traffic-bridge/src/services/cost_calculator.py`
```python
# Hardcoded Singapore expressways
self.expressway_keywords = {
    "AYE": ["AYE", "AYER RAJAH EXPRESSWAY"],
    "PIE": ["PIE", "PAN ISLAND EXPRESSWAY"],
    # ... Singapore-specific
}
```

**Needed:** Region-aware logic
```python
class RegionConfig:
    SINGAPORE = {
        "expressways": ["AYE", "PIE", "ECP", "BKE", ...],
        "traffic_plugin_url": "http://traffic-plugin-sg:8804",
        "apis": ["incidents", "speed_bands", "travel_times"]
    }

    NEW_YORK = {
        "expressways": ["I-95", "I-278", "FDR Drive", ...],
        "traffic_plugin_url": "http://traffic-plugin-ny:8806",
        "apis": ["nyc_dot_speed", "google_traffic"]  # Different!
    }

async def calculate_cost(self, route_data: Dict, region: str):
    config = RegionConfig.get(region)
    # Use region-specific logic
```

**Changes Required:**
- Add region parameter to API requests
- Support multiple expressway keyword sets
- Route to correct traffic plugin per region
- Handle different API response formats

---

### **3. Docker Compose - Multiple Regions**

**Current:** `docker-compose.yml`
```yaml
services:
  valhalla-singapore:
    volumes:
      - ./data/valhalla_tiles:/custom_files  # Singapore tiles

  traffic-plugin:
    environment:
      LTA_API_KEY: ${LTA_API_KEY}  # Singapore only
```

**Needed:** Multi-region setup
```yaml
services:
  # Singapore setup
  valhalla-singapore:
    ports:
      - "8802:8002"
    volumes:
      - ./data/singapore/valhalla_tiles:/custom_files

  traffic-plugin-singapore:
    ports:
      - "8804:8000"
    environment:
      LTA_API_KEY: ${LTA_API_KEY}

  # New York setup
  valhalla-newyork:
    ports:
      - "8812:8002"  # Different port!
    volumes:
      - ./data/newyork/valhalla_tiles:/custom_files

  traffic-plugin-newyork:
    ports:
      - "8806:8000"
    environment:
      NYC_DOT_API_KEY: ${NYC_DOT_API_KEY}
      GOOGLE_TRAFFIC_API_KEY: ${GOOGLE_TRAFFIC_API_KEY}

  # Shared traffic bridge (region-aware)
  traffic-bridge:
    environment:
      SUPPORTED_REGIONS: "singapore,newyork"
```

**Changes Required:**
- Separate Valhalla instances per region
- Separate traffic plugins per region
- Region-aware traffic bridge
- Multiple API keys in .env

---

## 🔧 **Step-by-Step: Add New York**

### **Phase 1: Basic Routing (No Traffic)** ⭐ START HERE

```bash
# 1. Download New York OSM
mkdir -p data/newyork
cd data/newyork
wget https://download.geofabrik.de/north-america/us/new-york-latest.osm.pbf

# 2. Generate tiles
docker run -v $(pwd)/data/newyork:/data \
  ghcr.io/gis-ops/docker-valhalla/valhalla:latest \
  valhalla_build_tiles \
  --config /data/valhalla.json \
  /data/new-york-latest.osm.pbf

# 3. Update docker-compose.yml
# Add valhalla-newyork service on port 8812

# 4. Test
curl "http://localhost:8812/route" \
  -d '{"locations":[{"lat":40.7128,"lon":-74.0060},{"lat":40.7614,"lon":-73.9776}]}'

# ✅ Basic New York routing works!
```

**Estimated Time:** 2-3 hours (mostly tile generation)
**Code Changes:** Just docker-compose.yml
**Traffic:** None (basic routing only)

---

### **Phase 2: Add Traffic (NYC APIs)** ⚠️ MORE COMPLEX

```bash
# 1. Research NYC traffic APIs
# - NYC DOT: https://data.cityofnewyork.us/Transportation/
# - Google Maps: https://developers.google.com/maps/documentation/roads
# - HERE: https://developer.here.com/documentation/traffic-api

# 2. Create traffic-plugin-newyork
cp -r services/routing-plugins/traffic-plugin \
      services/routing-plugins/traffic-plugin-newyork

# 3. Modify src/nyc_traffic_client.py
# - Replace LTA API calls with NYC DOT/Google
# - Map NYC data format to Valhalla format
# - Handle NYC highway names (I-95, FDR, etc.)

# 4. Update traffic-bridge for multi-region
# - Add region parameter to endpoints
# - Route to correct plugin based on region
# - Handle different response formats

# 5. Update docker-compose.yml
# - Add traffic-plugin-newyork service
# - Add NYC API keys to environment

# 6. Test
curl "http://localhost:8812/route?traffic=true&region=newyork" \
  -d '{"locations":[...]}'
```

**Estimated Time:** 2-3 days
**Code Changes:**
- New traffic-plugin-newyork (copy + modify)
- Update traffic-bridge routing logic
- Update cost_calculator.py for NYC roads
**APIs Needed:** NYC DOT or paid service (Google/HERE)

---

## 💰 **Cost Considerations**

| Region | Traffic API | Cost |
|--------|------------|------|
| **Singapore** | LTA DataMall | **FREE** ✅ (government API) |
| **New York** | NYC DOT | **FREE** ✅ (limited data) |
| **New York** | Google Traffic | **PAID** 💰 ($5-40 per 1000 calls) |
| **New York** | HERE Traffic | **PAID** 💰 (varies) |

**Recommendation:** Start with NYC DOT free API, upgrade to paid if needed.

---

## 📊 **Summary Table**

| Feature | Difficulty | Time | Code Changes |
|---------|-----------|------|--------------|
| **Basic NY Routing** | ⭐ Easy | 2-3 hours | docker-compose.yml only |
| **Multi-Region Setup** | ⭐⭐ Medium | 1 day | docker-compose.yml, data structure |
| **NY Traffic (NYC DOT)** | ⭐⭐⭐ Hard | 2-3 days | New plugin, bridge updates |
| **NY Traffic (Google)** | ⭐⭐⭐⭐ Very Hard | 1 week | All of above + paid API integration |

---

## 🎯 **Recommendation**

### **If you just need basic routing:**
✅ **GO FOR IT!** - 2-3 hours, no code changes

### **If you need traffic integration:**
⚠️ **Consider the effort:**
- New York traffic APIs are different (not free like Singapore LTA)
- Need to create region-specific traffic plugins
- Need to update traffic bridge for multi-region routing
- Testing and validation required

### **Best Approach:**
1. **Start with basic routing** (easy, proves concept)
2. **Test with real NYC routes** (validate tiles work)
3. **Then decide** if traffic integration is worth the effort
4. **Use NYC DOT free API** to start (before paid services)

---

## 🚀 **Quick Start: Add NY Basic Routing**

Want to try it now? Here's the minimal setup:

```yaml
# Add to docker-compose.yml
valhalla-newyork:
  image: ghcr.io/gis-ops/docker-valhalla/valhalla:latest
  ports:
    - "8812:8002"
  volumes:
    - ./data/newyork/valhalla_tiles:/custom_files
  environment:
    - serve_tiles=True
  networks:
    - valhalla-network
```

Then:
```bash
# Download and generate NY tiles
python scripts/maintenance.py --region newyork --update-osm
python scripts/maintenance.py --region newyork --rebuild-tiles

# Start NY service
docker-compose up -d valhalla-newyork

# Test
curl "http://localhost:8812/route" -d '{
  "locations": [
    {"lat": 40.7128, "lon": -74.0060},
    {"lat": 40.7614, "lon": -73.9776}
  ],
  "costing": "auto"
}'
```

**Result:** Manhattan routing works in 2-3 hours! 🗽

---

## ❓ Questions to Consider

Before adding New York, ask yourself:

1. **Do you need traffic for NY?**
   - If NO → Easy! Just add tiles
   - If YES → Plan for API integration work

2. **What's your budget for traffic APIs?**
   - Free (NYC DOT) → Limited data
   - Paid (Google/HERE) → Better coverage, costs money

3. **How many regions will you eventually support?**
   - Just 2 (SG + NY) → Hardcode both
   - Many regions → Build proper multi-region framework

4. **Timeline?**
   - Need it this week → Basic routing only
   - Have 2-3 weeks → Full traffic integration

---

Let me know what you want to do! I can help you:
- Set up basic NY routing (quick)
- Design full multi-region architecture (comprehensive)
- Research NYC traffic APIs (detailed analysis)

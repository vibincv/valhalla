# Valhalla Regional Setup Guide

This guide shows how to adapt the Valhalla setup for any region in the world.

## 🌍 Regional Comparison

### Singapore Setup vs New York Setup

| Aspect | Singapore | New York |
|--------|-----------|----------|
| **OSM Source** | `malaysia-singapore-brunei-latest.osm.pbf` | `new-york-latest.osm.pbf` |
| **File Size** | ~400 MB | ~2.5 GB |
| **Tile Count** | ~735 tiles | ~8,000-10,000 tiles |
| **Build Time** | 5-10 minutes | 10-20 minutes |
| **Traffic API** | LTA DataMall (Singapore) | HERE/TomTom/NYC Open Data |
| **Traffic Integration** | Built-in (Phase 1+2 complete) | Optional (requires setup) |
| **Container Name** | `valhalla-singapore` | `valhalla-newyork` |
| **Port** | 8802 | 8802 |
| **Use Cases** | Singapore + Southern Malaysia | New York State |

---

## 🗺️ Setting Up for Any Region

### Step 1: Find Your OSM Data

Visit **Geofabrik** to find OSM extracts: https://download.geofabrik.de/

#### Popular Regions:

| Region | OSM URL | Approximate Size |
|--------|---------|------------------|
| **USA - California** | `https://download.geofabrik.de/north-america/us/california-latest.osm.pbf` | ~4 GB |
| **USA - Texas** | `https://download.geofabrik.de/north-america/us/texas-latest.osm.pbf` | ~2.5 GB |
| **USA - Florida** | `https://download.geofabrik.de/north-america/us/florida-latest.osm.pbf` | ~1.5 GB |
| **UK - England** | `https://download.geofabrik.de/europe/great-britain/england-latest.osm.pbf` | ~2 GB |
| **Germany** | `https://download.geofabrik.de/europe/germany-latest.osm.pbf` | ~3.5 GB |
| **France** | `https://download.geofabrik.de/europe/france-latest.osm.pbf` | ~3.8 GB |
| **Japan** | `https://download.geofabrik.de/asia/japan-latest.osm.pbf` | ~2 GB |
| **Australia** | `https://download.geofabrik.de/australia-oceania/australia-latest.osm.pbf` | ~2 GB |
| **Canada** | `https://download.geofabrik.de/north-america/canada-latest.osm.pbf` | ~4 GB |
| **Italy** | `https://download.geofabrik.de/europe/italy-latest.osm.pbf` | ~2.5 GB |
| **Spain** | `https://download.geofabrik.de/europe/spain-latest.osm.pbf` | ~2.3 GB |
| **Netherlands** | `https://download.geofabrik.de/europe/netherlands-latest.osm.pbf` | ~800 MB |
| **India** | `https://download.geofabrik.de/asia/india-latest.osm.pbf` | ~2 GB |
| **Thailand** | `https://download.geofabrik.de/asia/thailand-latest.osm.pbf` | ~500 MB |
| **UAE** | `https://download.geofabrik.de/asia/gcc-states-latest.osm.pbf` | ~400 MB |

**City-Specific Extracts:**
- Los Angeles: Extract from California
- London: Extract from England
- Tokyo: Extract from Japan
- Toronto: Extract from Canada

---

## 🔧 Generic Setup Template

### 1. Create Docker Compose File

```yaml
# docker-compose.{region}.yml
version: '3.8'

services:
  valhalla-{region}:
    image: ghcr.io/gis-ops/docker-valhalla/valhalla:latest
    container_name: valhalla-{region}
    ports:
      - "8802:8002"
    volumes:
      - ./data:/custom_files
      - ./config/valhalla.{region}.json:/config/valhalla.json
    environment:
      - tile_urls=/custom_files/{region}-latest.osm.pbf
      - build_elevation=false
      - build_admins=true
      - build_time_zones=true
      - force_rebuild=false
      - serve_tiles=true
      - use_tiles_ignore_pbf=true
    restart: unless-stopped
    networks:
      - valhalla-network

networks:
  valhalla-network:
    driver: bridge
```

### 2. Download OSM Data

```bash
# Replace with your region's URL
curl -L -o data/{region}-latest.osm.pbf \
  https://download.geofabrik.de/{continent}/{country}/{region}-latest.osm.pbf
```

### 3. Copy Valhalla Config

```bash
# Copy base config
cp config/valhalla.newyork.json config/valhalla.{region}.json

# No changes needed unless you want custom limits
```

### 4. Start Valhalla

```bash
docker compose -f docker-compose.{region}.yml up -d

# Monitor progress
docker logs -f valhalla-{region}

# Wait 10-30 minutes depending on region size
```

### 5. Test

```bash
curl -X POST http://localhost:8802/route \
  -H "Content-Type: application/json" \
  -d '{
    "locations": [
      {"lat": YOUR_START_LAT, "lon": YOUR_START_LON},
      {"lat": YOUR_END_LAT, "lon": YOUR_END_LON}
    ],
    "costing": "auto"
  }'
```

---

## 🚦 Traffic Integration by Region

### 1. United States

**NYC (New York):**
- **NYC Open Data:** https://opendata.cityofnewyork.us
- **511 NY:** https://511ny.org/
- **HERE Traffic API:** Commercial
- **TomTom Traffic:** Commercial

**California:**
- **Caltrans PeMS:** https://pems.dot.ca.gov/
- **511.org:** https://511.org/
- **HERE/TomTom:** Commercial

**General US:**
- **HERE Traffic API:** https://developer.here.com/
- **TomTom Traffic:** https://developer.tomtom.com/
- **Google Maps Platform:** https://cloud.google.com/maps-platform

### 2. Singapore

**Singapore (Built-in):**
- **LTA DataMall:** https://datamall.lta.gov.sg/
- **Traffic Speed Bands API** ✅ Integrated
- **Traffic Incidents API** ✅ Integrated

### 3. United Kingdom

**UK:**
- **Highways England:** https://data.gov.uk/
- **TfL (London):** https://api.tfl.gov.uk/
- **HERE/TomTom:** Commercial

### 4. Europe

**Germany:**
- **BASt (Federal Highway):** https://www.bast.de/
- **HERE/TomTom:** Commercial

**France:**
- **Bison Futé:** https://www.bison-fute.gouv.fr/
- **HERE/TomTom:** Commercial

### 5. Asia

**Japan:**
- **JARTIC:** https://www.jartic.or.jp/
- **HERE/TomTom:** Commercial

**India:**
- **Govt Traffic APIs** (limited)
- **HERE/TomTom:** Commercial

**Thailand:**
- **DLT Traffic:** Limited availability
- **HERE/TomTom:** Commercial

### 6. Australia

**Australia:**
- **Open Data Portals:** State-specific
- **HERE/TomTom:** Commercial

### 7. Middle East

**UAE:**
- **RTA Dubai:** https://www.rta.ae/
- **HERE/TomTom:** Commercial

---

## 📊 Resource Requirements by Region Size

| Region Size | OSM File | RAM Required | Disk Space | Build Time |
|-------------|----------|--------------|------------|------------|
| **Small** (City) | <500 MB | 4 GB | 10 GB | 5-10 min |
| **Medium** (State) | 500 MB - 2 GB | 8 GB | 20 GB | 10-20 min |
| **Large** (Country) | 2-4 GB | 16 GB | 40 GB | 20-40 min |
| **Very Large** (Continent) | >4 GB | 32 GB | 80 GB | 40-90 min |

---

## 🛠️ Multi-Region Setup

### Running Multiple Regions Simultaneously

You can run Valhalla for multiple regions at once on different ports:

```yaml
# docker-compose.multi.yml
version: '3.8'

services:
  valhalla-newyork:
    image: ghcr.io/gis-ops/docker-valhalla/valhalla:latest
    container_name: valhalla-newyork
    ports:
      - "8802:8002"
    volumes:
      - ./data/newyork:/custom_files
      - ./config/valhalla.newyork.json:/config/valhalla.json
    environment:
      - tile_urls=/custom_files/new-york-latest.osm.pbf
    restart: unless-stopped

  valhalla-california:
    image: ghcr.io/gis-ops/docker-valhalla/valhalla:latest
    container_name: valhalla-california
    ports:
      - "8803:8002"
    volumes:
      - ./data/california:/custom_files
      - ./config/valhalla.california.json:/config/valhalla.json
    environment:
      - tile_urls=/custom_files/california-latest.osm.pbf
    restart: unless-stopped

  valhalla-uk:
    image: ghcr.io/gis-ops/docker-valhalla/valhalla:latest
    container_name: valhalla-uk
    ports:
      - "8804:8002"
    volumes:
      - ./data/uk:/custom_files
      - ./config/valhalla.uk.json:/config/valhalla.json
    environment:
      - tile_urls=/custom_files/england-latest.osm.pbf
    restart: unless-stopped
```

**Access:**
- New York: `http://localhost:8802`
- California: `http://localhost:8803`
- UK: `http://localhost:8804`

---

## 📝 Quick Setup Checklist

For any new region:

- [ ] Find OSM extract on Geofabrik
- [ ] Check file size and disk space
- [ ] Download OSM PBF file
- [ ] Create docker-compose.{region}.yml
- [ ] Copy Valhalla config
- [ ] Start Docker container
- [ ] Wait for tile generation (10-30 min)
- [ ] Test with /status endpoint
- [ ] Test sample route
- [ ] (Optional) Add traffic integration
- [ ] (Optional) Set up monitoring

---

## 🔗 Useful Resources

- **Geofabrik Downloads:** https://download.geofabrik.de/
- **Valhalla Docs:** https://valhalla.github.io/valhalla/
- **OSM Wiki:** https://wiki.openstreetmap.org/
- **Docker Valhalla:** https://github.com/gis-ops/docker-valhalla
- **Traffic APIs Comparison:** See `docs/COMPARISONS.md` (Singapore repo)

---

## 💡 Pro Tips

1. **Start Small:** Test with a city extract before downloading entire countries
2. **Use SSD:** Tile generation is I/O intensive
3. **Allocate RAM:** Give Docker at least 8GB for medium regions
4. **Monitor First Build:** Watch logs to see progress and catch errors early
5. **Update Regularly:** OSM data updates weekly, rebuild tiles monthly
6. **Cache Tiles:** Keep `valhalla_tiles.tar` for faster restarts
7. **Load Balance:** Use nginx/traefik for multiple instances
8. **Backup Configs:** Version control your docker-compose and config files

---

## 🆘 Getting Help

**Common Issues:**
- **Out of memory:** Increase Docker RAM allocation
- **Tile generation stuck:** Check logs, may need more time
- **Route not found:** Ensure coordinates are within region
- **Port conflict:** Change port mapping in docker-compose.yml

**Support Resources:**
- GitHub Issues: https://github.com/valhalla/valhalla/issues
- Stack Overflow: `[valhalla]` tag
- Valhalla Slack: https://valhalla.slack.com/

---

## 📄 License

- Valhalla: MIT License
- OpenStreetMap Data: ODbL License
- This Guide: Public Domain

---

**Ready to route anywhere in the world! 🌍🚀**

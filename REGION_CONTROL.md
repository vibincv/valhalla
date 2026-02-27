# Region Control Guide

## 🌍 Enable/Disable Regions on Demand

Once both Singapore and New York are set up, you can control which regions run independently.

---

## 🎯 **Start/Stop Individual Regions**

### **Run Only Singapore** (Default)
```bash
# Start only Singapore services
docker-compose up -d valhalla-singapore

# Or if you want Singapore with traffic
docker-compose up -d valhalla-singapore traffic-plugin traffic-bridge redis-traffic postgres-traffic
```

### **Run Only New York**
```bash
# Start only New York (basic routing, no traffic)
docker-compose up -d valhalla-newyork
```

### **Run Both Regions**
```bash
# Start both Singapore and New York
docker-compose up -d valhalla-singapore valhalla-newyork

# Or with Singapore traffic services
docker-compose up -d valhalla-singapore valhalla-newyork traffic-plugin traffic-bridge
```

### **Stop New York (Keep Singapore Running)**
```bash
# Stop only New York
docker-compose stop valhalla-newyork

# Or remove completely (frees memory)
docker-compose rm -f valhalla-newyork
```

### **Stop All Regions**
```bash
# Stop everything
docker-compose down
```

---

## 💾 **What Happens When Disabled?**

### **When New York is STOPPED:**
```
✅ Tiles remain on disk (data/newyork/valhalla_tiles/)
✅ OSM data remains (data/newyork/new-york-latest.osm.pbf)
✅ No memory/CPU usage
✅ Port 8812 freed
❌ Cannot route in New York (service not running)
```

### **When New York is RUNNING:**
```
✅ Can route in New York (http://localhost:8812)
⚠️ Uses ~1-2 GB RAM
⚠️ Uses ~500 MB disk (tiles)
⚠️ Port 8812 occupied
```

---

## 🔄 **Common Scenarios**

### **Scenario 1: Daily Use (Singapore Only)**
```bash
# Start only what you need
docker-compose up -d valhalla-singapore traffic-plugin traffic-bridge

# Result: Singapore with traffic, New York offline
# Memory saved: ~1-2 GB
```

### **Scenario 2: Testing New York**
```bash
# Add New York temporarily
docker-compose up -d valhalla-newyork

# Test routes...

# Stop when done
docker-compose stop valhalla-newyork
```

### **Scenario 3: Both Regions Active**
```bash
# Run both for multi-region API
docker-compose up -d valhalla-singapore valhalla-newyork traffic-plugin traffic-bridge

# Singapore: http://localhost:8802/route
# New York:  http://localhost:8812/route
```

### **Scenario 4: Development (Everything)**
```bash
# Start all services for testing
docker-compose up -d

# Check what's running
docker-compose ps
```

---

## 🎮 **Quick Commands**

### **Check What's Running**
```bash
docker-compose ps

# Example output:
# NAME                  STATUS          PORTS
# valhalla-singapore    Up 2 hours      0.0.0.0:8802->8002/tcp
# valhalla-newyork      Up 2 hours      0.0.0.0:8812->8002/tcp
# traffic-plugin        Up 2 hours      0.0.0.0:8804->8000/tcp
```

### **Check Memory Usage**
```bash
docker stats --no-stream

# Example output:
# CONTAINER            MEM USAGE
# valhalla-singapore   1.2 GB
# valhalla-newyork     1.1 GB
# traffic-bridge       150 MB
```

### **Start Specific Services**
```bash
# List available services
docker-compose config --services

# Start specific ones
docker-compose up -d <service-name>
```

---

## 📊 **Resource Comparison**

| Configuration | Memory | Disk | Ports Used |
|--------------|--------|------|------------|
| **Singapore Only** | ~1.5 GB | 619 MB | 8802, 8804, 8805 |
| **New York Only** | ~1.2 GB | 500 MB | 8812 |
| **Both Regions** | ~2.7 GB | 1.1 GB | 8802, 8812, 8804, 8805 |
| **All Stopped** | 0 MB | 1.1 GB | None |

---

## 🚀 **Pro Tip: Use Profiles (Optional)**

You can make this even cleaner by adding profiles to docker-compose.yml:

### **Update docker-compose.yml:**
```yaml
services:
  valhalla-singapore:
    # existing config...
    profiles: ["singapore", "all"]

  valhalla-newyork:
    # existing config...
    profiles: ["newyork", "all"]

  traffic-plugin:
    # existing config...
    profiles: ["singapore", "all"]
```

### **Then use:**
```bash
# Start only Singapore
docker-compose --profile singapore up -d

# Start only New York
docker-compose --profile newyork up -d

# Start both
docker-compose --profile all up -d
```

---

## 🛑 **Completely Remove New York (If Needed)**

If you want to completely remove New York:

### **1. Stop and remove container:**
```bash
docker-compose rm -sf valhalla-newyork
```

### **2. Delete data (optional - frees disk):**
```bash
rm -rf data/newyork/
```

### **3. Remove from docker-compose.yml:**
Delete the `valhalla-newyork` service section

### **4. Free Docker space:**
```bash
docker system prune -a
```

---

## ✅ **Best Practice**

### **For Production:**
```bash
# Only run what you need
docker-compose up -d valhalla-singapore traffic-plugin traffic-bridge

# New York stays installed but offline (tiles on disk, ready to enable)
```

### **For Development/Testing:**
```bash
# Run everything
docker-compose up -d
```

### **For Demos:**
```bash
# Start both regions
docker-compose up -d valhalla-singapore valhalla-newyork
```

---

## 🎯 **Summary**

**Question:** Can New York be disabled?
**Answer:** ✅ **YES! Absolutely!**

```bash
# Install once (tiles generated, ~2-3 hours)
# Then control anytime:

docker-compose up -d valhalla-newyork     # Enable
docker-compose stop valhalla-newyork      # Disable
docker-compose rm -f valhalla-newyork     # Remove container
rm -rf data/newyork/                      # Delete data
```

**The tiles stay on disk, so you can enable/disable instantly without regenerating!**

---

## 💡 **Think of it like this:**

```
New York Setup = One-time installation (2-3 hours)
    ↓
Tiles saved to disk (data/newyork/)
    ↓
Enable when needed:  docker-compose up -d valhalla-newyork (instant!)
Disable when not:    docker-compose stop valhalla-newyork (instant!)
    ↓
No regeneration needed - tiles already exist!
```

**It's like installing an app once, then opening/closing it as needed.** 🎯

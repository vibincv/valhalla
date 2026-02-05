GRAPHHOPPER MULTI-REGION ANALYSIS - EXECUTIVE SUMMARY
======================================================

1. CONFIGURATION FILE STRUCTURE
==============================
- YAML-based config (config-example.yml) at C:\Users\Vibin\Workspace\graphhopper\config-example.yml
- Main sections: graphhopper (routing), server (http), logging
- Multi-region: Separate config files per region (config-berlin.yml, config-singapore.yml)
- Configuration inheritance through environment variable overrides

Key GraphHopper Config Properties:
- datareader.file: OSM input file per region
- graph.location: Cache location per region (e.g., "graphs/singapore")
- profiles: Array of routing profiles (car, bike, truck, etc)
- profiles_ch: Profiles for speed mode preparation (Contraction Hierarchies)
- profiles_lm: Profiles for hybrid mode (Landmarks)
- custom_areas.directory: Region-specific GeoJSON polygons
- import.osm.ignored_highways: Region-specific highway exclusions

2. VEHICLE PROFILES & RESTRICTIONS
===================================
- Each profile defined in config.yml with: name, custom_model_files, turn_costs
- Custom models in JSON format (15 built-in models in core/src/main/resources/com/graphhopper/custom_models/)
- Models define: priority rules, speed limits, restrictions per road/vehicle type
- Turn costs enable realistic turn restrictions enforcement
- Region-specific variants: auto_sg.json, motorcycle_sg.json for Singapore

Key Model Files:
C:\Users\Vibin\Workspace\graphhopper\core\src\main\resources\com\graphhopper\custom_models\
- car.json, bike.json, truck.json, motorcycle.json, etc.
- Each defines "priority" (accessibility), "speed" (limits), "distance_influence"

3. DATA DIRECTORY ORGANIZATION
===============================
Recommended multi-region structure:

configs/
├── config-base.yml
├── singapore/
│   ├── config.yml
│   ├── profiles/
│   │   └── auto_sg.json, motorcycle_sg.json
│   └── custom_models/

data/
├── osm/
│   └── singapore-latest.osm.pbf, malaysia-latest.osm.pbf
├── graphs/
│   ├── singapore/graph-cache/
│   └── malaysia/graph-cache/

Each graph.location is independent: nodes, edges, geometry, CH/LM indices

4. REGION SELECTION AT RUNTIME
================================
- GraphHopper has NO built-in multi-region support
- Solution: API gateway (Nginx) routes by bounding boxes
- Nginx config checks coordinates and routes to correct instance (port 8989, 8990, 8991)
- ProfileResolver (C:\Users\Vibin\Workspace\graphhopper\web-bundle\src\main\java\com\graphhopper\http\ProfileResolver.java) handles profile selection within instance

Runtime Request Flow:
API Gateway (coordinates) -> Determine Region -> Route to Instance (port) -> ProfileResolver -> Execute Route

5. MULTI-REGION SCRIPTS & AUTOMATION
=====================================
Three key scripts needed:

build-all-regions.sh:
- For each region: download OSM, import graph, prepare CH/LM
- Uses: java ... GraphHopperApplication import config.yml

start-instances.sh:
- Start separate JVM per region with different ports and config files
- Each gets: -Ddw.graphhopper.datareader.file=REGION.osm.pbf -Ddw.server.application_connectors.0.port=PORT

monitor-regions.sh:
- Health checks on each instance port
- Auto-restart on failure

6. KEY ARCHITECTURAL DIFFERENCES
=================================
GraphHopper vs Valhalla:

GraphHopper:
- One instance = one graph (one region)
- Horizontal scaling (multiple JVMs)
- Profile system flexible per instance
- Configuration per region file
- Instance coordination at gateway level

Valhalla:
- One instance = multiple tiles (multiple regions)
- Vertical scaling (single process)
- Profiles global/consistent
- Single configuration file
- Internal tile management

7. APPLICABLE PATTERNS FOR VALHALLA
====================================
1. Configuration Externalization
   - Separate YAML/JSON per region with inheritance
   - Environment variable overrides

2. Profile Management
   - Region-specific profile variants
   - Separate profile definition files

3. Directory Organization
   - configs/region/, data/region/
   - Separation of concerns

4. Runtime Region Selection
   - Bounds-checking for region routing
   - Region hints in requests

5. Automation Patterns
   - Independent region builds
   - Per-region health monitoring

8. IMPORTANT FILES REFERENCED
=============================
Main configuration:
C:\Users\Vibin\Workspace\graphhopper\config-example.yml

Core classes:
C:\Users\Vibin\Workspace\graphhopper\core\src\main\java\com\graphhopper\GraphHopperConfig.java (168 lines)
C:\Users\Vibin\Workspace\graphhopper\core\src\main\java\com\graphhopper\GraphHopper.java (1588 lines)
C:\Users\Vibin\Workspace\graphhopper\core\src\main\java\com\graphhopper\config\Profile.java

Profile resolution:
C:\Users\Vibin\Workspace\graphhopper\web-bundle\src\main\java\com\graphhopper\http\ProfileResolver.java (71 lines)

Custom models (15 profiles):
C:\Users\Vibin\Workspace\graphhopper\core\src\main\resources\com\graphhopper\custom_models\

Example:
C:\Users\Vibin\Workspace\graphhopper\example\src\main\java\com\graphhopper\example\RoutingExample.java

Documentation:
C:\Users\Vibin\Workspace\graphhopper\docs\core\profiles.md
C:\Users\Vibin\Workspace\graphhopper\docs\core\deploy.md

9. RECOMMENDED VALHALLA IMPLEMENTATION
=======================================
Phase 1: Extract Region Configuration
- Create regions.json: defines region bounds, tile directories
- Add region detection logic in loki/service

Phase 2: Profile Variants
- Create profiles/ directory with region-specific variants
- Implement profile inheritance/composition

Phase 3: Automation
- Build scripts per region
- Health monitoring per region
- Rolling updates per region

10. CONCLUSION
==============
GraphHopper's multi-instance architecture shows how configuration management and 
bounds-based routing can handle multiple regions. While Valhalla's tile architecture 
is superior, it can adopt:

- Configuration inheritance patterns
- Region-specific profile variants
- Bounds-based runtime region selection
- Organized directory structures
- Automated region management scripts

Key Insight: Multi-region support = configuration + orchestration, not architectural change

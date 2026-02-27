"""
Valhalla Singapore Routing Engine — Full Startup Script
========================================================
Starts all services from scratch to fully running state.

Usage:
    python start.py                  # Start standard stack (routing + traffic)
    python start.py --with-erp       # Start full stack including ERP toll plugin
    python start.py --stop           # Stop all services
    python start.py --status         # Check status of running services
    python start.py --rebuild-mapping # Rebuild OSM-LTA road mapping after start
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

import urllib.request
import urllib.error
import json

# Force UTF-8 output on Windows so Unicode symbols work in any terminal
if platform.system() == "Windows":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# ── Colours ──────────────────────────────────────────────────────────────────

USE_COLOR = sys.stdout.isatty() and platform.system() != "Windows" or (
    platform.system() == "Windows" and os.environ.get("WT_SESSION")  # Windows Terminal
)


def _c(code: str, text: str) -> str:
    if not USE_COLOR:
        return text
    codes = {
        "green": "\033[92m", "red": "\033[91m", "yellow": "\033[93m",
        "cyan": "\033[96m", "bold": "\033[1m", "dim": "\033[2m", "reset": "\033[0m",
    }
    return f"{codes.get(code, '')}{text}{codes['reset']}"


def ok(msg: str):    print(f"  {_c('green', '[OK]')} {msg}")
def fail(msg: str):  print(f"  {_c('red', '[FAIL]')} {msg}")
def info(msg: str):  print(f"  {_c('yellow', '-->')} {msg}")
def step(msg: str):  print(f"\n{_c('cyan', _c('bold', msg))}")
def banner(msg: str):
    width = 60
    print(_c("cyan", "=" * width))
    print(_c("cyan", _c("bold", f"  {msg}")))
    print(_c("cyan", "=" * width))


# ── Config ────────────────────────────────────────────────────────────────────

ROOT = Path(__file__).parent.resolve()

SERVICES = {
    "valhalla":       {"port": 8802, "health": "http://localhost:8802/status",  "name": "Valhalla Engine"},
    "traffic-plugin": {"port": 8804, "health": "http://localhost:8804/health",  "name": "Traffic Plugin"},
    "traffic-bridge": {"port": 8805, "health": "http://localhost:8805/health",  "name": "Traffic Bridge"},
    "postgres-traffic":{"port": 5434, "health": None,                           "name": "PostgreSQL (traffic)"},
    "redis-traffic":  {"port": 6380, "health": None,                            "name": "Redis (traffic)"},
}

ERP_SERVICES = {
    "erp-plugin":    {"port": 8803, "health": "http://localhost:8803/health",  "name": "ERP Plugin"},
    "postgres-erp":  {"port": 5433, "health": None,                            "name": "PostgreSQL (ERP)"},
    "mongo-erp":     {"port": 27017,"health": None,                            "name": "MongoDB (ERP)"},
    "redis-erp":     {"port": 6381, "health": None,                            "name": "Redis (ERP)"},
}

VALHALLA_TILES_DIR = ROOT / "data" / "valhalla_tiles"
ENV_FILE = ROOT / ".env"

# ── Helpers ───────────────────────────────────────────────────────────────────

def run(cmd: list, cwd=None, capture=False, check=True) -> subprocess.CompletedProcess:
    """Run a subprocess command."""
    return subprocess.run(
        cmd, cwd=cwd or ROOT,
        capture_output=capture,
        text=True,
        check=check,
    )


def run_bg(cmd: list, cwd=None) -> subprocess.Popen:
    """Run a subprocess in the background."""
    return subprocess.Popen(
        cmd, cwd=cwd or ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def http_get(url: str, timeout: int = 5) -> dict | None:
    """Make an HTTP GET request and return parsed JSON or None."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "valhalla-start/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    except Exception:
        return None


def http_post(url: str, body: dict, timeout: int = 10) -> dict | None:
    """Make an HTTP POST request and return parsed JSON or None."""
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(
            url, data=data,
            headers={"Content-Type": "application/json", "User-Agent": "valhalla-start/1.0"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    except Exception:
        return None


def wait_for_health(url: str, name: str, timeout: int = 120, interval: int = 3) -> bool:
    """Poll a health endpoint until it responds 200 or timeout."""
    deadline = time.time() + timeout
    dots = 0
    while time.time() < deadline:
        result = http_get(url, timeout=5)
        if result is not None:
            print()
            return True
        print(f"\r  {_c('yellow', '→')} Waiting for {name}{'.' * (dots % 4 + 1)}   ", end="", flush=True)
        dots += 1
        time.sleep(interval)
    print()
    return False


def docker_compose_cmd() -> list:
    """Return the correct docker compose command for this system."""
    # Docker Compose v2 (plugin)
    result = subprocess.run(["docker", "compose", "version"], capture_output=True, text=True)
    if result.returncode == 0:
        return ["docker", "compose"]
    # Docker Compose v1 (standalone)
    result = subprocess.run(["docker-compose", "version"], capture_output=True, text=True)
    if result.returncode == 0:
        return ["docker-compose"]
    return None


# ── Step 1: Preflight checks ──────────────────────────────────────────────────

def check_prerequisites() -> bool:
    step("Step 1/7 — Preflight Checks")
    all_ok = True

    # Docker daemon
    result = subprocess.run(["docker", "info"], capture_output=True, text=True)
    if result.returncode == 0:
        ok("Docker daemon is running")
    else:
        fail("Docker is not running — please start Docker Desktop first")
        all_ok = False

    # Docker Compose
    dc = docker_compose_cmd()
    if dc:
        ok(f"Docker Compose found: {' '.join(dc)}")
    else:
        fail("Docker Compose not found — install Docker Desktop (includes Compose v2)")
        all_ok = False

    # Project root
    if (ROOT / "docker-compose.yml").exists():
        ok(f"Project root: {ROOT}")
    else:
        fail(f"docker-compose.yml not found in {ROOT}")
        all_ok = False

    return all_ok


# ── Step 2: Environment file ──────────────────────────────────────────────────

def check_env() -> bool:
    step("Step 2/7 — Environment Configuration")

    if ENV_FILE.exists():
        ok(f".env file found: {ENV_FILE}")
        # Read and validate key fields
        env_content = ENV_FILE.read_text()
        lines = {}
        for line in env_content.splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                lines[k.strip()] = v.strip()

        lta_key = lines.get("LTA_API_KEY", "")
        if not lta_key or lta_key in ("your_api_key_here", ""):
            fail("LTA_API_KEY is not set in .env")
            info("Get your key at: https://datamall.lta.gov.sg/content/datamall/en/request-for-api.html")
            info("Then set:  LTA_API_KEY=<your_key>  in .env")
            return False
        else:
            masked = lta_key[:6] + "..." + lta_key[-4:] if len(lta_key) > 12 else "***"
            ok(f"LTA_API_KEY present: {masked}")

        # Check traffic password
        if "POSTGRES_TRAFFIC_PASSWORD" not in lines:
            info("POSTGRES_TRAFFIC_PASSWORD not in .env — using default 'traffic_password'")

        return True
    else:
        # Create .env from template
        info(".env not found — creating from template")
        template = """\
# Valhalla Routing Engine — Environment Configuration
# =====================================================

# LTA DataMall API Key (REQUIRED)
# Get your key at: https://datamall.lta.gov.sg/content/datamall/en/request-for-api.html
LTA_API_KEY=your_lta_api_key_here

# PostgreSQL passwords
POSTGRES_PASSWORD=erp_password
POSTGRES_TRAFFIC_PASSWORD=traffic_password

# Redis L2 Cache for ERP
REDIS_ENABLED=true

# LTA ERP Rates Sync (2x daily at 00:00 and 12:00 SGT)
LTA_SYNC_ENABLED=false
"""
        ENV_FILE.write_text(template)
        fail(f".env created at {ENV_FILE}")
        fail("Please set LTA_API_KEY in .env before starting")
        return False


# ── Step 3: Check tile data ───────────────────────────────────────────────────

def check_tiles() -> bool:
    step("Step 3/7 — Valhalla Tile Data")

    if not VALHALLA_TILES_DIR.exists():
        fail(f"Tile directory not found: {VALHALLA_TILES_DIR}")
        _print_tile_rebuild_instructions()
        return False

    tile_files = list(VALHALLA_TILES_DIR.rglob("*.gph"))
    if not tile_files:
        fail(f"No .gph tile files found in {VALHALLA_TILES_DIR}")
        _print_tile_rebuild_instructions()
        return False

    tile_count = len(tile_files)
    ok(f"Found {tile_count} routing tile files")

    if tile_count < 100:
        info(f"Warning: only {tile_count} tiles — a full Singapore build typically has ~735")

    # Check admin and timezone data
    admin_db = ROOT / "data" / "admin_data" / "admins.sqlite"
    tz_db = ROOT / "data" / "timezone_data" / "timezones.sqlite"

    if admin_db.exists():
        ok("Admin boundaries database present")
    else:
        info("admins.sqlite not found — admin data will not be available")

    if tz_db.exists():
        ok("Timezone database present")
    else:
        info("timezones.sqlite not found — timezone data will not be available")

    return True


def _print_tile_rebuild_instructions():
    info("To build tiles from OSM data, run:")
    info("  docker compose up valhalla")
    info("  (First run auto-downloads OSM data and builds tiles — takes 15-30 min)")
    info("")
    info("Or if you have the OSM .pbf file in data/:")
    info("  docker compose up valhalla  (with force_rebuild=True in docker-compose.yml)")


# ── Step 4: Port availability ─────────────────────────────────────────────────

def check_ports(with_erp: bool = False) -> bool:
    step("Step 4/7 — Port Availability")
    import socket

    services_to_check = {**SERVICES}
    if with_erp:
        services_to_check.update(ERP_SERVICES)

    all_free = True
    for svc_name, svc in services_to_check.items():
        port = svc["port"]
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        in_use = sock.connect_ex(("localhost", port)) == 0
        sock.close()

        if in_use:
            # Check if it's one of our own containers already running
            result = subprocess.run(
                ["docker", "ps", "--filter", f"publish={port}", "--format", "{{.Names}}"],
                capture_output=True, text=True
            )
            existing = result.stdout.strip()
            if existing:
                ok(f"Port {port} ({svc['name']}) — already running as container '{existing}'")
            else:
                fail(f"Port {port} ({svc['name']}) — in use by another process")
                all_free = False
        else:
            ok(f"Port {port} ({svc['name']}) — free")

    return all_free


# ── Step 5: Start services ────────────────────────────────────────────────────

def start_services(with_erp: bool = False) -> bool:
    step("Step 5/7 — Starting Docker Services")

    dc = docker_compose_cmd()
    if not dc:
        fail("Docker Compose not available")
        return False

    # Build profiles list
    profiles = ["traffic"]
    if with_erp:
        profiles.append("erp")

    profile_flags = []
    for p in profiles:
        profile_flags += ["--profile", p]

    # Pull latest images first (non-blocking, best effort)
    info("Pulling latest images (this may take a moment on first run)...")
    try:
        run(dc + ["pull", "--quiet"], capture=True, check=False)
        ok("Images up to date")
    except Exception:
        info("Image pull skipped — will use cached images")

    # Start all services
    info("Starting services...")
    cmd = dc + profile_flags + ["up", "-d", "--build", "--remove-orphans"]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)

    if result.returncode != 0:
        fail("docker compose up failed:")
        print(_c("dim", result.stderr[-2000:] if result.stderr else "(no output)"))
        return False

    ok("Docker Compose started successfully")
    return True


# ── Step 6: Wait for health ───────────────────────────────────────────────────

def wait_for_services(with_erp: bool = False) -> bool:
    step("Step 6/7 — Waiting for Services to be Ready")

    checks = [
        # (url, display_name, timeout_seconds, critical)
        ("http://localhost:8802/status", "Valhalla Engine", 180, True),
        ("http://localhost:8804/health", "Traffic Plugin",   90, True),
        ("http://localhost:8805/health", "Traffic Bridge",   60, True),
    ]
    if with_erp:
        checks.append(("http://localhost:8803/health", "ERP Plugin", 60, True))

    all_ok = True
    for url, name, timeout, critical in checks:
        info(f"Waiting for {name} (up to {timeout}s)...")
        ready = wait_for_health(url, name, timeout=timeout)
        if ready:
            ok(f"{name} is ready")
        else:
            if critical:
                fail(f"{name} did not become healthy in {timeout}s")
                all_ok = False
            else:
                info(f"{name} not ready (non-critical, continuing)")

    return all_ok


# ── Step 7: Smoke tests ───────────────────────────────────────────────────────

def run_smoke_tests(with_erp: bool = False) -> bool:
    step("Step 7/7 — Smoke Tests")

    all_ok = True

    # ── Test 1: Valhalla status ──
    info("Test 1/5: Valhalla engine status")
    result = http_get("http://localhost:8802/status")
    if result and "version" in result:
        ok(f"Valhalla v{result['version']} running — {len(result.get('available_actions', []))} actions available")
    else:
        fail("Valhalla /status failed")
        all_ok = False

    # ── Test 2: Traffic plugin health ──
    info("Test 2/5: Traffic plugin data cache")
    result = http_get("http://localhost:8804/health")
    if result and result.get("status") == "healthy":
        ok(
            f"Traffic Plugin healthy — "
            f"{result.get('incident_count', 0)} incidents, "
            f"{result.get('speed_band_count', 0)} speed bands, "
            f"{result.get('travel_time_count', 0)} travel time segments"
        )
        if not result.get("redis_connected"):
            info("Warning: Redis not connected — traffic data will not be cached")
    else:
        fail("Traffic plugin /health failed")
        all_ok = False

    # ── Test 3: Base Valhalla route (Thomson → Chinatown) ──
    info("Test 3/5: Valhalla base route (Thomson → Chinatown)")
    result = http_post(
        "http://localhost:8802/route",
        {
            "locations": [
                {"lat": 1.3521, "lon": 103.8198},
                {"lat": 1.2897, "lon": 103.8501},
            ],
            "costing": "auto",
            "directions_options": {"units": "km"},
        },
        timeout=15,
    )
    if result and "trip" in result:
        summary = result["trip"].get("summary", {})
        dist = summary.get("length", 0)
        base_time = summary.get("time", 0)
        has_toll = summary.get("has_toll", False)
        ok(
            f"Route calculated: {dist:.1f} km, "
            f"{base_time:.0f}s ({base_time/60:.1f} min) base ETA"
            + (" | toll route" if has_toll else "")
        )
    else:
        fail("Valhalla /route failed — check if tiles are loaded")
        all_ok = False

    # ── Test 4: Traffic-adjusted route ──
    info("Test 4/5: Traffic-adjusted route (via traffic bridge)")
    result = http_post(
        "http://localhost:8805/route/live",
        {
            "locations": [
                {"lat": 1.3521, "lon": 103.8198},
                {"lat": 1.2897, "lon": 103.8501},
            ],
            "costing": "auto",
            "with_traffic": True,
        },
        timeout=20,
    )
    if result and "traffic_info" in result:
        ti = result["traffic_info"]
        base = ti.get("base_eta_seconds", 0)
        adjusted = ti.get("adjusted_eta_seconds", 0)
        delay = ti.get("delay_seconds", 0)
        congestion = ti.get("congestion_level", "unknown")
        sources = ti.get("data_sources", {})
        ok(
            f"Traffic-adjusted: base={base:.0f}s → adjusted={adjusted:.0f}s "
            f"(+{delay:.0f}s delay) | congestion={congestion}"
        )
        src_active = [k for k, v in sources.items() if v]
        info(f"Active data sources: {', '.join(src_active) or 'none'}")
    else:
        fail("Traffic bridge /route/live failed")
        all_ok = False

    # ── Test 5: LTA live data check ──
    info("Test 5/5: LTA live data verification")
    result = http_get("http://localhost:8804/api/v1/traffic/summary")
    if result:
        congestion = result.get("overall_level", "unknown")
        avg_speed = result.get("average_speed", 0)
        roads = result.get("total_roads", 0)
        ok(
            f"LTA data live: {roads} roads, avg speed {avg_speed:.1f} km/h, "
            f"overall congestion: {congestion}"
        )
    else:
        fail("Traffic plugin /summary failed")
        all_ok = False

    # ── ERP test (optional) ──
    if with_erp:
        info("Test ERP: ERP plugin health check")
        result = http_get("http://localhost:8803/health")
        if result and result.get("status") in ("healthy", "degraded"):
            ok(f"ERP Plugin: status={result['status']}, db={result.get('database', 'unknown')}")
        else:
            fail("ERP plugin /health failed")
            all_ok = False

    return all_ok


# ── Print final status ────────────────────────────────────────────────────────

def print_final_status(with_erp: bool = False):
    banner("Services Running — Quick Reference")

    endpoints = [
        ("Valhalla Engine",        "http://localhost:8802",       "Direct routing (no traffic)"),
        ("Traffic Plugin",         "http://localhost:8804",       "LTA data cache + API"),
        ("Traffic Bridge",         "http://localhost:8805",       "Traffic-aware routing (main entry)"),
    ]
    if with_erp:
        endpoints += [
            ("ERP Plugin",         "http://localhost:8803",       "Singapore ERP toll calculation"),
        ]

    print()
    for name, url, desc in endpoints:
        print(f"  {_c('cyan', _c('bold', name))}")
        print(f"    URL  : {url}")
        print(f"    Docs : {url}/docs")
        print(f"    Use  : {desc}")
        print()

    banner("Key Endpoints to Try")
    print()

    examples = [
        ("Traffic-aware route",
         "POST http://localhost:8805/route/live",
         '{"locations":[{"lat":1.3521,"lon":103.8198},{"lat":1.2897,"lon":103.8501}],"costing":"auto","with_traffic":true}'),
        ("Route avoiding incidents",
         "POST http://localhost:8805/route/avoid-incidents",
         '{"locations":[{"lat":1.3521,"lon":103.8198},{"lat":1.2897,"lon":103.8501}],"costing":"auto"}'),
        ("Alternative routes",
         "POST http://localhost:8805/route/alternatives",
         '{"locations":[{"lat":1.3521,"lon":103.8198},{"lat":1.2897,"lon":103.8501}],"costing":"auto"}'),
        ("Live traffic incidents",
         "GET  http://localhost:8804/api/v1/traffic/incidents",
         ""),
        ("All 192 expressway segments",
         "GET  http://localhost:8804/api/v1/traffic/travel-times",
         ""),
        ("PIE expressway status",
         "GET  http://localhost:8804/api/v1/traffic/travel-times/PIE",
         ""),
        ("Congestion overview",
         "GET  http://localhost:8804/api/v1/traffic/summary",
         ""),
        ("Supported regions",
         "GET  http://localhost:8805/regions",
         ""),
    ]
    if with_erp:
        examples.append((
            "Calculate ERP toll",
            "POST http://localhost:8803/api/v1/erp/calculate",
            '{"polyline":"<encoded_polyline>","vehicle_type":"car"}'
        ))

    for label, method_url, body in examples:
        print(f"  {_c('bold', label)}")
        print(f"    {method_url}")
        if body:
            print(f"    Body: {_c('dim', body[:80] + ('...' if len(body) > 80 else ''))}")
        print()

    banner("Useful Management Commands")
    print()
    dc = "docker compose"
    print(f"  Stop all services    : {_c('dim', f'{dc} down')}")
    print(f"  View live logs       : {_c('dim', f'{dc} logs -f')}")
    print(f"  Valhalla logs        : {_c('dim', f'{dc} logs -f valhalla')}")
    print(f"  Traffic plugin logs  : {_c('dim', f'{dc} logs -f traffic-plugin')}")
    print(f"  Bridge logs          : {_c('dim', f'{dc} logs -f traffic-bridge')}")
    print(f"  Restart a service    : {_c('dim', f'{dc} restart traffic-bridge')}")
    print(f"  Check status         : {_c('dim', 'python start.py --status')}")
    print(f"  Rebuild road mapping : {_c('dim', 'python start.py --rebuild-mapping')}")
    print()


# ── Stop command ──────────────────────────────────────────────────────────────

def stop_services():
    banner("Stopping All Services")
    dc = docker_compose_cmd()
    if not dc:
        fail("Docker Compose not found")
        return

    info("Stopping all Valhalla services...")
    result = subprocess.run(
        dc + ["--profile", "traffic", "--profile", "erp", "down"],
        cwd=ROOT, capture_output=True, text=True
    )
    if result.returncode == 0:
        ok("All services stopped successfully")
    else:
        fail("Failed to stop services:")
        print(_c("dim", result.stderr))


# ── Status command ────────────────────────────────────────────────────────────

def show_status():
    banner("Service Status")
    print()

    all_services = {**SERVICES, **ERP_SERVICES}
    for svc_id, svc in all_services.items():
        name = svc["name"]
        port = svc["port"]
        health_url = svc.get("health")

        # Check Docker container
        result = subprocess.run(
            ["docker", "ps", "--filter", f"name={svc_id}", "--format", "{{.Status}}"],
            capture_output=True, text=True
        )
        container_status = result.stdout.strip()

        if not container_status:
            print(f"  {_c('dim', '[ ]')} {name} - not running")
            continue

        if health_url:
            data = http_get(health_url, timeout=3)
            if data:
                status = data.get("status", "running")
                color = "green" if status == "healthy" else "yellow"
                print(f"  {_c(color, '[+]')} {name} - {_c(color, status)} (port {port})")
                # Print key metrics
                if svc_id == "traffic-plugin":
                    print(
                        f"      incidents={data.get('incident_count', '?')}, "
                        f"speed_bands={data.get('speed_band_count', '?')}, "
                        f"travel_times={data.get('travel_time_count', '?')}, "
                        f"last_fetch={data.get('last_fetch', '?')}"
                    )
                elif svc_id == "valhalla":
                    print(f"      version={data.get('version', '?')}")
                elif svc_id == "traffic-bridge":
                    print(
                        f"      valhalla_connected={data.get('valhalla_connected', '?')}, "
                        f"traffic_plugin_connected={data.get('traffic_plugin_connected', '?')}"
                    )
            else:
                print(f"  {_c('yellow', '[~]')} {name} - starting (port {port})")
        else:
            print(f"  {_c('green', '[+]')} {name} - running (port {port})")

    print()


# ── Rebuild mapping command ───────────────────────────────────────────────────

def rebuild_osm_lta_mapping():
    banner("Rebuilding OSM-LTA Road Mapping")
    print()
    info("This rebuilds the road name matching table used by the speed band lookup.")
    info("Process: export Valhalla edges → fetch LTA speed bands → spatial match → store")
    info("Estimated time: 5-10 minutes\n")

    # Check bridge is running
    health = http_get("http://localhost:8805/health")
    if not health:
        fail("Traffic Bridge is not running — start services first with: python start.py")
        return

    info("Triggering rebuild via POST /admin/rebuild-mapping ...")
    result = http_post("http://localhost:8805/admin/rebuild-mapping", {}, timeout=600)

    if result and result.get("status") == "success":
        stats = result.get("statistics", {})
        ok("Road mapping rebuilt successfully!")
        print()
        print(f"  Total roads mapped   : {stats.get('total_mapped', '?')}")
        print(f"  Average confidence   : {stats.get('avg_confidence', '?')}")
        print(f"  Timestamp            : {result.get('timestamp', '?')}")
        print()
        ok("Speed band lookup is now active for future route requests")
    else:
        fail(f"Rebuild failed: {result}")
        info("Check logs: docker compose logs traffic-bridge")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Valhalla Singapore Routing Engine — Start/Stop/Status Script",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python start.py                   Start standard stack (Valhalla + traffic)
  python start.py --with-erp        Start full stack including ERP toll plugin
  python start.py --stop            Stop all running services
  python start.py --status          Show status of all services
  python start.py --rebuild-mapping Rebuild OSM-LTA road mapping database
        """,
    )
    parser.add_argument("--with-erp", action="store_true", help="Also start ERP toll plugin")
    parser.add_argument("--stop", action="store_true", help="Stop all services")
    parser.add_argument("--status", action="store_true", help="Show service status")
    parser.add_argument("--rebuild-mapping", action="store_true", help="Rebuild OSM-LTA road mapping")
    parser.add_argument("--skip-tests", action="store_true", help="Skip smoke tests after startup")
    args = parser.parse_args()

    # ── Handle sub-commands ──

    if args.stop:
        stop_services()
        return

    if args.status:
        show_status()
        return

    if args.rebuild_mapping:
        rebuild_osm_lta_mapping()
        return

    # ── Full startup flow ──

    banner("Valhalla Singapore Routing Engine — Startup")
    if args.with_erp:
        print(_c("yellow", "  Mode: Full stack (Valhalla + Traffic + ERP Toll Plugin)\n"))
    else:
        print(_c("yellow", "  Mode: Standard stack (Valhalla + Traffic Bridge)\n"))

    # Step 1: Prerequisites
    if not check_prerequisites():
        print()
        fail("Prerequisites not met — fix the issues above and re-run")
        sys.exit(1)

    # Step 2: Environment
    if not check_env():
        print()
        fail("Environment not configured — edit .env and re-run")
        sys.exit(1)

    # Step 3: Tile data
    if not check_tiles():
        print()
        fail("Tile data missing — see instructions above")
        sys.exit(1)

    # Step 4: Ports
    if not check_ports(with_erp=args.with_erp):
        print()
        fail("Port conflict detected — stop conflicting processes and re-run")
        sys.exit(1)

    # Step 5: Start services
    if not start_services(with_erp=args.with_erp):
        print()
        fail("Failed to start services — check Docker logs")
        sys.exit(1)

    # Step 6: Wait for health
    if not wait_for_services(with_erp=args.with_erp):
        print()
        fail("One or more services did not become healthy")
        info("Check logs with: docker compose logs -f")
        info("Or re-run this script to retry")
        sys.exit(1)

    # Step 7: Smoke tests
    if not args.skip_tests:
        tests_ok = run_smoke_tests(with_erp=args.with_erp)
    else:
        info("Smoke tests skipped (--skip-tests)")
        tests_ok = True

    # Final output
    print()
    if tests_ok:
        banner("All Services Running")
        print(_c("green", "\n  System is ready to accept routing requests!\n"))
    else:
        banner("Services Started — Some Tests Failed")
        print(_c("yellow", "\n  Services are running but some smoke tests failed.\n"))
        print(_c("yellow", "  Check logs: docker compose logs -f\n"))

    print_final_status(with_erp=args.with_erp)


if __name__ == "__main__":
    main()
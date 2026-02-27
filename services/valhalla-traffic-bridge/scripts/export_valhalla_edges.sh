#!/bin/bash
# Export Valhalla edges to GeoJSON for OSM-LTA mapping

echo "=== Valhalla Edge Export Script ==="
echo ""

# Configuration
TILES_DIR="${TILES_DIR:-../../tiles}"
OUTPUT_FILE="${OUTPUT_FILE:-valhalla_edges.geojson}"

echo "Configuration:"
echo "  Tiles directory: $TILES_DIR"
echo "  Output file: $OUTPUT_FILE"
echo ""

# Check if valhalla_export_edges is available
if ! command -v valhalla_export_edges &> /dev/null; then
    echo "ERROR: valhalla_export_edges command not found"
    echo ""
    echo "Please install Valhalla or ensure it's in your PATH."
    echo "Alternatively, run this inside the Valhalla Docker container:"
    echo "  docker exec -it valhalla valhalla_export_edges /data/valhalla > valhalla_edges.geojson"
    exit 1
fi

# Check if tiles directory exists
if [ ! -d "$TILES_DIR" ]; then
    echo "ERROR: Tiles directory not found: $TILES_DIR"
    echo ""
    echo "Please ensure Valhalla tiles are built first."
    exit 1
fi

# Export edges
echo "Exporting Valhalla edges..."
valhalla_export_edges "$TILES_DIR" > "$OUTPUT_FILE"

# Check result
if [ $? -eq 0 ] && [ -f "$OUTPUT_FILE" ]; then
    FILE_SIZE=$(stat -f%z "$OUTPUT_FILE" 2>/dev/null || stat -c%s "$OUTPUT_FILE" 2>/dev/null)
    LINE_COUNT=$(wc -l < "$OUTPUT_FILE")

    echo ""
    echo "SUCCESS!"
    echo "  Output file: $OUTPUT_FILE"
    echo "  File size: $((FILE_SIZE / 1024 / 1024)) MB"
    echo "  Lines: $LINE_COUNT"
    echo ""
    echo "Next step: Run mapping rebuild"
    echo "  curl -X POST http://localhost:8805/admin/rebuild-mapping"
else
    echo ""
    echo "ERROR: Export failed"
    exit 1
fi

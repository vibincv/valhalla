FROM python:3.11-slim

WORKDIR /app

# Install minimal system dependencies
# Note: libgdal-dev omitted for now - Phase 1 doesn't need it
# Add it back for Phase 2 (OSM-LTA road mapping) when needed
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
# Note: geopandas/shapely will install without GDAL for basic geometry operations
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY src/ ./src/

# Expose port
EXPOSE 8805

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8805/health || exit 1

# Run service
CMD ["python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8805"]

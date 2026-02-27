-- Traffic Bridge Database Initialization
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS osm_lta_road_mapping (
    osm_way_id BIGINT PRIMARY KEY,
    lta_link_id VARCHAR(50) NOT NULL,
    lta_road_name VARCHAR(200),
    lta_road_category VARCHAR(10),
    confidence FLOAT NOT NULL DEFAULT 0.0,
    overlap_ratio FLOAT NOT NULL DEFAULT 0.0,
    osm_geometry TEXT,
    lta_geometry TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_osm_lta_mapping_link_id ON osm_lta_road_mapping(lta_link_id);
CREATE INDEX IF NOT EXISTS idx_osm_lta_mapping_road_name ON osm_lta_road_mapping(lta_road_name);

CREATE TABLE IF NOT EXISTS mapping_statistics (
    id VARCHAR(50) PRIMARY KEY,
    total_osm_ways INTEGER NOT NULL DEFAULT 0,
    total_lta_links INTEGER NOT NULL DEFAULT 0,
    mapped_ways INTEGER NOT NULL DEFAULT 0,
    avg_confidence FLOAT NOT NULL DEFAULT 0.0,
    min_confidence FLOAT NOT NULL DEFAULT 0.0,
    max_confidence FLOAT NOT NULL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO bridge_user;

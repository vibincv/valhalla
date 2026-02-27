-- Traffic Plugin Database Schema
-- Historical traffic data and analytics

-- Enable PostGIS extension for geospatial queries
CREATE EXTENSION IF NOT EXISTS postgis;

-- ============================================================================
-- Historical Speed Bands
-- ============================================================================
CREATE TABLE IF NOT EXISTS traffic_speed_bands_history (
    id BIGSERIAL PRIMARY KEY,
    link_id VARCHAR(50) NOT NULL,
    road_name VARCHAR(200) NOT NULL,
    road_category CHAR(1),
    speed_band SMALLINT NOT NULL CHECK (speed_band BETWEEN 1 AND 8),
    min_speed NUMERIC(5, 2),
    max_speed NUMERIC(5, 2),
    start_location GEOGRAPHY(POINT, 4326),
    end_location GEOGRAPHY(POINT, 4326),
    fetched_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Indexes for efficient querying
    CONSTRAINT valid_speed_band CHECK (speed_band >= 1 AND speed_band <= 8)
);

CREATE INDEX idx_speed_bands_link_id ON traffic_speed_bands_history(link_id);
CREATE INDEX idx_speed_bands_road_name ON traffic_speed_bands_history(road_name);
CREATE INDEX idx_speed_bands_fetched_at ON traffic_speed_bands_history(fetched_at DESC);
CREATE INDEX idx_speed_bands_road_category ON traffic_speed_bands_history(road_category);
CREATE INDEX idx_speed_bands_start_location ON traffic_speed_bands_history USING GIST(start_location);

COMMENT ON TABLE traffic_speed_bands_history IS 'Historical traffic speed band data from LTA DataMall';
COMMENT ON COLUMN traffic_speed_bands_history.speed_band IS 'Speed band 1-8 (1-2=fast, 7-8=congested)';
COMMENT ON COLUMN traffic_speed_bands_history.fetched_at IS 'Timestamp when data was fetched from LTA API';

-- ============================================================================
-- Historical Traffic Incidents
-- ============================================================================
CREATE TABLE IF NOT EXISTS traffic_incidents_history (
    id BIGSERIAL PRIMARY KEY,
    incident_type VARCHAR(50) NOT NULL,
    latitude NUMERIC(10, 7) NOT NULL,
    longitude NUMERIC(11, 7) NOT NULL,
    location GEOGRAPHY(POINT, 4326),
    message TEXT,
    fetched_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Constraints
    CONSTRAINT valid_latitude CHECK (latitude >= -90 AND latitude <= 90),
    CONSTRAINT valid_longitude CHECK (longitude >= -180 AND longitude <= 180)
);

CREATE INDEX idx_incidents_type ON traffic_incidents_history(incident_type);
CREATE INDEX idx_incidents_fetched_at ON traffic_incidents_history(fetched_at DESC);
CREATE INDEX idx_incidents_location ON traffic_incidents_history USING GIST(location);

COMMENT ON TABLE traffic_incidents_history IS 'Historical traffic incident data from LTA DataMall';

-- ============================================================================
-- Data Fetch Log
-- ============================================================================
CREATE TABLE IF NOT EXISTS data_fetch_log (
    id BIGSERIAL PRIMARY KEY,
    fetch_type VARCHAR(20) NOT NULL, -- 'speed_bands' or 'incidents'
    fetch_status VARCHAR(20) NOT NULL, -- 'success', 'error'
    records_fetched INTEGER DEFAULT 0,
    records_stored INTEGER DEFAULT 0,
    error_message TEXT,
    fetch_started_at TIMESTAMP WITH TIME ZONE NOT NULL,
    fetch_completed_at TIMESTAMP WITH TIME ZONE,
    duration_seconds INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_fetch_log_type ON data_fetch_log(fetch_type);
CREATE INDEX idx_fetch_log_status ON data_fetch_log(fetch_status);
CREATE INDEX idx_fetch_log_started_at ON data_fetch_log(fetch_started_at DESC);

COMMENT ON TABLE data_fetch_log IS 'Log of LTA API data fetch operations';

-- ============================================================================
-- Congestion Analytics View
-- ============================================================================
CREATE OR REPLACE VIEW congestion_analytics AS
SELECT
    DATE_TRUNC('hour', fetched_at) AS time_bucket,
    road_category,
    AVG(CASE
        WHEN speed_band <= 2 THEN 1.0
        WHEN speed_band <= 4 THEN 0.75
        WHEN speed_band <= 6 THEN 0.45
        ELSE 0.15
    END) AS avg_speed_factor,
    AVG((min_speed + max_speed) / 2) AS avg_speed_kmh,
    COUNT(*) AS road_segments,
    SUM(CASE WHEN speed_band <= 2 THEN 1 ELSE 0 END) AS low_congestion,
    SUM(CASE WHEN speed_band BETWEEN 3 AND 4 THEN 1 ELSE 0 END) AS medium_congestion,
    SUM(CASE WHEN speed_band BETWEEN 5 AND 6 THEN 1 ELSE 0 END) AS high_congestion,
    SUM(CASE WHEN speed_band >= 7 THEN 1 ELSE 0 END) AS severe_congestion
FROM traffic_speed_bands_history
GROUP BY time_bucket, road_category
ORDER BY time_bucket DESC, road_category;

COMMENT ON VIEW congestion_analytics IS 'Hourly congestion analytics by road category';

-- ============================================================================
-- Grant Permissions
-- ============================================================================
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO traffic_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO traffic_user;
GRANT SELECT ON congestion_analytics TO traffic_user;
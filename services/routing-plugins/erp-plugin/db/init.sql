-- ERP Plugin Database Initialization
-- Matches GraphHopper toll_time_table_entity pattern

CREATE EXTENSION IF NOT EXISTS postgis;

-- ─── toll_gantries ────────────────────────────────────────────────────────────
-- Same as before (gantry physical locations)
CREATE TABLE IF NOT EXISTS toll_gantries (
    id              SERIAL PRIMARY KEY,
    zone_id         VARCHAR(10)      NOT NULL,
    gantry_name     VARCHAR(100)     NOT NULL,
    latitude        DECIMAL(10, 8)   NOT NULL,
    longitude       DECIMAL(11, 8)   NOT NULL,
    location        GEOGRAPHY(POINT, 4326),
    direction       VARCHAR(50),
    gantry_type     VARCHAR(20)      DEFAULT 'ERP',
    osm_way_ids     INTEGER[],
    is_active       BOOLEAN          DEFAULT TRUE,
    created_at      TIMESTAMP        DEFAULT NOW(),
    updated_at      TIMESTAMP        DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_toll_gantries_location ON toll_gantries USING GIST(location);
CREATE INDEX IF NOT EXISTS idx_toll_gantries_zone     ON toll_gantries(zone_id);
CREATE INDEX IF NOT EXISTS idx_toll_gantries_active   ON toll_gantries(is_active);


-- ─── toll_time_table ──────────────────────────────────────────────────────────
-- GraphHopper pattern: JSONB with 2-minute price slots
--
-- vehicle_type integers (matching GraphHopper):
--   1 = Passenger Cars / Light Goods Vehicles / Taxis
--   2 = Motorcycles
--   3 = Heavy Goods Vehicles / Buses
--
-- day_of_week:
--   1=Monday, 2=Tuesday ... 5=Friday, 6=Saturday, 7=Sunday
--   0 = Public Holiday (toll-free, all prices 0)
--
-- time_prices JSONB:
--   Keys:   "HH:MM" every 2 minutes (00:00, 00:02, ... 23:58) — 720 slots
--   Values: SGD amount (0.00 = free)
--   Example: {"08:00": 2.50, "08:02": 2.50, "08:04": 2.50, ..., "09:30": 0.00}
--
CREATE TABLE IF NOT EXISTS toll_time_table (
    id                 SERIAL PRIMARY KEY,
    zone_id            VARCHAR(10)  NOT NULL,
    vehicle_type       INTEGER      NOT NULL,
    day_of_week        INTEGER      NOT NULL,
    is_public_holiday  BOOLEAN      DEFAULT FALSE,
    time_prices        JSONB        NOT NULL,
    effective_from     DATE         NOT NULL,
    created_at         TIMESTAMP    DEFAULT NOW(),
    updated_at         TIMESTAMP    DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_toll_time_table_zone        ON toll_time_table(zone_id);
CREATE INDEX IF NOT EXISTS idx_toll_time_table_lookup      ON toll_time_table(zone_id, vehicle_type, day_of_week);
CREATE INDEX IF NOT EXISTS idx_toll_time_table_holiday     ON toll_time_table(is_public_holiday);
CREATE INDEX IF NOT EXISTS idx_toll_time_table_time_prices ON toll_time_table USING GIN(time_prices);


-- ─── toll_free_dates ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS toll_free_dates (
    id            SERIAL PRIMARY KEY,
    holiday_date  DATE          NOT NULL UNIQUE,
    holiday_name  VARCHAR(100)  NOT NULL,
    is_recurring  BOOLEAN       DEFAULT FALSE,
    notes         TEXT,
    created_at    TIMESTAMP     DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_toll_free_dates_date ON toll_free_dates(holiday_date);


-- ─── lta_sync_log ─────────────────────────────────────────────────────────────
-- Tracks LTA DataMall sync operations (audit of syncs, not calculations)
CREATE TABLE IF NOT EXISTS lta_sync_log (
    id                  SERIAL PRIMARY KEY,
    sync_type           VARCHAR(20)  NOT NULL,
    sync_status         VARCHAR(20)  NOT NULL,
    records_fetched     INTEGER      DEFAULT 0,
    records_updated     INTEGER      DEFAULT 0,
    records_inserted    INTEGER      DEFAULT 0,
    error_message       TEXT,
    sync_started_at     TIMESTAMP    NOT NULL,
    sync_completed_at   TIMESTAMP,
    duration_seconds    INTEGER,
    created_at          TIMESTAMP    DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_lta_sync_log_time   ON lta_sync_log(sync_started_at DESC);
CREATE INDEX IF NOT EXISTS idx_lta_sync_log_status ON lta_sync_log(sync_status);


-- ─── Auto-update updated_at ───────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_toll_gantries_updated_at
    BEFORE UPDATE ON toll_gantries
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_toll_time_table_updated_at
    BEFORE UPDATE ON toll_time_table
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();


-- ─── Singapore 2025/2026 Public Holidays ──────────────────────────────────────
INSERT INTO toll_free_dates (holiday_date, holiday_name, is_recurring) VALUES
    ('2025-01-01', 'New Year''s Day',    TRUE),
    ('2025-01-29', 'Chinese New Year',   FALSE),
    ('2025-01-30', 'Chinese New Year',   FALSE),
    ('2025-03-31', 'Hari Raya Puasa',    FALSE),
    ('2025-04-18', 'Good Friday',        TRUE),
    ('2025-05-01', 'Labour Day',         TRUE),
    ('2025-05-12', 'Vesak Day',          FALSE),
    ('2025-06-06', 'Hari Raya Haji',     FALSE),
    ('2025-08-09', 'National Day',       TRUE),
    ('2025-10-20', 'Deepavali',          FALSE),
    ('2025-12-25', 'Christmas Day',      TRUE),
    ('2026-01-01', 'New Year''s Day',    TRUE),
    ('2026-02-17', 'Chinese New Year',   FALSE),
    ('2026-02-18', 'Chinese New Year',   FALSE),
    ('2026-03-20', 'Hari Raya Puasa',    FALSE),
    ('2026-04-03', 'Good Friday',        TRUE),
    ('2026-05-01', 'Labour Day',         TRUE),
    ('2026-05-31', 'Vesak Day',          FALSE),
    ('2026-05-27', 'Hari Raya Haji',     FALSE),
    ('2026-08-09', 'National Day',       TRUE),
    ('2026-11-09', 'Deepavali',          FALSE),
    ('2026-12-25', 'Christmas Day',      TRUE)
ON CONFLICT (holiday_date) DO NOTHING;


-- ─── Permissions ──────────────────────────────────────────────────────────────
GRANT ALL PRIVILEGES ON ALL TABLES    IN SCHEMA public TO erp_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO erp_user;


-- ─── Views ────────────────────────────────────────────────────────────────────
-- Readable view: join gantry names with time table
CREATE OR REPLACE VIEW v_toll_rates_readable AS
SELECT
    tg.zone_id,
    tg.gantry_name,
    CASE tt.vehicle_type
        WHEN 1 THEN 'Passenger Cars/Light Goods Vehicles/Taxis'
        WHEN 2 THEN 'Motorcycles'
        WHEN 3 THEN 'Heavy Goods Vehicles/Buses'
    END AS vehicle_type_name,
    CASE tt.day_of_week
        WHEN 1 THEN 'Monday'    WHEN 2 THEN 'Tuesday'
        WHEN 3 THEN 'Wednesday' WHEN 4 THEN 'Thursday'
        WHEN 5 THEN 'Friday'    WHEN 6 THEN 'Saturday'
        WHEN 7 THEN 'Sunday'    WHEN 0 THEN 'Holiday'
    END AS day_name,
    tt.is_public_holiday,
    tt.time_prices,
    tt.effective_from
FROM toll_time_table tt
JOIN toll_gantries tg ON tt.zone_id = tg.zone_id
WHERE tg.is_active = TRUE
ORDER BY tg.zone_id, tt.vehicle_type, tt.day_of_week;

DO $$
BEGIN
    RAISE NOTICE 'ERP Plugin DB initialized (GraphHopper-style toll_time_table)';
END $$;

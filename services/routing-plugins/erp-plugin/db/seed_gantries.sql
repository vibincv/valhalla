-- Seed: Gantries + toll_time_table (GraphHopper JSONB 2-min slot format)

-- ─── Gantries ─────────────────────────────────────────────────────────────────
INSERT INTO toll_gantries (zone_id, gantry_name, latitude, longitude, location, direction, gantry_type, is_active) VALUES
    ('CT1',  'Shenton Way',                      1.27440, 103.84890, ST_GeogFromText('POINT(103.84890 1.27440)'),  'NORTH', 'ERP', TRUE),
    ('CT2',  'Robinson Road',                    1.27870, 103.84960, ST_GeogFromText('POINT(103.84960 1.27870)'),  'NORTH', 'ERP', TRUE),
    ('CT3',  'Bencoolen Street',                 1.30110, 103.85100, ST_GeogFromText('POINT(103.85100 1.30110)'),  'SOUTH', 'ERP', TRUE),
    ('CT4',  'Victoria Street',                  1.30210, 103.85370, ST_GeogFromText('POINT(103.85370 1.30210)'),  'SOUTH', 'ERP', TRUE),
    ('CT5',  'Rochor Road',                      1.30390, 103.85400, ST_GeogFromText('POINT(103.85400 1.30390)'),  'WEST',  'ERP', TRUE),
    ('CT6',  'Hill Street',                      1.29120, 103.85100, ST_GeogFromText('POINT(103.85100 1.29120)'),  'NORTH', 'ERP', TRUE),
    ('CT7',  'Havelock Road',                    1.28580, 103.84240, ST_GeogFromText('POINT(103.84240 1.28580)'),  'WEST',  'ERP', TRUE),
    ('CT8',  'Maxwell Road',                     1.27990, 103.84520, ST_GeogFromText('POINT(103.84520 1.27990)'),  'EAST',  'ERP', TRUE),
    ('OR1',  'Orchard Road (Scotts Road)',        1.30810, 103.83310, ST_GeogFromText('POINT(103.83310 1.30810)'),  'EAST',  'ERP', TRUE),
    ('OR2',  'Orchard Road (Cairnhill)',          1.30480, 103.83650, ST_GeogFromText('POINT(103.83650 1.30480)'),  'EAST',  'ERP', TRUE),
    ('PIE1', 'PIE (Eunos Link)',                 1.32220, 103.89900, ST_GeogFromText('POINT(103.89900 1.32220)'),  'WEST',  'ERP', TRUE),
    ('PIE2', 'PIE (Clementi Ave 6)',             1.31590, 103.76500, ST_GeogFromText('POINT(103.76500 1.31590)'),  'EAST',  'ERP', TRUE),
    ('CTE1', 'CTE (Ang Mo Kio)',                 1.35870, 103.84670, ST_GeogFromText('POINT(103.84670 1.35870)'),  'SOUTH', 'ERP', TRUE),
    ('CTE2', 'CTE (Braddell)',                   1.34100, 103.85130, ST_GeogFromText('POINT(103.85130 1.34100)'),  'SOUTH', 'ERP', TRUE),
    ('AYE1', 'AYE (Alexandra Road)',             1.29070, 103.80840, ST_GeogFromText('POINT(103.80840 1.29070)'),  'WEST',  'ERP', TRUE),
    ('AYE2', 'AYE (Clementi Ave 6)',             1.31550, 103.76480, ST_GeogFromText('POINT(103.76480 1.31550)'),  'EAST',  'ERP', TRUE),
    ('ECP1', 'ECP (Changi)',                     1.32740, 103.96890, ST_GeogFromText('POINT(103.96890 1.32740)'),  'WEST',  'ERP', TRUE),
    ('ECP2', 'ECP (Benjamin Sheares Bridge)',    1.29170, 103.86190, ST_GeogFromText('POINT(103.86190 1.29170)'),  'EAST',  'ERP', TRUE),
    ('MB1',  'Marina Boulevard',                 1.28200, 103.85660, ST_GeogFromText('POINT(103.85660 1.28200)'),  'NORTH', 'ERP', TRUE),
    ('MB2',  'Marina Coastal Expressway',        1.27850, 103.85110, ST_GeogFromText('POINT(103.85110 1.27850)'),  'EAST',  'ERP', TRUE),
    ('ST1',  'Sentosa Gateway',                  1.24940, 103.83030, ST_GeogFromText('POINT(103.83030 1.24940)'),  'SOUTH', 'ERP', TRUE)
ON CONFLICT DO NOTHING;


-- ─── Helper: generate full-day 2-minute JSONB slot ───────────────────────────
-- This function builds a JSONB object with 720 slots (00:00 to 23:58)
-- and sets specific time ranges to a given rate.
-- Usage inside seed only.

CREATE OR REPLACE FUNCTION build_time_prices(
    peak_ranges JSONB   -- array of {from, to, rate} objects
) RETURNS JSONB AS $$
DECLARE
    result      JSONB := '{}';
    slot_time   TIME;
    minutes     INT;
    slot_key    TEXT;
    range_item  JSONB;
    from_time   TIME;
    to_time     TIME;
    rate_val    NUMERIC;
    matched     NUMERIC;
BEGIN
    -- Generate all 720 two-minute slots
    FOR minutes IN 0..719 LOOP
        slot_time := (minutes * INTERVAL '2 minutes')::TIME;
        slot_key  := TO_CHAR(slot_time, 'HH24:MI');
        matched   := 0;

        -- Check if this slot falls in any peak range
        FOR range_item IN SELECT * FROM jsonb_array_elements(peak_ranges) LOOP
            from_time := (range_item->>'from')::TIME;
            to_time   := (range_item->>'to')::TIME;
            rate_val  := (range_item->>'rate')::NUMERIC;

            IF slot_time >= from_time AND slot_time < to_time THEN
                matched := rate_val;
                EXIT;
            END IF;
        END LOOP;

        result := result || jsonb_build_object(slot_key, matched);
    END LOOP;

    RETURN result;
END;
$$ LANGUAGE plpgsql;


-- ─── toll_time_table seed ─────────────────────────────────────────────────────
-- vehicle_type: 1=car/taxi, 2=motorcycle, 3=HGV/bus
-- day_of_week:  1-5=weekdays, 6=Saturday, 7=Sunday, 0=holiday

-- CT1 — City Area (Shenton Way) — Weekdays — Car
INSERT INTO toll_time_table (zone_id, vehicle_type, day_of_week, is_public_holiday, time_prices, effective_from)
VALUES ('CT1', 1, 1, FALSE,
    build_time_prices('[
        {"from":"07:30","to":"08:00","rate":1.00},
        {"from":"08:00","to":"08:30","rate":2.50},
        {"from":"08:30","to":"09:00","rate":2.50},
        {"from":"09:00","to":"09:30","rate":2.00},
        {"from":"18:00","to":"18:30","rate":2.50},
        {"from":"18:30","to":"19:00","rate":2.50},
        {"from":"19:00","to":"19:30","rate":2.00}
    ]'::JSONB), '2025-01-01'),
-- Duplicate for Tue-Fri (same rates)
('CT1', 1, 2, FALSE, build_time_prices('[{"from":"07:30","to":"08:00","rate":1.00},{"from":"08:00","to":"09:00","rate":2.50},{"from":"09:00","to":"09:30","rate":2.00},{"from":"18:00","to":"19:00","rate":2.50},{"from":"19:00","to":"19:30","rate":2.00}]'::JSONB), '2025-01-01'),
('CT1', 1, 3, FALSE, build_time_prices('[{"from":"07:30","to":"08:00","rate":1.00},{"from":"08:00","to":"09:00","rate":2.50},{"from":"09:00","to":"09:30","rate":2.00},{"from":"18:00","to":"19:00","rate":2.50},{"from":"19:00","to":"19:30","rate":2.00}]'::JSONB), '2025-01-01'),
('CT1', 1, 4, FALSE, build_time_prices('[{"from":"07:30","to":"08:00","rate":1.00},{"from":"08:00","to":"09:00","rate":2.50},{"from":"09:00","to":"09:30","rate":2.00},{"from":"18:00","to":"19:00","rate":2.50},{"from":"19:00","to":"19:30","rate":2.00}]'::JSONB), '2025-01-01'),
('CT1', 1, 5, FALSE, build_time_prices('[{"from":"07:30","to":"08:00","rate":1.00},{"from":"08:00","to":"09:00","rate":2.50},{"from":"09:00","to":"09:30","rate":2.00},{"from":"18:00","to":"19:00","rate":2.50},{"from":"19:00","to":"19:30","rate":2.00}]'::JSONB), '2025-01-01');

-- CT1 — Motorcycle — Weekdays (50% of car rate)
INSERT INTO toll_time_table (zone_id, vehicle_type, day_of_week, is_public_holiday, time_prices, effective_from)
SELECT 'CT1', 2, day, FALSE,
    build_time_prices('[
        {"from":"08:00","to":"09:00","rate":1.25},
        {"from":"18:00","to":"19:00","rate":1.25}
    ]'::JSONB), '2025-01-01'
FROM generate_series(1,5) AS day;

-- CT1 — Saturday — Car
INSERT INTO toll_time_table (zone_id, vehicle_type, day_of_week, is_public_holiday, time_prices, effective_from)
VALUES ('CT1', 1, 6, FALSE,
    build_time_prices('[{"from":"10:30","to":"15:00","rate":1.50}]'::JSONB),
    '2025-01-01');

-- CT1 — Sunday + Holiday (free)
INSERT INTO toll_time_table (zone_id, vehicle_type, day_of_week, is_public_holiday, time_prices, effective_from)
VALUES
    ('CT1', 1, 7, FALSE, build_time_prices('[]'::JSONB), '2025-01-01'),
    ('CT1', 1, 0, TRUE,  build_time_prices('[]'::JSONB), '2025-01-01');


-- OR1 — Orchard Road — Weekdays — Car
INSERT INTO toll_time_table (zone_id, vehicle_type, day_of_week, is_public_holiday, time_prices, effective_from)
SELECT 'OR1', 1, day, FALSE,
    build_time_prices('[
        {"from":"08:30","to":"09:30","rate":2.00},
        {"from":"18:00","to":"19:00","rate":2.00}
    ]'::JSONB), '2025-01-01'
FROM generate_series(1,5) AS day;

-- OR1 — Motorcycle — Weekdays
INSERT INTO toll_time_table (zone_id, vehicle_type, day_of_week, is_public_holiday, time_prices, effective_from)
SELECT 'OR1', 2, day, FALSE,
    build_time_prices('[
        {"from":"08:30","to":"09:30","rate":1.00},
        {"from":"18:00","to":"19:00","rate":1.00}
    ]'::JSONB), '2025-01-01'
FROM generate_series(1,5) AS day;


-- PIE1 — PIE Eunos Link — Weekdays — Car
INSERT INTO toll_time_table (zone_id, vehicle_type, day_of_week, is_public_holiday, time_prices, effective_from)
SELECT 'PIE1', 1, day, FALSE,
    build_time_prices('[
        {"from":"07:30","to":"08:00","rate":1.50},
        {"from":"08:00","to":"08:30","rate":2.00},
        {"from":"08:30","to":"09:00","rate":1.50},
        {"from":"18:00","to":"20:00","rate":1.50}
    ]'::JSONB), '2025-01-01'
FROM generate_series(1,5) AS day;


-- CTE1 — CTE Ang Mo Kio — Weekdays — Car
INSERT INTO toll_time_table (zone_id, vehicle_type, day_of_week, is_public_holiday, time_prices, effective_from)
SELECT 'CTE1', 1, day, FALSE,
    build_time_prices('[
        {"from":"07:30","to":"08:00","rate":1.00},
        {"from":"08:00","to":"08:30","rate":2.00},
        {"from":"08:30","to":"09:00","rate":2.00},
        {"from":"09:00","to":"09:30","rate":1.50},
        {"from":"17:30","to":"18:00","rate":1.00},
        {"from":"18:00","to":"18:30","rate":2.00},
        {"from":"18:30","to":"19:00","rate":1.50}
    ]'::JSONB), '2025-01-01'
FROM generate_series(1,5) AS day;

-- ECP1 — ECP Changi — Weekdays — Car
INSERT INTO toll_time_table (zone_id, vehicle_type, day_of_week, is_public_holiday, time_prices, effective_from)
SELECT 'ECP1', 1, day, FALSE,
    build_time_prices('[
        {"from":"07:30","to":"09:30","rate":1.50},
        {"from":"17:00","to":"20:00","rate":1.50}
    ]'::JSONB), '2025-01-01'
FROM generate_series(1,5) AS day;


-- ─── Cleanup helper function ──────────────────────────────────────────────────
DROP FUNCTION IF EXISTS build_time_prices(JSONB);

DO $$
DECLARE
    g_count  INT;
    tt_count INT;
BEGIN
    SELECT COUNT(*) INTO g_count  FROM toll_gantries     WHERE is_active = TRUE;
    SELECT COUNT(*) INTO tt_count FROM toll_time_table;
    RAISE NOTICE 'Seed complete: % gantries, % time-table rows', g_count, tt_count;
END $$;

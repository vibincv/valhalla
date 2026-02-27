-- Migration: Add ERP Rate Version Tracking
-- Date: 2026-02-26
-- Purpose: Replace automatic LTA sync with manual, auditable rate updates

-- ============================================================================
-- 1. Create erp_rate_versions table
-- ============================================================================

CREATE TABLE IF NOT EXISTS erp_rate_versions (
    id SERIAL PRIMARY KEY,
    version_name VARCHAR(50) NOT NULL UNIQUE,
    effective_date DATE NOT NULL,
    lta_notification_ref VARCHAR(50),
    lta_announcement_url VARCHAR(500),
    source_file VARCHAR(200),
    description TEXT,
    imported_at TIMESTAMP NOT NULL DEFAULT NOW(),
    imported_by VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    notes TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_erp_rate_versions_effective_date ON erp_rate_versions(effective_date);
CREATE INDEX idx_erp_rate_versions_notification ON erp_rate_versions(lta_notification_ref);
CREATE INDEX idx_erp_rate_versions_version_name ON erp_rate_versions(version_name);

COMMENT ON TABLE erp_rate_versions IS 'Tracks ERP rate versions for audit trail. Replaces automatic sync with manual updates.';
COMMENT ON COLUMN erp_rate_versions.version_name IS 'Unique version identifier, e.g., ERP_RATES_20260102';
COMMENT ON COLUMN erp_rate_versions.lta_notification_ref IS 'LTA notification reference, e.g., LTA-2026-001';
COMMENT ON COLUMN erp_rate_versions.source_file IS 'Original LTA PDF or converted JSON filename';

-- ============================================================================
-- 2. Add version_id column to toll_time_table
-- ============================================================================

ALTER TABLE toll_time_table
ADD COLUMN IF NOT EXISTS version_id INTEGER;

CREATE INDEX IF NOT EXISTS idx_toll_time_table_version_id ON toll_time_table(version_id);

COMMENT ON COLUMN toll_time_table.version_id IS 'Links to erp_rate_versions for audit trail';

-- ============================================================================
-- 3. Create initial version record for existing data (if any exists)
-- ============================================================================

DO $$
DECLARE
    existing_count INTEGER;
    initial_version_id INTEGER;
BEGIN
    -- Check if toll_time_table has data
    SELECT COUNT(*) INTO existing_count FROM toll_time_table;

    IF existing_count > 0 THEN
        -- Create initial version record
        INSERT INTO erp_rate_versions (
            version_name,
            effective_date,
            description,
            imported_at,
            imported_by,
            notes
        ) VALUES (
            'ERP_RATES_INITIAL',
            CURRENT_DATE,
            'Initial data migrated from automatic sync (before manual process)',
            NOW(),
            'system_migration',
            'This version represents ERP rates that existed before manual version tracking was implemented.'
        )
        ON CONFLICT (version_name) DO NOTHING
        RETURNING id INTO initial_version_id;

        -- Link existing records to initial version
        IF initial_version_id IS NOT NULL THEN
            UPDATE toll_time_table
            SET version_id = initial_version_id
            WHERE version_id IS NULL;

            RAISE NOTICE 'Linked % existing toll_time_table records to version_id %', existing_count, initial_version_id;
        END IF;
    END IF;
END $$;

-- ============================================================================
-- 4. Update lta_sync_log comment (deprecate table)
-- ============================================================================

COMMENT ON TABLE lta_sync_log IS '⚠️ DEPRECATED: LTA removed /ERPRates API endpoint (Feb 2026). Use erp_rate_versions table instead.';

-- ============================================================================
-- Verification queries
-- ============================================================================

-- View current versions
SELECT
    version_name,
    effective_date,
    lta_notification_ref,
    source_file,
    imported_at,
    imported_by
FROM erp_rate_versions
ORDER BY effective_date DESC;

-- Count rates per version
SELECT
    v.version_name,
    v.effective_date,
    COUNT(t.id) as rate_count
FROM erp_rate_versions v
LEFT JOIN toll_time_table t ON t.version_id = v.id
GROUP BY v.id, v.version_name, v.effective_date
ORDER BY v.effective_date DESC;

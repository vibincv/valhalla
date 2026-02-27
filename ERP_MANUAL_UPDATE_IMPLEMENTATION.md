# ERP Manual Update Implementation Summary

**Date**: 2026-02-26
**Status**: ✅ Complete
**Reason**: LTA removed /ERPRates API endpoint (Feb 2026)

---

## 🎯 Overview

Replaced automatic ERP rate sync (twice-daily polling) with manual, auditable update process that matches Singapore's actual ERP rate change workflow.

### Why This Change Was Needed

1. **❌ LTA removed the `/ERPRates` API endpoint** (February 2026)
2. **✅ ERP rates now provided as static PDF** (ad-hoc updates only)
3. **✅ Singapore's process is notification-based**, not automatic
4. **✅ Updates happen 2-4 times per year**, not twice daily
5. **✅ All changes announced 2-3 weeks in advance**

---

## 📋 Changes Implemented

### 1. Code Changes

#### `src/main.py`
- ✅ Added deprecation warnings for automatic sync
- ✅ Updated `POST /admin/lta/sync` to return HTTP 410 (Gone)
- ✅ Added clear error message explaining the change

#### `src/models.py`
- ✅ Added `ERPRateVersion` model for version tracking
- ✅ Added `version_id` foreign key to `TollTimeTable`
- ✅ Marked `LTASyncLog` as deprecated

#### `docker-compose.yml`
- ✅ Set `LTA_SYNC_ENABLED: false` (hardcoded)
- ✅ Added comment about deprecated API

### 2. New Scripts

#### `scripts/import_erp_rates.py` ✨ NEW
**Purpose**: Import ERP rates from JSON files

**Features**:
- Dry-run mode for testing
- Version tracking with LTA notification references
- Automatic cache refresh
- Detailed logging and statistics
- Error handling and validation

**Usage**:
```bash
python scripts/import_erp_rates.py \
  --file data/erp_rates_2026-01-02.json \
  --notification "LTA-2026-001" \
  --effective-date 2026-01-02
```

### 3. Database Changes

#### `db/migrations/001_add_version_tracking.sql` ✨ NEW
- ✅ Creates `erp_rate_versions` table
- ✅ Adds `version_id` column to `toll_time_table`
- ✅ Migrates existing data to initial version
- ✅ Adds verification queries

**Run migration**:
```bash
docker exec -i postgres-erp psql -U erp_user -d erp_db \
  < db/migrations/001_add_version_tracking.sql
```

### 4. Documentation

#### `docs/ERP_UPDATE_RUNBOOK.md` ✨ NEW
**Comprehensive 5-phase operational runbook**:
- Phase 1: Notification Received
- Phase 2: Data Preparation
- Phase 3: Pre-Implementation Testing
- Phase 4: Production Deployment
- Phase 5: Post-Deployment
- Rollback procedures
- Contact information
- Checklist templates

#### `data/erp_rates_template.json` ✨ NEW
**JSON template for rate imports**:
- Metadata section (LTA references, dates)
- Rates array (zone, vehicle, time, charge)
- Example entries for all vehicle types

#### `README.md` ✅ UPDATED
- Removed automatic sync feature
- Added manual update process
- Added version tracking feature
- Added quick start guide

---

## 📊 Database Schema

### New Table: `erp_rate_versions`

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER | Primary key |
| `version_name` | VARCHAR(50) | Unique version ID (e.g., "ERP_RATES_20260102") |
| `effective_date` | DATE | When rates take effect |
| `lta_notification_ref` | VARCHAR(50) | LTA reference (e.g., "LTA-2026-001") |
| `lta_announcement_url` | VARCHAR(500) | LTA announcement URL |
| `source_file` | VARCHAR(200) | Original PDF/JSON filename |
| `description` | TEXT | Change description |
| `imported_at` | TIMESTAMP | When imported |
| `imported_by` | VARCHAR(100) | Who imported (username or "manual_import") |
| `is_active` | BOOLEAN | Currently active |
| `notes` | TEXT | Additional notes |

### Updated Table: `toll_time_table`

**Added column**:
- `version_id` INTEGER - Foreign key to `erp_rate_versions`

---

## 🚀 Deployment Steps

### 1. Database Migration

```bash
# Run migration
docker exec -i postgres-erp psql -U erp_user -d erp_db \
  < services/routing-plugins/erp-plugin/db/migrations/001_add_version_tracking.sql

# Verify
docker exec -it postgres-erp psql -U erp_user -d erp_db -c \
  "SELECT * FROM erp_rate_versions;"
```

### 2. Restart ERP Plugin

```bash
docker-compose restart erp-plugin

# Check logs
docker logs erp-plugin | grep -i "lta sync"
```

**Expected output**:
```
✓ LTA sync disabled (correct - API endpoint no longer exists)
```

### 3. Test Import (Dry Run)

```bash
cd services/routing-plugins/erp-plugin

python scripts/import_erp_rates.py \
  --file data/erp_rates_template.json \
  --effective-date 2026-01-02 \
  --dry-run
```

---

## 📝 Operational Workflow

### When LTA Announces Rate Changes

**1. Notification** (Day 0)
- Receive LTA announcement
- Create tracking ticket
- Document notification reference

**2. Preparation** (Day 1-7)
- Download LTA PDF from DataMall
- Convert to JSON format
- Validate JSON syntax

**3. Testing** (Day 8-10)
- Backup database
- Dry-run import
- Test on staging
- Verify calculations

**4. Deployment** (Day 11-14)
- Schedule maintenance window
- Backup production database
- Import rates
- Smoke tests

**5. Monitoring** (Day 15+)
- Monitor for 24 hours
- Update documentation
- Commit to git
- Notify stakeholders

**Full details**: See `docs/ERP_UPDATE_RUNBOOK.md`

---

## 🔄 Comparison: Before vs After

### Before (Automatic Sync - BROKEN)

```yaml
# Twice-daily polling
Schedule: 00:00 and 12:00 SGT
API: /ERPRates (REMOVED by LTA)
Audit Trail: lta_sync_log table only
Result: ❌ Does not work anymore
```

**Problems**:
- ❌ API endpoint no longer exists
- ❌ Wasted API quota (if it existed)
- ❌ No version tracking
- ❌ No LTA notification references
- ❌ Doesn't match Singapore's process

### After (Manual Import - WORKING)

```yaml
# Manual, notification-based
Trigger: LTA announcement (2-4 times/year)
Source: Static PDF → JSON
Audit Trail: erp_rate_versions table
Result: ✅ Works with current LTA system
```

**Benefits**:
- ✅ Matches Singapore's actual process
- ✅ Full audit trail with LTA references
- ✅ Version tracking for compliance
- ✅ Controlled, tested updates
- ✅ No wasted API calls
- ✅ Git-tracked changes

---

## 📚 File Structure

```
services/routing-plugins/erp-plugin/
├── src/
│   ├── main.py                          ✅ UPDATED (deprecation warnings)
│   └── models.py                        ✅ UPDATED (version model)
├── scripts/
│   └── import_erp_rates.py              ✨ NEW (manual import)
├── data/
│   ├── erp_rates_template.json          ✨ NEW (JSON template)
│   └── lta_pdfs/                        (for storing LTA PDFs)
├── db/
│   └── migrations/
│       └── 001_add_version_tracking.sql ✨ NEW (schema changes)
└── README.md                            ✅ UPDATED

docs/
└── ERP_UPDATE_RUNBOOK.md                ✨ NEW (operational guide)

docker-compose.yml                       ✅ UPDATED (disable sync)
```

---

## ✅ Testing Checklist

### Unit Tests
- [ ] Import script validates JSON format
- [ ] Dry-run mode doesn't modify database
- [ ] Version records created correctly
- [ ] Cache refresh triggered after import
- [ ] Error handling for invalid data

### Integration Tests
- [ ] API returns HTTP 410 for `/admin/lta/sync`
- [ ] Health endpoint shows correct status
- [ ] Toll calculation uses new rates
- [ ] Rate lookup by date works
- [ ] Version tracking queryable via API

### End-to-End Tests
- [ ] Download LTA PDF
- [ ] Convert to JSON
- [ ] Import to staging
- [ ] Verify calculations
- [ ] Deploy to production
- [ ] Monitor for 24 hours

---

## 🔗 References

### Official LTA Resources
- **DataMall Static Datasets**: https://datamall.lta.gov.sg/content/datamall/en/static-data.html
- **LTA Newsroom**: https://www.lta.gov.sg/content/ltagov/en/newsroom.html
- **API User Guide v6.7** (Feb 2026): Documents API removal

### Internal Documentation
- `docs/ERP_UPDATE_RUNBOOK.md` - Operational procedures
- `scripts/import_erp_rates.py` - Import script with inline docs
- `data/erp_rates_template.json` - JSON format specification
- `README.md` - Updated plugin documentation

### Historical Rate Updates
- 2025-09-01: Rate adjustments (6 locations)
- 2025-11-24: Temporary reductions (school holidays)
- 2026-01-02: Rate increases (4 expressway locations, +$1)

---

## 💡 Next Steps

### Immediate (Within 1 Week)
1. ✅ Run database migration
2. ✅ Test import script with template
3. ✅ Restart services with new config
4. ✅ Verify deprecation warnings appear

### Short-Term (Within 1 Month)
1. Subscribe to LTA Newsroom for notifications
2. Create monitoring dashboard for rate versions
3. Document current production rates
4. Schedule quarterly review

### Long-Term (Ongoing)
1. Follow ERP_UPDATE_RUNBOOK.md for all updates
2. Maintain git history of all rate changes
3. Review and update runbook quarterly
4. Monitor LTA for new data formats

---

## 📞 Support

### Questions About This Implementation?
- **Technical**: Check `docs/ERP_UPDATE_RUNBOOK.md`
- **Operational**: Follow runbook procedures
- **Issues**: Create GitHub issue with logs

### LTA DataMall Support
- **Email**: datamall@lta.gov.sg
- **Hours**: Monday-Friday, 9:00-17:00 SGT

---

**Implementation Status**: ✅ Complete
**Testing Status**: ⏳ Pending
**Production Status**: ⏳ Pending Deployment

**Date**: 2026-02-26
**Author**: Claude (with user guidance)
**Reviewed By**: [Pending]

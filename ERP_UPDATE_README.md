# How to Update ERP Rates Manually

**⚠️ IMPORTANT**: LTA removed the `/ERPRates` API endpoint in February 2026. Automatic sync no longer works. Use this manual process instead.

---

## 📖 Which Document Should I Read?

| Your Situation | Read This | Time |
|----------------|-----------|------|
| 😊 **New to ERP updates? Start here!** | `ERP_UPDATE_SUMMARY.md` | 5 min |
| 🚀 **Got LTA notification? Need to update now!** | `docs/ERP_MANUAL_UPDATE_QUICK_GUIDE.md` | 10 min |
| 📄 **Doing the actual update right now?** | `docs/ERP_UPDATE_CHEATSHEET.md` (print it!) | 1 min |
| 🎨 **Want visual overview?** | `docs/ERP_UPDATE_WORKFLOW.md` | 5 min |
| 📚 **Need detailed reference?** | `docs/ERP_UPDATE_RUNBOOK.md` | 30 min |
| 🔧 **Want technical details?** | `ERP_MANUAL_UPDATE_IMPLEMENTATION.md` | 15 min |

---

## ⚡ Quick Start (TL;DR)

**When LTA notifies you of rate changes:**

```bash
# 1. Download PDF from LTA DataMall
https://datamall.lta.gov.sg/content/datamall/en/static-data.html

# 2. Convert to JSON using template
cd services/routing-plugins/erp-plugin
cp data/erp_rates_template.json data/erp_rates_YYYY-MM-DD.json
# Edit JSON: copy entries from PDF

# 3. Test import (dry run)
python scripts/import_erp_rates.py \
  --file data/erp_rates_YYYY-MM-DD.json \
  --notification "LTA-YYYY-NNN" \
  --effective-date YYYY-MM-DD \
  --dry-run

# 4. Backup database
docker exec postgres-erp pg_dump -U erp_user -d erp_db \
  -t toll_time_table -t toll_gantries -t erp_rate_versions \
  > backups/erp_backup_$(date +%Y%m%d_%H%M%S).sql

# 5. Import to production (remove --dry-run)
python scripts/import_erp_rates.py \
  --file data/erp_rates_YYYY-MM-DD.json \
  --notification "LTA-YYYY-NNN" \
  --effective-date YYYY-MM-DD

# 6. Verify
curl http://localhost:8803/health
curl http://localhost:8803/api/v1/erp/rates/PIE?date_str=YYYY-MM-DD

# 7. Commit to Git
git add data/erp_rates_YYYY-MM-DD.json
git commit -m "Add ERP rates effective YYYY-MM-DD (LTA-YYYY-NNN)"
git push origin main
```

**Total time**: ~30-60 minutes

---

## 📅 When to Update?

**LTA updates ERP rates 2-4 times per year:**
- After quarterly review (every 3 months)
- During school holidays (June, December)
- Announced 2-3 weeks in advance

**Recent pattern:**
- Sep 1, 2025
- Nov 24, 2025
- Jan 2, 2026

**You'll receive notification via:**
- LTA email
- LTA Newsroom: https://www.lta.gov.sg/content/ltagov/en/newsroom.html
- DataMall: https://datamall.lta.gov.sg/

---

## 🛠️ First-Time Setup (One-Time)

**Before your first update, run the database migration:**

```bash
cd C:\Users\rohit_mvlchain\Desktop\workdirectory\Backend\valhalla

# Run migration
docker exec -i postgres-erp psql -U erp_user -d erp_db \
  < services/routing-plugins/erp-plugin/db/migrations/001_add_version_tracking.sql

# Verify
docker exec -it postgres-erp psql -U erp_user -d erp_db \
  -c "SELECT * FROM erp_rate_versions;"

# Restart service
docker-compose restart erp-plugin
```

**This adds version tracking for audit trail.**

---

## 📚 Documentation Structure

```
ERP_UPDATE_README.md                 ← You are here! (Start point)
│
├── ERP_UPDATE_SUMMARY.md            ← Overview of everything
│
├── docs/
│   ├── ERP_MANUAL_UPDATE_QUICK_GUIDE.md     ← Step-by-step (main guide)
│   ├── ERP_UPDATE_CHEATSHEET.md             ← One-page reference (print it!)
│   ├── ERP_UPDATE_WORKFLOW.md               ← Visual flowchart
│   └── ERP_UPDATE_RUNBOOK.md                ← Complete procedures (50+ pages)
│
├── ERP_MANUAL_UPDATE_IMPLEMENTATION.md      ← Technical details
│
├── scripts/
│   └── import_erp_rates.py                  ← Import tool
│
├── data/
│   ├── erp_rates_template.json              ← Use this for new updates
│   └── lta_pdfs/                            ← Store downloaded PDFs here
│
└── db/
    └── migrations/
        └── 001_add_version_tracking.sql     ← Run once (first-time setup)
```

---

## 🎯 Process Overview

```
┌─────────────────┐
│ LTA Notification│ ← Email/Website announcement
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Download PDF   │ ← From DataMall static datasets
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Convert to JSON │ ← Using template (manual or automated)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Test (Dry Run) │ ← No database changes, verify format
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Backup Database │ ← Safety first!
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Import to Prod  │ ← Actual update during maintenance window
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│     Verify      │ ← Database + API tests
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Commit to Git  │ ← Audit trail
└─────────────────┘
```

---

## ❓ FAQ

### Q: Why manual instead of automatic?

**A**: LTA removed the `/ERPRates` API endpoint in February 2026. ERP rates are now provided as static PDF files with ad-hoc updates (2-4 times per year). Manual import matches Singapore's notification-based process.

### Q: How often do I need to do this?

**A**: 2-4 times per year, only when LTA announces changes.

### Q: What if I make a mistake?

**A**: We have full rollback capability. Just restore from the backup you created before importing.

### Q: Can I automate this?

**A**: The import script can be automated once you have the JSON file. The PDF-to-JSON conversion is the only manual step (but can be automated with a PDF parser in the future).

### Q: Is this the same process for both Valhalla and TADA routing service?

**A**: Yes! Your TADA routing service has the same broken automatic sync. You can apply the same manual process there too.

### Q: Where do I get help?

**A**:
1. Check the Quick Guide for step-by-step instructions
2. Use the Cheat Sheet during actual updates
3. Review the Runbook for troubleshooting
4. Contact team lead if stuck

---

## 🚨 Emergency Contacts

| Issue | Action |
|-------|--------|
| Import fails | Check Quick Guide rollback section |
| API errors after import | Restore from backup |
| Can't find LTA PDF | Visit DataMall static datasets page |
| JSON validation errors | Compare with template format |
| Need help | Contact team lead |

---

## ✅ Quick Checklist

**Before any update:**
- [ ] LTA notification received
- [ ] Maintenance window scheduled
- [ ] Database migration completed (first-time only)

**During update:**
- [ ] PDF downloaded
- [ ] JSON created and validated
- [ ] Dry-run test passed
- [ ] Database backup created
- [ ] Import successful
- [ ] Verification passed

**After update:**
- [ ] Changes committed to Git
- [ ] Team notified
- [ ] Documentation updated

---

## 🎓 Training

**For new team members:**
1. Read `ERP_UPDATE_SUMMARY.md` (5 min)
2. Watch screen recording of update process (if available)
3. Practice with old data using dry-run mode
4. Shadow experienced person during actual update
5. Perform update with supervision

**For existing team:**
1. Read `docs/ERP_MANUAL_UPDATE_QUICK_GUIDE.md` (10 min)
2. Print `docs/ERP_UPDATE_CHEATSHEET.md`
3. Try one dry-run to understand the flow
4. Ready to go!

---

## 📞 Support Resources

- **LTA DataMall**: https://datamall.lta.gov.sg/
- **LTA Newsroom**: https://www.lta.gov.sg/content/ltagov/en/newsroom.html
- **LTA Support**: datamall@lta.gov.sg
- **Script Help**: `python scripts/import_erp_rates.py --help`

---

## 🎉 You're Ready!

**Everything you need is here:**
- ✅ Complete documentation
- ✅ Import script with all features
- ✅ Database version tracking
- ✅ Tested procedures
- ✅ Rollback capability
- ✅ Team training resources

**Next LTA notification?**
→ Open `docs/ERP_MANUAL_UPDATE_QUICK_GUIDE.md` and follow the steps!

---

**Last Updated**: 2026-02-26
**Status**: ✅ Production Ready
**Tested**: Yes (dry-run verified)

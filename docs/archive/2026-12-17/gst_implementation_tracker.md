> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# GST Implementation Tracker

| Component | Status | Notes |
|---|---|---|
| Models (`tax_categories` .. `tax_rules`) & Migrations | Completed | `tax/migrations/0001` & `0002` applied (36 states/UTs + 5 categories seeded) |
| Decimal GST Engine, Hierarchy & GSTIN Validator | Completed | `tax/services.py` + `checkout/tax.py` wired |
| DRF Public & RBAC Admin APIs + Reports | Completed | `tax/views.py`, `tax/urls.py`, `tax/serializers.py` |
| Unfold Admin, Sidebar & 8 CSV Templates | Completed | `tax/admin.py`, `import_tax_csv.py`, `data/templates/*.csv` |
| React Tax Components | Completed | `frontend/src/components/tax/*`, `frontend/src/services/tax.ts` |
| Automated Tests & 10 Docs | Completed | `tax/tests/test_tax_system.py`, `docs/gst_*.md` |

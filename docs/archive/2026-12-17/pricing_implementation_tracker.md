> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Pricing Implementation Tracker

| Component | Status | Notes |
|---|---|---|
| Models (`currencies` .. `currency_exchange_rates`) & Migrations | Completed | `pricing/migrations/0002` & `0003` applied (INR, 7 groups, `retail-inr` seeded) |
| Deterministic Pricing Engine, Margin & History Services | Completed | `pricing/master_services.py` |
| DRF Public & Confidential Admin APIs + Reports | Completed | `pricing/master_views.py`, `pricing/master_serializers.py`, `pricing/urls.py` |
| Unfold Admin, Sidebar & 8 CSV Templates | Completed | `pricing/admin.py`, `import_pricing_csv.py`, `data/templates/*.csv` |
| React Pricing Components | Completed | `frontend/src/components/pricing/*`, `frontend/src/services/pricing.ts` |
| Automated Tests & 9 Docs | Completed | `test_pricing_master.py`, `docs/pricing_*.md` |

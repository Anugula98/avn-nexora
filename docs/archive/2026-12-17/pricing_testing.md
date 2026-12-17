> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Pricing Testing

Automated tests in `backend/pricing/tests/test_pricing_master.py` and `backend/pricing/tests/test_pricing_engine.py` cover:
- Retail, wholesale, B2B approval gating, customer-specific pricing, and quantity tiers
- Overlapping price list items & overlapping quantity ranges
- MRP / minimum selling price validation & immutable `PriceHistory`
- Margin & contribution calculations + confidential RBAC protection on cost & margin endpoints
- All 8 CSV import/export types + `--dry-run` rollback

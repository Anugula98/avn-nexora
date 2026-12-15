# Documentation index

`docs/` is the single source of truth. The repository root holds only `README.md`. Older documents that overlapped these were moved to [`archive/2026-12-11/`](archive/2026-12-11/README.md) in F4. They are kept for history and are not maintained.

## Start here

| Topic | Document | Last checked against the code |
| --- | --- | --- |
| Can we launch? | [`LAUNCH_GATE.md`](LAUNCH_GATE.md): **NO-GO**, with the go/no-go list and owners | 2026-12-15 |
| What the owner must do before launch | [`OWNER_CHECKLIST.md`](OWNER_CHECKLIST.md) | 2026-12-15 |
| Phase A: defects, tests, status, recommendation | [`PHASE_A_REPORT.md`](PHASE_A_REPORT.md), plan status in [`ROADMAP.md`](ROADMAP.md) | A6, 2026-12-14 |
| Feature status (implemented / tested / pending / blocked) | [`PRODUCTION_READINESS.md`](PRODUCTION_READINESS.md) and [`IMPLEMENTATION_TRACKER.md`](IMPLEMENTATION_TRACKER.md) | F4 |
| Third-party services and credentials | [`INTEGRATIONS.md`](INTEGRATIONS.md) | 2026-12-15 |
| Going live on Render, step by step | [`PRODUCTION_RENDER.md`](PRODUCTION_RENDER.md); staging: [`STAGING_RENDER.md`](STAGING_RENDER.md) | 2026-12-15 |
| Deploying, backups, restore, rollback, monitoring, CI | [`DEPLOYMENT.md`](DEPLOYMENT.md) | A4; settings 2026-12-15 |
| Security design and findings | [`SECURITY.md`](SECURITY.md) | F4 |
| Running tests; what each suite covers | [`TESTING.md`](TESTING.md) | F1–F4 |
| API routes and who may call them | [`API_DOCUMENTATION.md`](API_DOCUMENTATION.md) (generated) and `frontend/openapi/schema.yml` | F4 (generated) |
| Database schema | [`DATABASE_ERD.md`](DATABASE_ERD.md) (generated; CI checks it) | F4 (`--check` passed) |
| Performance | [`PERFORMANCE.md`](PERFORMANCE.md) | F3 |
| Session reports | [`F1_REPORT.md`](F1_REPORT.md), [`F2_REPORT.md`](F2_REPORT.md), [`F3_REPORT.md`](F3_REPORT.md), [`F4_REPORT.md`](F4_REPORT.md) | each session |
| Evidence files | `f1_baseline/`, `f2_baseline/`, `f3_baseline/`, `f4_evidence/` | each session |

## Product and domain documents (not re-verified in F4)

These describe requirements and individual domains. They were **not checked against the code in F4**. Where they disagree with the documents above, the documents above win.

- **Requirements and design:** `PRD.md`, `FRD.md`, `TRD.md`, `ARCHITECTURE.md`, `ACCOUNTING_EXPORT.md`, `FEATURE_MATRIX.md`, `design_system.md`, `frontend_component_catalog.md`, `storefront_architecture.md`, `ui_ux_audit.md`, `ui_ux_implementation_tracker.md`.
- **Guides:** `ADMIN_GUIDE.md`, `USER_GUIDE.md`, `wagtail_cms_guide.md`, `csv_import_order.md`, `catalog_import_template.csv`.
- **GST:** the `gst_*.md` files.
- **Inventory and warehouse:** the `inventory_*.md` files, plus `stock_reservation.md`, `warehouse_management.md` and `procurement_management.md`.
- **Pricing:** the `pricing_*.md` files and `custom_print_pricing.md`.
- **Media:** the `media_*.md` files and `cloudinary_configuration.md`. Cloudinary variables are summarised and checked in `INTEGRATIONS.md`.
- **Product attributes and compatibility:** the `product_attribute_*.md` and `product_compatibility_*.md` files.
- **Integrations:** `api_integration.md`, `BAMBU_LAB_INTEGRATION.md`.

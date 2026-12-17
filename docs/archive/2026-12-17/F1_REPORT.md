> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# F1 — Schema hardening: session report

Status: **finished, waiting for human review.** Nothing has been committed. F2 has not started.

## Environment used

| Item | Value |
|---|---|
| Database | PostgreSQL **17.4**, local (CI uses `postgres:16-alpine`; **not** run on 16 in this session) |
| Settings | `config.settings.ci` for tests and migrations; `config.settings.production` for `check --deploy` |
| Providers | Payments: fake provider (Razorpay test-mode keys absent, 1 test skipped). Shipping: `FakeShippingProvider`. Cloudinary: mocked in tests. No live external calls were made. |
| Databases created | `avn_nexora_f1_empty`, `avn_nexora_f1_ci` (empty to head), `avn_nexora_f1_seed_base` (seeded, pre-F1), `avn_nexora_f1_seed` / `avn_nexora_f1_seed2` (seeded, then migrated to head), plus pytest's `test_*` copies |
| Not touched | the developer database `avn_nexora` (read-only queries only; **it has not been migrated**) |

## Acceptance criteria

| Criterion | Result |
|---|---|
| Migrations run forward on an empty database | Pass (`avn_nexora_f1_ci`) |
| Migrations run forward on seeded data, precheck finds zero violations | Pass. Fresh copy of the pre-F1 seeded DB: 43 migrations applied; `schema_precheck --fail --soft` = 0 constraint violations, 0 FK orphans |
| Tests reject negative price, negative refund, refund > paid, orphan payment, orphan invoice, duplicate invoice | Pass: `common/tests/test_f1_schema_integrity.py` |
| One stock model, cross-path test | Pass: `inventory/tests/test_stock_single_source.py` (fails on the old code: `assert 0 == 3`) |
| Lock-pattern guard fails when the bug is reintroduced | Pass: `common/tests/test_lock_pattern_guard.py::test_guard_detects_reintroduced_pattern` |
| ERD covers all models | Pass: 24 apps, 155 models (`docs/DATABASE_ERD.md`, `generate_erd.py --check`) |
| `makemigrations --check` clean | Pass |
| Full suite passes on PostgreSQL | Pass: 330 passed, 1 skipped (PostgreSQL 17.4) |
| `check --deploy`: no security warnings | Pass: production settings, "no issues (0 silenced)", was 280 (all drf_spectacular) |
| OpenAPI schema builds with no warnings | Pass: `spectacular --validate --fail-on-warn` exits 0 |

## Schema changes (before → after)

From `docs/f1_baseline/schema_inventory_{before,after}.json`:

| | Before | After |
|---|---|---|
| Named DB constraints | 5 | 154 |
| Integer reference columns | 55 | 38 (17 became FKs; the 38 left are documented soft links with a daily orphan check) |
| Models / apps | 155 / 24 | 155 / 24 |

- **Money:** non-negative / positive / 0–100 % / ordering checks on every money column. Totals must equal their components (orders, checkout sessions, invoices). Invoice and credit-note tax must equal the CGST+SGST+IGST split. Order lines and B2B lines: total = qty × unit price.
- **Sum caps (PostgreSQL triggers):** total refunds ≤ payment amount; total credit notes ≤ invoice total.
- **Foreign keys (PROTECT):** payment→order, refund→payment, refund→return request, invoice→order (one-to-one), credit note→order, shipment→order, shipment item→order line, return→order, warranty registration→order/variant, coupon redemption→order, checkout→confirmed order, print job→order, quote→order, B2B PO→order, order line→variant.
- **User references:** `SET_NULL`, plus a `customer_name` snapshot on Order (backfilled from the order address).
- **Partial unique constraints:** one refund per return request, one shipment item per order line, one active coupon redemption per order, one design revision number per order, one unlocated stock row per variant and warehouse.
- **Soft links (kept as integers, on purpose):** 38. Each one is listed with its reason in `common/integrity.py` and in the ERD, and checked daily by the `check-soft-link-orphans` beat task.

Migration pattern: each app has `*_f1_prepare_foreign_keys` (state-only swap and data fixes), then `*_f1_foreign_key_constraints` (orphan check, then FK enabled), then `*_f1_db_constraints` (violation precheck, then constraints). Each step stops with a readable error listing the offending rows instead of failing halfway through.

## Defects found

| # | Severity | Defect | Status | Evidence |
|---|---|---|---|---|
| 1 | High | Concurrent refunds with the same idempotency key both reached the payment gateway (double refund), then one failed on the DB | Fixed: key re-checked after the payment row lock | Reproduced on old code with PostgreSQL (2 gateway refunds); `test_concurrent_refunds_with_same_key_reach_provider_once` passes |
| 2 | High | Two stock systems (`StockLevel` for checkout, `InventoryLevel` for WMS) drifted. Cart holds were invisible to the warehouse; the dev DB had 8 legacy rows and 0 WMS rows | Fixed: WMS tables are the single source; legacy merged and frozen | Reproduced on old code (`assert 0 == 3`); cross-path test passes |
| 3 | High | No database-level money integrity: negative prices and refunds, over-refunds, orphan payments and invoices, and duplicate invoices were all accepted by the DB | Fixed: constraints, FKs, triggers | Acceptance tests above |
| 4 | High | Missing courier credentials silently fall back to `FakeShippingProvider`, **including in production**, so orders would get fake AWBs | **Open**: not F1 scope (provider work) | `integrations/shipping.py:get_shipping_provider` |
| 5 | Medium | `release_expired_reservations` task existed but was never scheduled, so expired cart holds were never released | Fixed: beat entry every 5 min | Config change; Celery beat **not run** in this session |
| 6 | Medium | Quote orders and B2B PO conversion stored a sentinel `variant_id = 0` | Fixed: NULL, enforced by FK | Seeded precheck found the row; migration repairs it |
| 7 | Medium | Cancelling or returning a quote order would restock non-existent "variant 0" (phantom stock). After the FK change it raised `IntegrityError`/`TypeError` instead | Fixed: custom lines skip stock | `test_cancel_order_with_non_catalogue_line_does_not_touch_stock`, `test_return_of_custom_quote_line_never_touches_stock` (both failed first) |
| 8 | Medium | `InventoryLevel` uniqueness ignored NULL location, so duplicate unlocated rows were possible | Fixed: partial unique constraint | Integrity test |
| 9 | Medium | 2 OpenAPI component name clashes (`ProductMedia`, `PurchaseOrder`) gave a wrong schema; 261 views were undocumented | Fixed | Schema builds with 0 warnings |
| 10 | Low | `register_warranty` accepted non-existent orders and variants | Fixed by FKs | Tests updated to use real rows |
| 11 | Low | `WarrantyClaim.support_ticket_id` is bigint but `SupportTicket.pk` is UUID; never written | **Open**: needs a decision (drop or convert) | Flagged by `schema_precheck --soft` (0 rows) |
| 12 | Low | `Shipment.warehouse_id` defaults to 1; `dispatch_transfer` uses the first level row | **Open** | Code reading only |

## OpenAPI accuracy

`@extend_schema` was added to 347 methods across 23 view modules by an AST codemod, then reviewed:

- **215 methods** describe their real request and response serializers (including 5 paginated lists).
- **132 methods** are marked `OpenApiTypes.OBJECT` because they return hand-built dicts or wrapped payloads. The schema is honest about them ("an object") but not detailed. The list is in `docs/f1_baseline/openapi_generic_endpoints.txt`; writing response serializers for them is follow-up work.
- Wagtail's `/api/v2/cms/*` endpoints are excluded from the OpenAPI document; they follow Wagtail's own v2 API contract.
- Shared choice sets get stable enum names (`ENUM_NAME_OVERRIDES`).

## Scope decisions (nothing deleted)

| Feature | Usage found | Decision |
|---|---|---|
| `Currency` | Used: `PriceList.currency` supplies the currency code in resolved prices | Keep as is |
| `CurrencyExchangeRate` | Admin CRUD, CSV import and one admin API; **no price calculation reads it** | API hidden behind flag `fx_exchange_rates_api` (off). Django admin and data kept |
| `media_master` | 16 API endpoints (2 public, 1 customer upload, 13 admin) and Django admin. The React media components exist but **no page mounts them** | API hidden behind flag `media_master_api` (off; 404 while off). Django admin and data kept. Confirmed by the owner on 2026-12-10: keep hidden |
| Cloudinary | Core storage for catalog, printing, editorial and media; used throughout | Keep |
| Delhivery | Selectable courier (`DELIVERY_PROVIDER=delhivery`); Shiprocket is the default | Keep. See defect 4 |

**Safe to remove later (needs approval):** the frozen legacy tables `stock_levels`, `stock_movements` and `stock_reservations` (merged; kept for audit). If multi-currency is not planned, `CurrencyExchangeRate` could go too. The unmounted media React components should be either mounted or removed.

Turn a flag on with `python manage.py shell -c "from common.flags import set_flag; set_flag('media_master_api', True)"`.

## Test counts

Full suite on PostgreSQL 17.4 (`--create-db`, `config.settings.ci`): **330 passed, 1 skipped, 0 failed** (baseline before F1: 297 passed, 1 skipped). Only skip: `payments/tests/test_payments.py` Razorpay live test-mode check (keys not configured: **externally blocked**).

## Not verified in this session

- PostgreSQL 16 (CI version); only 17.4 was run.
- The new CI steps on GitHub Actions (each was run locally in the same order).
- Frontend build and tests; Docker build (Docker was not running).
- Celery beat actually firing the two new schedules.
- Live Razorpay, Shiprocket, Delhivery and Cloudinary (no credentials: externally blocked).
- Migration of the developer database `avn_nexora`. Run `python manage.py schema_precheck` there before `migrate`.
- Reverse (backward) migrations.

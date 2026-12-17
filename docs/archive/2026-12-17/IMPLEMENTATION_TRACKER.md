> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# AVN Nexora Implementation Tracker

## Production setup (2026-12-15)

`render.production.yaml` and [`PRODUCTION_RENDER.md`](PRODUCTION_RENDER.md) written; start-up checks for email and payment keys;
local rehearsal with production settings, a real worker, scheduler and SMTP ([`TESTING.md`](TESTING.md)). Not deployed.

## Status in session A5 (2026-12-14)

- The status per area, with the tests that ran, is in [`PRODUCTION_READINESS.md`](PRODUCTION_READINESS.md). Phase A
  and later work is in [`ROADMAP.md`](ROADMAP.md). Where they disagree with the tables below, they win.
- A5 ran every backend test and the Chromium browser tests; no outside service was called.
- Rows corrected in A5 say "A5" in their cells. The others were not checked one by one.

## Status in F4 (2026-12-11)

The phase tables below were written before F1, phase by phase. Their "Tested: Yes" entries are
the original authors' claims and do **not** say which database or providers were used. F4 did
not re-derive every row; instead:

- **Per-area status with F4 evidence** (database, providers, test counts, e2e journeys) is in
  [`PRODUCTION_READINESS.md`](PRODUCTION_READINESS.md). Where it and this file disagree, it wins.
- Every backend test ran in F4: 952 tests, 951 passed, 1 skipped (live Razorpay, no keys), on
  PostgreSQL 17.4 with fake/mocked providers (`TESTING.md`, `F4_REPORT.md`).
- No row is tested against a live third-party service. Live checks are externally blocked and
  listed with owners in [`LAUNCH_GATE.md`](LAUNCH_GATE.md); integrations in
  [`INTEGRATIONS.md`](INTEGRATIONS.md).
- Rows corrected in F4 say "F4" in their cells.

## Phase 0 – Foundations

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| Repository layout & docs (`README.md`, `ARCHITECTURE.md`, `SECURITY.md`) | Yes | Yes | - | - |
| Backend skeleton (split settings, Celery, JSON logging, `/healthz`, `/readyz`) | Yes | Yes | - | - |
| Custom `User`, registration, email verification, login/logout, password reset | Yes | Yes | - | - |
| Optional TOTP MFA & saved addresses with 6-digit PIN code | Yes | Yes | - | - |
| RBAC (11 roles, `has_permission`, `RBACPermission` default-deny) | Yes | Yes | - | - |
| Append-only `AuditLog` | Yes | Yes | - | - |
| Feature flags (`common.flags`) | Yes | Yes | - | - |
| Security baseline (headers, `SECURE_*`, rate limiting, password validators, `pip-audit`) | Yes | Yes | - | - |
| Frontend skeleton (themes, layout, 7 pages, typed API client) | Yes | Yes | - | - |
| Docker Compose, Nginx & GitHub Actions CI | Yes | - | - | Docker Desktop image pull blocked by `auth.docker.io` x509 TLS proxy/CA |

## Phase 1 – Catalog and shop

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| Catalog models (Brand, Category, Product, Variant INR/GST/HSN, Media, Attributes, Compatibility, Bundles) | Yes | Yes | - | - |
| Inventory (Warehouse, StockLevel, StockMovement, Supplier, atomic `select_for_update` reservations) | Yes | Yes (50-thread concurrency test) | - | - |
| Expired reservation Celery task & Inventory Manager low-stock alert | Yes | Yes | - | - |
| Cart & Wishlist (guest cart merge on login, price/stock revalidation, qty limits) | Yes | Yes | - | - |
| Product comparison (2–4 products, same type, aligned attributes) | Yes | Yes | - | - |
| Search (PostgreSQL FTS + GIN index migration, suggestions, filters, pagination, bounded queries) | Yes | Yes | - | - |
| Admin cockpits (Product & Inventory API + UI, RBAC, AuditLog, CSV import/export) | Yes | Yes | - | - |
| SSR Storefront pages, SEO metadata, sitemap, canonical URLs, Product JSON-LD | Yes | Yes (build + unit tests) | - | Live Playwright + Lighthouse run requires full stack running |
| Media upload (Cloudinary + local fallback, type/size validation, Pillow responsive resize task) | Yes | Yes | - | - |
| Seed data (`seed_demo_catalog` across all 6 types, blocked in production) | Yes | Yes | - | - |
| OpenAPI `/api/schema/` & `/api/docs/` + ERD, API & Feature Matrix docs | Yes | Yes | - | - |

## Phase 2A – Orders and status machine

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `orders` models (`Order`, `OrderLine`, `OrderAddress`, `OrderStatusHistory`) | Yes | Yes | - | - |
| Allowed transitions table & `transition()` service + AST lint guard | Yes | Yes (full 81-case matrix) | - | - |
| Non-guessable `order_number` / `lookup_token` & guest lookup protection | Yes | Yes | - | - |
| Atomic order creation committing stock reservations (`commit_reservation`) | Yes | Yes (with rollback test) | - | - |
| Idempotent pre-shipment order cancellation & stock restoration | Yes | Yes | - | - |

## Phase 2B – Promotions

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `promotions` models (`Coupon`, `CouponRedemption`) | Yes | Yes | - | - |
| Pure `apply_coupon` (`percentage`, `fixed_amount`, `free_shipping`, expiry, limits, exclusions) | Yes | Yes | - | - |
| Exact-paisa proportional line discount spread (`ROUND_HALF_UP`) | Yes | Yes | - | - |
| Atomic `redeem_coupon` & `release_coupon_redemption` | Yes | Yes (concurrency test) | - | - |
| Marketing cockpit API & UI (`/admin/marketing`) with RBAC & AuditLog | Yes | Yes | - | - |

## Phase 2C – Checkout and GST calculation

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `integrations` provider interfaces (`PaymentProvider`, `ShippingProvider`, fakes) | Yes | Yes | - | - |
| `SellerSettings` & GST split (`CGST`+`SGST` intra-state, `IGST` inter-state) | Yes | Yes | - | - |
| `CheckoutSession` (PIN serviceability, price/stock change detection, idempotent confirm) | Yes | Yes | - | - |
| Checkout UI (`/checkout`) & Playwright guest checkout spec | Yes | Yes (build + spec) | - | Live Playwright run requires full stack running |

## Phase 2D – Payments (Razorpay)

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `payments` models (`Payment`, `PaymentEvent`, `Refund`, `ReconciliationMismatch`) | Yes | Yes | - | - |
| `RazorpayPaymentProvider` behind `PaymentProvider` (env keys only, no card data) | Yes | Yes (unit/fake) | - | Razorpay test-mode live API skipped without `RAZORPAY_KEY_ID`/`RAZORPAY_KEY_SECRET` |
| Server-side signature verification & race-safe `paid` transition | Yes | Yes | - | - |
| Idempotent webhook endpoint (raw body + Celery task) | Yes | Yes (5x parallel test) | - | - |
| Failed payment retry, unpaid order expiry & daily reconciliation | Yes | Yes (F4: PostgreSQL 17.4, fake provider) | F4 fix: expiry and reconciliation were never scheduled in Celery beat; now scheduled and tested (`test_beat_schedule.py`) | - |

## Phase 2E – Shipping (Delhivery and Shiprocket)

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `ShiprocketShippingProvider` behind `ShippingProvider` (token cache, retries, PIN cache) | Yes, repaired 2026-12-15 (L-56) | Yes: every request, against a stand-in | - | Shiprocket account (only if switched on) |
| `DelhiveryShippingProvider`, used first; couriers chosen by flags in Django admin | Yes, 2026-12-15 | Yes: every request, against a stand-in | - | Live key; first live shipment (LAUNCH_GATE L-03, L-22) |
| `shipping` models (`Shipment`, `ShipmentItem`, `TrackingEvent`, `ShippingRate`) | Yes | Yes | - | - |
| Shipment creation & idempotent retry from Order Management API | Yes | Yes | - | - |
| Tracking webhook, polling task & customer tracking timeline | Yes | Yes | - | - |
| Graceful flat-rate checkout fallback on provider timeout | Yes | Yes | - | - |

## Phase 2F – GST invoices and credit notes

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| Admin-editable `SellerSettings` (marked `requires_professional_review`) | Yes | Yes | - | Tax settings require professional legal/CA validation before launch |
| Gap-free FY `InvoiceCounter` (April–March) under concurrency | Yes | Yes (100-thread test) | - | - |
| Immutable `Invoice` & `CreditNote` with PDF generation & private storage | Yes | Yes | - | - |
| Expiring signed download links with strict owner/Finance RBAC check | Yes | Yes | - | - |
| Finance GST summary & CSV invoice register export | Yes | Yes | - | - |

## Phase 2G – Returns, refunds and warranty

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `ReturnPolicySettings` (marked `requires_legal_review`) | Yes | Yes | - | Return policy requires legal review before launch |
| `ReturnRequest` flow (policy window, type check, approval, pickup, inspection, conditional restock) | Yes | Yes | - | - |
| Idempotent full & partial `issue_refund` (never exceeds paid amount) + `CreditNote` | Yes | Yes | - | - |
| `WarrantyRegistration` & in-period `WarrantyClaim` | Yes | Yes | - | - |

## Phase 2H – Notifications, dashboards and end-to-end tests

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `notifications` (`EmailTemplate`, `NotificationLog`, Celery retries, pluggable `SMSProvider`) | Yes | Yes | SMS is not implemented: only `NullSMSProvider` (LAUNCH_GATE L-18) | Production SMTP (L-04). Real SMTP to a local mail catcher: 2026-12-15 |
| Customer `/orders` & Admin `/admin/orders`, `/admin/finance` cockpits | Yes | Yes (build + RBAC) | - | - |
| Phase 2 Playwright E2E suites (`e2e/phase2.spec.ts`) | Yes | Yes (typecheck + build) | - | Live Playwright + Razorpay test-mode run requires running stack + keys |
| Updated `API_DOCUMENTATION.md`, `DATABASE_ERD.md`, `SECURITY.md` | Yes | Yes | - | - |

## Phase 3A – Secure upload and storage

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `printing` app (`ModelFile`, `PrintingStorageSettings`) | Yes | Yes | - | - |
| STL, 3MF, OBJ & STEP (manual-review-only) pre/post-upload validation | Yes | Yes | - | - |
| Private Cloudinary signed download URLs + signed local fallback | Yes | Yes (local + mocked Cloudinary) | - | Live Cloudinary upload/download test requires Cloudinary credentials |
| Owner/session authorization (`403` cross-user) & expiring signed URLs | Yes | Yes | - | - |
| Guest session-bound upload & automatic claim on login | Yes | Yes | - | - |
| Retention settings (RBAC + AuditLog) & abandoned upload cleanup Celery task | Yes | Yes | - | - |

## Phase 3B – Isolated analysis worker

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| Dedicated `analysis` Celery queue, `Dockerfile.analysis` & `analysis_internal` isolated Docker network | Yes | - | F4, by reading compose: the analysis worker cannot reach uploaded files in either storage mode (DEPLOYMENT.md D-F4-11, LAUNCH_GATE L-12) | Live Docker Compose container build/run blocked by Docker Desktop `auth.docker.io` proxy/CA |
| ClamAV `zINSTREAM` malware scan & EICAR quarantine (`status=rejected`, `analysis_status=quarantined`) | Yes | Yes (EICAR + mock `clamd` TCP) | - | Live `clamav` container scan requires Docker Compose runtime |
| 3MF zip-bomb protection (max entries, expanded size, compression ratio, path traversal) | Yes | Yes | - | - |
| Trimesh analysis (bounding box, volume, surface area, triangles, watertightness, non-manifold edges, safe repair) | Yes | Yes (cube, cylinder, non-manifold, corrupted) | - | - |
| `PrinterProfile` build-volume fit check & RBAC admin APIs (`manage_quotation` + AuditLog) | Yes | Yes | - | - |
| Time-limit (`SoftTimeLimitExceeded`) & memory-limit (`MemoryError`) failure reporting | Yes | Yes | - | - |

## Phase 3C – 3D preview and configuration UI

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| Admin-managed print option tables (`PrintMaterial`, `PrintColor`, `PrintLayerHeight`, `PrintInfillOption`, `PrintFinishOption`, `PrintDeliveryOption`, `ModelConfiguration`) + `seed_printing_options` | Yes | Yes | - | - |
| Material compatibility & rescaled build-volume validation API (`POST /api/v1/printing/files/<id>/configure/`) + RBAC admin options | Yes | Yes | - | - |
| Three.js + React Three Fiber viewer (`ModelViewer3D`) with orbit, zoom, grid, dimensions, scale, signed-URL load & non-3D WebGL fallback | Yes | Yes (build + unit) | - | Live WebGL canvas interaction requires browser runtime |
| Accessible mobile-friendly `/custom-print` configurator (`PrintConfigurator`) with mm/% scaling & plain-language warnings | Yes | Yes (unit + build) | - | Live Playwright + Lighthouse (>= 90) run requires full stack running |
| Playwright E2E spec (`e2e/phase3c.spec.ts`) | Yes | Yes (typecheck + build) | - | Live Playwright run requires running backend + frontend |

## Phase 3D – Pricing engine

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `pricing` app (`PricingConfigVersion`, `MaterialRate`, `FinishRate`, `QuantityBreak`) | Yes | Yes | - | - |
| Pure `Decimal` rough estimator (`estimate_rough_weight_and_time`) & formula calculator (`calculate_print_price`, `ROUND_HALF_UP` paisa) | Yes | Yes | - | - |
| Immutable versioned pricing (old versions reproduce exact historical prices) & RBAC admin APIs (`manage_quotation` + AuditLog) | Yes | Yes | - | - |
| Property test confirming price never decreases when weight, time, or quantity increases | Yes | Yes | - | - |

## Phase 3E – Quotation workflow and checkout

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `quotations` app (`QuotationSettings`, `QuoteRequest`, `QuoteStatusHistory`) & transition state machine + AuditLog | Yes | Yes | - | - |
| Staff review/editable quote + customer email notification + price-lock after acceptance | Yes | Yes | - | - |
| Quote expiry enforcement (`accept_quote` + `expire_stale_quotes_task`) & revision requests | Yes | Yes | - | - |
| Accepted quote → Phase 2 Order + Payment (`create_order_from_quote`, `mark_quote_paid_for_order`) + GST Invoice | Yes | Yes | - | - |
| Customer `/quotes` & `/quotes/[id]` + Admin `/admin/quotations` cockpit + RBAC | Yes | Yes (build + API) | - | Live Playwright run requires running backend + frontend |

## Phase 3F – Personalised products

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `PersonalisedProductType` (7 seeded types: statues, busts, keychains, nameplates, corporate gifts, miniatures, home décor), `PersonalisedOrder`, `PersonalisedAsset`, `DesignRevision` | Yes | Yes | - | - |
| Private photo/logo/preview upload validation (`validate_image_asset` + ClamAV/EICAR check) & authorized expiring signed URLs (`403` cross-user) | Yes | Yes | - | - |
| Design review & revision history + production blocked before customer approval (`start_personalised_production`) | Yes | Yes | - | - |
| `image_to_3d` feature flag kept off in backend only with no visible UI | Yes | Yes | - | - |
| Frontend `/personalised` order & design review page | Yes | Yes (build) | - | Live Playwright run requires running backend + frontend |

## Phase 4A – Printer registry and materials

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `manufacturing` app (`Printer`, `MaintenanceLog`, `Spool`) | Yes | Yes | - | - |
| Seeded `Bambu Lab H2D` entry with zero assumed specification values | Yes | Yes | - | - |
| `Spool` inventory link (`consume_spool_from_inventory` → Phase 1 `StockMovement`) | Yes | Yes | - | - |
| Scheduled maintenance due-date reminder task (`check_printer_maintenance_reminders_task`) | Yes | Yes | - | - |
| Strict RBAC (`accounts.manage_manufacturing` — Manufacturing Operator & Super Admin only) + AuditLog | Yes | Yes | - | - |

## Phase 4B – Print jobs and scheduling

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `PrintJob` model (`quote_id` & `personalised_order_id` unique constraints) & auto-creation on paid order | Yes | Yes | - | - |
| Production queue ordered by `priority`, `due_at`, `created_at` + compatible printer suggestion | Yes | Yes | - | - |
| Material & build-volume compatibility enforcement (rejects incompatible assignments) + human override | Yes | Yes | - | - |
| Personalised order manufacturing gate (blocked before 3F design approval) | Yes | Yes | - | - |

## Phase 4C – Operator workflow and printer connector

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `PrinterConnector` interface & `ManualPrinterConnector` default (`bambu_lab_connector` flag off + `BAMBU_LAB_INTEGRATION.md`) | Yes | Yes | - | - |
| Operator actions (`start`, `pause`, `complete`, `fail` with reason & photo, `reprint`) + `PrintJobEvent` history & AuditLog | Yes | Yes | - | - |
| Spool deduction on completion/failure & low-spool-weight email alert at threshold | Yes | Yes | - | - |
| Frontend Operator console (`/admin/manufacturing`) | Yes | Yes (build) | - | Live Playwright run requires running backend + frontend |

## Phase 4D – Quality, packing, costing and dashboards

| Feature | Implemented | Tested | Pending | Externally blocked |
| --- | --- | --- | --- | --- |
| `QCChecklistTemplate`, `QualityInspection` (pass/fail + photo + rework path), & `PackingChecklist` | Yes | Yes | - | - |
| Shipping QC gate (`assert_order_ready_to_ship` in `shipping/services.py`) & `handoff_order_to_shipping` | Yes | Yes | - | - |
| `JobCostRecord` & per-order margin report (`compute_order_margin_report`) | Yes | Yes | - | - |
| Customer-friendly status mapping (`CUSTOMER_STATUS_MAP`) & milestone notifications | Yes | Yes | - | - |
| Manufacturing dashboard KPIs (printer utilisation, queue length, failure rate, material usage, OTD) + UI | Yes | Yes (API + build) | - | Live Playwright run (`e2e/phase4d.spec.ts`) requires running stack |

## Phase 5A – Business accounts and pricing

| Feature | Implemented | Tested | Pending | Externally blocked |
| :--- | :--- | :--- | :--- | :--- |
| `b2b` app: `Organisation`, `OrganisationMembership` (`buyer`, `approver`, `admin`), staff verification | Yes | Yes | - | - |
| Indian GSTIN format validation (format-only; no external GST DB lookup) | Yes | Yes | - | Live GST portal / government API verification not configured |
| `BulkPriceTier` & `OrganisationPriceListItem` negotiated pricing via `get_effective_unit_price` in cart, checkout & orders | Yes | Yes | - | - |
| Strict B2B data isolation (403 for non-members on price list & org orders) | Yes | Yes. **A5:** a hole was fixed: a company admin could attach any customer and read their orders. Only staff add members now | Invitations (L-53) | - |

## Phase 5B – RFQ, purchase orders and approvals

| Feature | Implemented | Tested | Pending | Externally blocked |
| :--- | :--- | :--- | :--- | :--- |
| `RequestForQuote`, `RFQLineItem`, `RFQAttachment` & `RFQMessage` negotiation thread, staff quoting, `valid_until` expiry, and approver/admin acceptance | Yes | Yes | - | - |
| `PurchaseOrder` & `PurchaseOrderLineItem` (with document reference, RFQ or direct lines) and `Organisation.credit_terms_enabled` (off by default, staff-controlled) | Yes | Yes | - | - |
| Member `spending_limit_inr` & internal B2B approval workflow (`buyer` blocked above limit / without limit; `approver`/`admin` approve/reject with audit trail) | Yes | Yes | - | - |
| Approved PO conversion to `orders.Order`, B2B GST invoice with `buyer_gstin` (reusing Phase 2 numbering), & downloadable CSV/JSON statement | Yes | Yes | - | - |
| `EnterpriseEnquiry` lead capture (`POST /b2b/enquiries/`) & staff-only assignment/status tracking (`403` for customers) | Yes | Yes | - | - |

## Phase 5C – Support desk

| Feature | Implemented | Tested | Pending | Externally blocked |
| :--- | :--- | :--- | :--- | :--- |
| `support` app: `SupportTicket` (categories, priority, SLA timers, links to order/product/serial/warranty claim), `TicketMessage`, `TicketAttachment`, `CannedReply`, `TicketAssignmentRule` | Yes | Yes | - | - |
| Bidirectional email threading (outbound agent email via `send_mail`, inbound email webhook `/support/inbound-email/`), internal notes hidden from customers | Yes | Yes | - | Live SMTP / inbound email provider routing requires production mail credentials |
| Attachment validation (extension whitelist, 10 MB limit, executable/script magic byte rejection) | Yes | Yes | - | - |
| SLA breach flagging (`flag_sla_breaches` + Celery task `check_support_sla_breaches`), auto-assignment rules, & strict customer isolation (`403` for non-owners and admin endpoints) | Yes | Yes | - | - |

## Phase 5D – Service requests and knowledge base

| Feature | Implemented | Tested | Pending | Externally blocked |
| :--- | :--- | :--- | :--- | :--- |
| `ServiceRequest` & `ServiceRequestStatusHistory` (`submitted` → `scheduled` → `quoted` → `quote_accepted` → `in_progress` → `completed` → `closed`) with customer visibility & `403` isolation | Yes | Yes | - | - |
| `HelpArticle` knowledge base & FAQs with search (`/support/kb/`) and ticket-creation suggestions (`/support/kb/suggest/`) | Yes | Yes | - | - |
| Support & B2B cockpit reports (`/support/admin/reports/`, `/b2b/admin/reports/`) with RBAC & audit logging | Yes | Yes | - | - |
| Frontend `/b2b` & `/support` portals + Playwright spec (`e2e/phase5d.spec.ts`) | Yes | Yes (lint + typecheck + Vitest) | - | Live Playwright run (`e2e/phase5d.spec.ts`) requires running stack |

## Phase 6A – CMS, SEO and legal pages

| Feature | Implemented | Tested | Pending | Externally blocked |
| :--- | :--- | :--- | :--- | :--- |
| `cms` app: `Banner`, `NavigationItem`, `Page` (landing & legal), `BlogPost`, `RedirectRule` | Yes | Yes | - | - |
| `Content Editor` RBAC (`accounts.manage_content`), draft preview (`?preview=true`), and deployment-free publishing with audit log (`403` for other roles) | Yes | Yes | - | - |
| Editable legal page templates (`terms`, `privacy`, `shipping`, `returns`, `warranty`) marked *Requires professional legal review before launch.* | Yes | Yes | - | Qualified professional legal review required before launch |
| Dynamic sitemap (`/cms/sitemap/` + `frontend/src/app/sitemap.ts`), canonical URLs, SSR `/legal/[slug]` & `/pages/[slug]`, and real-only JSON-LD structured data | Yes | Yes | - | - |

## Phase 6B – Security review

| Feature | Implemented | Tested | Pending | Externally blocked |
| :--- | :--- | :--- | :--- | :--- |
| Mandatory TOTP MFA for sensitive staff roles (`Super Admin`, `Finance`, `Order Manager`, `Quotation Manager`, `Support Agent`) + disable block | Yes | Yes | - | - |
| OWASP Top 10 fixes: JSON-LD `<script>` `<` escaping (`\u003c`), relative redirect enforcement, unsafe URL scheme rejection | Yes | Yes | - | - |
| Permission-violation & IDOR tests across all admin & customer endpoints + security headers check | Yes | Yes | - | - |
| Dependency audit (`pip-audit`: 0 known vulnerabilities; `npm audit --audit-level=high`: 0 vulnerabilities) & `SECURITY.md` findings log | Yes | Yes | - | - |

## Phase 6C – Performance and reliability

| Feature | Implemented | Tested | Pending | Externally blocked |
| :--- | :--- | :--- | :--- | :--- |
| Composite DB indexes on `catalog.Product` and `orders.Order` + `EXPLAIN` verification | Yes | Yes | - | - |
| Redis hot-read caching (`get_cached_active_categories`) with automatic invalidation on category changes | Yes | Yes | - | - |
| Celery retry/backoff (`ReliableTask`) & `DeadLetterTask` persistence on task failure | Yes | Yes | - | - |
| Graceful degradation (`503 Service Unavailable`) on Razorpay timeout & invoice storage `OSError` + Shiprocket flat-rate fallback | Yes | Yes | - | - |
| k6 (`scripts/loadtest_k6.js`) & Locust (`scripts/locustfile.py`) load test suites + `docs/PERFORMANCE.md` SLO targets | Yes | - | - | Live multi-user load test run requires provisioned staging stack |

## Phase 6D – Observability, backups and deployment

| Feature | Implemented | Tested | Pending | Externally blocked |
| :--- | :--- | :--- | :--- | :--- |
| Prometheus `/metrics` endpoint, alert rules (`prometheus-alerts.yml`), Grafana dashboard (`grafana-dashboard.json`), & Sentry production hook (`SENTRY_DSN`) | Yes | Yes (F4: token auth, queue depth, broker and failed-attempt metrics; `promtool` checks of rules and staging config) | F4: `/metrics` was public (fixed); staging Prometheus scraped nothing (fixed) | Scrape token, Alertmanager routing, Sentry DSN (L-11) |
| Backup & restore scripts (`scripts/backup.ps1`, `scripts/restore.ps1`) with RPO (15m) & RTO (30m) documented in `docs/DEPLOYMENT.md` | Yes | Yes (F4, local: `scripts/ops/restore_drill.py` PASS; the `.ps1` scripts were not run) | No scheduled backups; RPO/RTO are targets only (L-08) | Production-size restore (L-08) |
| Production Nginx HTTPS + rate limiting (`infrastructure/nginx/production.conf`), `docker-compose.staging.yml`, & rollback runbook | Yes | Local fault drills and schema rollback PASS (F4) | - | Staging fault drills and deployment rollback rehearsal (L-09, L-10) |

## Phase 6E – Accessibility, documentation and launch checklist

| Feature | Implemented | Tested | Pending | Externally blocked |
| :--- | :--- | :--- | :--- | :--- |
| Playwright accessibility & mobile/desktop responsive spec (`frontend/e2e/accessibility.spec.ts`) | Yes | Yes (lint + typecheck) | - | Live Playwright + Lighthouse & screen-reader pass requires running stack |
| Full documentation suite (`PRD.md`, `FRD.md`, `TRD.md`, `ADMIN_GUIDE.md`, `USER_GUIDE.md`, `TESTING.md`) | Yes | - | - | - |
| `PRODUCTION_READINESS.md` feature matrix, named blocker owners/dates, & launch sign-off checklist | Yes | - | - | Live credentials, CA/legal sign-off, DPDP review, & live order/refund walkthrough |

## Storefront 3D and UI upgrade (2026-12-14)

Tested on a local production build with demo data: PostgreSQL 17, Chromium on an Intel HD 630 GPU, fake providers.

| Feature | Implemented | Tested | Pending | Externally blocked |
| :--- | :--- | :--- | :--- | :--- |
| Storefront polish: theme tokens, footer, share image, category tiles, trust strip | Yes | Yes (unit, e2e) | - | Category and share images are not on Cloudinary yet; business contact, GSTIN and social `NEXT_PUBLIC_*` values |
| 3D home page hero with image fallback | Yes | Yes (unit, e2e fallback, GPU browser) | Playback on a real phone | - |
| Product 3D model field, viewer and filament colour preview | Yes | Yes (backend, unit, GPU browser) | Resin bottle not checked in a browser | GLB model files |
| Custom-print viewer: build volume, overhangs, wireframe, worker parsing | Yes | Yes (unit, e2e, 75 MB STL in a GPU browser) | 3MF files from real slicers | - |
| Live stock and order status by polling; cached product pages | Yes | Yes (unit, e2e) | Server-Sent Events, see `frontend_component_catalog.md` | Needs an async API service |

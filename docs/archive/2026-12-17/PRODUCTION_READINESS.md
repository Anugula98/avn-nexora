> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Production readiness: feature status

**Launch status: NO-GO.** The go/no-go list, with owners and dates, is in [`LAUNCH_GATE.md`](LAUNCH_GATE.md).

**Latest full run, 2026-12-15** (after the courier and email work): backend 1440 passed, 4 skipped on PostgreSQL 17.4; browser 117 of 118, the last one on a repeat (`TESTING.md`) (Chromium); fake providers. A rehearsal with production settings, a real worker and real SMTP on one computer also passed ([`TESTING.md`](TESTING.md)). How to go live: [`PRODUCTION_RENDER.md`](PRODUCTION_RENDER.md).

The table was made in session A5 on 2026-12-14; rows changed since then carry a date. "Tested" means the tests for that area ran in A5:

- **Backend:** 1289 passed, 4 skipped (Razorpay test keys not set). PostgreSQL 17.4, background jobs run in place. Fake or mocked payment, courier, Cloudinary, mail and virus scanner. The skipped tests need Razorpay test keys.
- **Browser:** 97 of 98 passed. The guest purchase failed once: the local database took over 5 s to accept a connection on a busy computer. Repeated five times with the company journey: 5 of 5 each. Chromium, demo data. Firefox, WebKit, tablet, phone and Lighthouse passed in GitHub CI on commit `2254256` (A5).
- **Shop unit tests:** 185 passed; types and lint clean.
- **No outside service was called.** [`INTEGRATIONS.md`](INTEGRATIONS.md) shows what each one still needs.

Status words: **Implemented**; **Tested** (A5, as above); **Pending** (work not done); **Blocked** (needs credentials, infrastructure or an outside professional; the ID points to `LAUNCH_GATE.md`).

| Area | Implemented | Tested in A5: backend tests by app, and browser | Pending | Blocked |
| --- | --- | --- | --- | --- |
| Accounts, sign-in, email verification, password reset, staff MFA, RBAC, audit log, feature flags | Yes | accounts 45, audit 1, plus `common` (flags, RBAC). Permission matrix over all 273 API routes, every staff role, and four kinds of stranger on one customer's records. E2E: sign-in setup, `security.spec.ts` | TOTP replay fixed 2026-12-14 (L-15) | Production email for verification and reset mails (L-04) |
| Catalogue, search, compare, compatibility, product media | Yes | catalog 33, media_master 19, editorial 3. E2E: purchase journey | Product-page caching decision (L-20) | Production storage for media (L-05) |
| Inventory: reservations, warehouses, procurement | Yes | inventory 52, plus F1 integrity tests in `common` | — | — |
| Cart, wishlist, guest cart merge | Yes | cart 1, plus F2 and F3 tests in `common` and `orders`. E2E: purchase | — | — |
| Orders and order tracking | Yes | orders 113. E2E: orders journey (6/6) | — | — |
| Promotions and coupons | Yes | promotions 4. E2E: coupon at checkout | — | — |
| Checkout, GST calculation | Yes | checkout 31, tax 3. E2E: checkout computes shipping and GST (the CGST/SGST/IGST split is asserted only in backend tests) | — | GST rules reviewed by a chartered accountant (L-06) |
| Payments: Razorpay, verification, webhooks, reconciliation | Yes. Reconciliation and unpaid-order expiry are now scheduled (F4) | payments 77 (some skipped without keys); integrations 27, including 5 Razorpay contract tests. E2E: fake checkout success, failure and retry. Fault drill: failed attempts visible in metrics | — | Live keys, live order (L-01) |
| Shipping: Delhivery (first) and Shiprocket, chosen by flag | Yes, 2026-12-15 (L-56). Tracking polling is scheduled (F4) | `shipping/tests/test_delhivery.py` and `test_shiprocket.py` check every request against stand-ins; also shipping 4 and provider selection | — | Live key; the first real shipment and return happen in production before opening (L-03, L-22) |
| GST invoices and credit notes | Yes | invoices 5, plus F1 constraints (credit note ≤ invoice). E2E: B2B order invoice; credit note after a partial refund | — | Invoice format reviewed by a chartered accountant (L-06) |
| Returns, refunds, warranty | Yes | returns 5, plus F1 refund race and constraints. E2E: return with a partial refund and credit note | Staff screens for approval and inspection (L-16) | Live refund (L-02) |
| Notifications (email templates, logs) | Yes | notifications 8, plus mail-outbox assertions in 7 other apps | — | Production SMTP (L-04). Local SMTP rehearsal passed 2026-12-15 |
| Custom 3D print: upload, scan, analysis, preview, pricing, quotes | Yes | printing 16, pricing 8, quotations 2. E2E: custom-print journey (WebGL fallback path). Fault drill: n/a | Compose analysis worker cannot read files (L-12) | Real clamd check (L-23); production storage (L-05) |
| Personalised products | Yes | printing tests. E2E: personalised journey (staff steps via API) | Staff preview screen (L-16) | — |
| Manufacturing: printers, jobs, operator flow, spools, QC | Yes, manual connector only (no Bambu Lab network connector) | manufacturing 21 | — | — |
| B2B: organisations, pricing, RFQ, PO approvals | Yes. Two serious holes fixed in A5 (`SECURITY.md` S-A5-01, 02) | b2b 4, plus the access tests in `common`. E2E: B2B journey (registration screen; the rest via API) | Staff and customer screens for RFQ and PO (L-16) | — |
| Support desk, service requests, knowledge base | Yes. Inbound-email secret fixed (F4) | support 3, plus `test_inbound_secret_setting`. E2E: support journey | Agent reply screen (L-16) | Mail-provider inbound routing (L-17) |
| CMS (Wagtail), SEO, sitemap, legal pages | Yes | cms 1, editorial 3. Public CMS routes in the permission matrix | — | Legal pages reviewed by a lawyer (L-06) |
| SMS | **No** (`NullSMSProvider`) | n/a | Decision (L-18) | — |
| Security controls | Yes | Permission and role tests; dependency audits; log and data scan (`SECURITY.md`). The image scan runs in CI | Open findings in `SECURITY.md` | Data-protection review (L-07) |
| Performance and reliability | Yes | `common` performance tests. Fault drills: database down, stuck queue | Confirm 3 processes with 4 threads (L-13) | Staging load test (L-13) |
| Observability, backups, rollback | Yes. 15 tested alert rules, Sentry set up without customer data, lost payment jobs made up for (A4) | `test_observability_phase6d.py`, `test_database_settings.py`, `test_beat_schedule.py`. `test_outages.py`. Local restore, outage and rollback drills PASS on 2026-12-14 (`DEPLOYMENT.md`) | — | Scheduled backups and a production-size restore (L-08); staging drills (L-09, L-10); alert routing (L-11) |
| Accessibility | Yes | axe checks in the browser tests; Lighthouse accessibility 100 (A2) | — | Manual keyboard and screen-reader pass (L-14) |

The detailed per-feature rows are in [`IMPLEMENTATION_TRACKER.md`](IMPLEMENTATION_TRACKER.md).

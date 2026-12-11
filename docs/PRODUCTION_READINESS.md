# Production readiness: feature status

**Launch status: NO-GO.** The go/no-go list, with owners and dates, is in [`LAUNCH_GATE.md`](LAUNCH_GATE.md).

Updated in F4 on 2026-12-11. A feature is marked **tested** only if a test for it ran in F4, the same session that wrote this file. Test runs in F4:

- **Backend:** `pytest`, **952 tests: 951 passed, 1 skipped.**
  - Database: PostgreSQL 17.4 (local), settings `config.settings.ci`, with Celery tasks run eagerly.
  - Providers: the fake payment provider, the fake or mocked shipping provider, a mocked Cloudinary SDK, local private storage, Django's in-memory email backend, and a mock clamd socket. Nothing external was called.
  - The skipped test is the live Razorpay test-mode call, because no keys are set.
- **End-to-end:** Playwright, Chromium only, run through `scripts/e2e_stack.py`.
  - Stack: PostgreSQL 17.4 (`avn_nexora_e2e`, rebuilt for each run), eager Celery, Django development server (Windows), `next start`, and the e2e fake checkout.
  - First run: 15/15 passed. Second run, with DEBUG logging on: 14/15; the returns test timed out on a slow product page.
  - Re-run of `orders.spec.ts`: 6/6 passed.
  - Firefox, WebKit, tablet/phone and Lighthouse were **not** re-run in F4. They were last green in CI run 48731266246 (F3).
- **Frontend unit tests:** Vitest 100/100; lint and `tsc` clean.

Status words: **Implemented**; **Tested** (F4, as above); **Pending** (work not done); **Blocked** (needs credentials, infrastructure or an outside professional; the ID points to `LAUNCH_GATE.md`).

| Area | Implemented | Tested in F4: backend tests by app (passed) and e2e | Pending | Blocked |
| --- | --- | --- | --- | --- |
| Accounts, sign-in, email verification, password reset, staff MFA, RBAC, audit log, feature flags | Yes | accounts 33, audit 1, plus `common` (flags, RBAC). Permission matrix over all 277 API routes: 581 cases. E2E: sign-in setup, `security.spec.ts` | TOTP replay fix (L-15) | Production email for verification and reset mails (L-04) |
| Catalogue, search, compare, compatibility, product media | Yes | catalog 23, media_master 7, editorial 3. E2E: purchase journey | Product-page caching decision (L-20) | Production storage for media (L-05) |
| Inventory: reservations, warehouses, procurement | Yes | inventory 14, plus F1 integrity tests in `common` | — | — |
| Cart, wishlist, guest cart merge | Yes | cart 1, plus F2 and F3 tests in `common` and `orders`. E2E: purchase | — | — |
| Orders and order tracking | Yes | orders 86. E2E: orders journey (6/6) | — | — |
| Promotions and coupons | Yes | promotions 4. E2E: coupon at checkout | — | — |
| Checkout, GST calculation | Yes | checkout 3, tax 3. E2E: checkout computes shipping and GST (the CGST/SGST/IGST split is asserted only in backend tests) | — | GST rules reviewed by a chartered accountant (L-06) |
| Payments: Razorpay, verification, webhooks, reconciliation | Yes. Reconciliation and unpaid-order expiry are now scheduled (F4) | payments 14 + 1 skipped; integrations 24, including 5 Razorpay contract tests. E2E: fake checkout success, failure and retry. Fault drill: failed attempts visible in metrics | — | Live keys, live order (L-01) |
| Shipping: Shiprocket and Delhivery | Yes. Tracking polling is now scheduled (F4) | shipping 3; provider selection in integrations. **The HTTP clients are untested** | Pick one provider (L-22) | Accounts and a live test shipment (L-03, L-22) |
| GST invoices and credit notes | Yes | invoices 2, plus F1 constraints (credit note ≤ invoice). E2E: B2B order invoice; credit note after a partial refund | — | Invoice format reviewed by a chartered accountant (L-06) |
| Returns, refunds, warranty | Yes | returns 4, plus F1 refund race and constraints. E2E: return with a partial refund and credit note | Staff screens for approval and inspection (L-16) | Live refund (L-02) |
| Notifications (email templates, logs) | Yes | notifications 1, plus mail-outbox assertions in 7 other apps | — | Production SMTP (L-04) |
| Custom 3D print: upload, scan, analysis, preview, pricing, quotes | Yes | printing 16, pricing 8, quotations 2. E2E: custom-print journey (WebGL fallback path). Fault drill: n/a | Compose analysis worker cannot read files (L-12) | Real clamd check (L-23); production storage (L-05) |
| Personalised products | Yes | printing tests. E2E: personalised journey (staff steps via API) | Staff preview screen (L-16) | — |
| Manufacturing: printers, jobs, operator flow, spools, QC | Yes, manual connector only (no Bambu Lab network connector) | manufacturing 9 | — | — |
| B2B: organisations, pricing, RFQ, PO approvals | Yes | b2b 4. E2E: B2B journey (registration screen; the rest via API) | Staff and customer screens for RFQ and PO (L-16) | — |
| Support desk, service requests, knowledge base | Yes. Inbound-email secret fixed (F4) | support 3, plus `test_inbound_secret_setting`. E2E: support journey | Agent reply screen (L-16) | Mail-provider inbound routing (L-17) |
| CMS (Wagtail), SEO, sitemap, legal pages | Yes | cms 1, editorial 3. Public CMS routes in the permission matrix | — | Legal pages reviewed by a lawyer (L-06) |
| SMS | **No** (`NullSMSProvider`) | n/a | Decision (L-18) | — |
| Security controls | Yes | Permission matrix; dependency audits; image scan; log and data scan (`SECURITY.md`) | Open findings in `SECURITY.md` | Data-protection review (L-07) |
| Performance and reliability | Yes | `common` performance tests. Fault drills: database down, stuck queue | Gunicorn capacity decision (L-13) | Staging load test (L-13) |
| Observability, backups, rollback | Yes. `/metrics` now needs a token, plus queue and broker metrics (F4) | `test_observability_phase6d.py`, `test_database_settings.py`, `test_beat_schedule.py`. Local restore, fault and rollback drills PASS (`DEPLOYMENT.md`) | — | Scheduled backups and a production-size restore (L-08); staging drills (L-09, L-10); alert routing (L-11) |
| Accessibility | Yes | **Not re-run in F4.** axe checks passed in F3 CI | — | Manual keyboard and screen-reader pass (L-14) |

The detailed per-feature rows are in [`IMPLEMENTATION_TRACKER.md`](IMPLEMENTATION_TRACKER.md).

# Launch gate: go / no-go

**Status: NO-GO.** Written in F4, 2026-12-11.

The status changes to GO only when every **Required** item below is Done, *and* the project owner has personally checked three things:

1. one live order (L-01);
2. one live refund (L-02);
3. the restore evidence (L-08).

No automated check can substitute for those three.

**Owners and dates are proposals.** The repository names no people, so every owner below is a role. Each needs a real name, and each date needs agreeing, before this list can be used. Until a person is named, the **Project owner** is accountable for the item.

Item statuses:

- **Blocked:** waiting on credentials, infrastructure or an outside professional that this environment does not have.
- **Open:** work or a decision that can be done now.
- **Done:** completed, with evidence linked.

## Required before launch

| ID | Item | Why it is needed / evidence so far | Owner (role) | Proposed date | Status |
| --- | --- | --- | --- | --- | --- |
| L-01 | **Live-mode Razorpay order.** One real order paid with a real card or UPI in live mode, ending at Paid with an invoice. Run the skipped test-mode test first (`payments/tests/test_payments.py::test_razorpay_test_mode_order_creation`). | No keys in any environment. Fake-provider flows and the Razorpay contract tests pass (`INTEGRATIONS.md`) | Project owner (personally checks) | 2026-12-22 | Blocked: Razorpay test and live keys, webhook secret |
| L-02 | **Live refund.** Refund part of L-01 through the returns flow; check the money arrives and a credit note is issued. | Refunds are tested with the fake provider only | Project owner (personally checks) | 2026-12-22 | Blocked: L-01 |
| L-03 | **Live Shiprocket test shipment.** Create and track a real shipment for L-01; receive a status webhook. | Shiprocket's HTTP requests are untested | Operations lead | 2026-12-23 | Blocked: Shiprocket account, pickup address, webhook token |
| L-04 | **Production email.** SMTP configured; SPF, DKIM and DMARC set for the sending domain; order, invoice and password-reset mails received in a real inbox. | Tested with Django's in-memory backend only | Infrastructure lead | 2026-12-18 | Blocked: SMTP account, DNS access |
| L-05 | **Production storage.** Cloudinary configured for media and private 3D files, *or* persistent backed-up volumes; one upload survives a redeploy. | Default storage is local disk (`INTEGRATIONS.md`, Object storage) | Infrastructure lead | 2026-12-18 | Blocked: Cloudinary account or host volumes |
| L-06 | **GST and legal review by qualified professionals.** A chartered accountant reviews `SellerSettings`, tax rules, HSN/SAC codes, the invoice and credit-note PDFs, and e-invoicing applicability. A lawyer reviews the Terms, Privacy, Shipping, Returns and Warranty pages. | Engineering cannot sign this off | Project owner, with a CA and a lawyer | 2027-01-08 | Blocked: outside professionals |
| L-07 | **Data-protection review** under India's DPDP Act 2023: consent and notice, retention of orders, addresses and uploaded 3D files, processors (Razorpay, Shiprocket, Cloudinary, SMTP, Sentry), breach procedure, and handling access and erasure requests. | Not started | Project owner, with legal counsel | 2027-01-08 | Blocked: outside professionals |
| L-08 | **Backups and restore.** Scheduled production backups with an agreed RPO/RTO; one production-sized backup restored into a clean database with `scripts/ops/restore_drill.py`; the owner reads the report. | Local drill PASS on e2e data ([`f4_evidence/restore_drill_report.json`](f4_evidence/restore_drill_report.json)). No scheduled backups exist; the RPO 15 min / RTO 30 min in old docs is not implemented | Project owner (personally reviews), with the infrastructure lead | 2026-12-29 | Blocked: production or staging database server |
| L-09 | **Staging fault drills**, with alerts reaching a person: database down, payment failure, stuck queue. | Local drills PASS ([`f4_evidence/fault_drill_report.json`](f4_evidence/fault_drill_report.json)); no staging environment | Infrastructure lead | 2026-12-29 | Blocked: staging environment |
| L-10 | **Deployment rollback rehearsal on staging**: previous images and frontend build, reversing migrations (procedure in `DEPLOYMENT.md`). | Schema rollback PASS locally ([`f4_evidence/rollback_rehearsal.md`](f4_evidence/rollback_rehearsal.md)) | Infrastructure lead | 2026-12-29 | Blocked: staging environment |
| L-11 | **Monitoring that reaches someone**: set `METRICS_TOKEN`, a Prometheus scrape (`infrastructure/observability/prometheus.yml`), Alertmanager routing to an on-call person, and a Sentry DSN. | Alert rules pass `promtool`; there is no routing and no DSN | Infrastructure lead | 2026-12-22 | Blocked: monitoring host, Sentry account |
| L-12 | **Custom-print analysis and uploads work in the real deployment** (`DEPLOYMENT.md` D-F4-11, D-F4-12): the analysis worker can read uploaded files, and uploads persist. | Found by reading compose; not run | Engineering lead | 2026-12-18 | Open: design decision, then a staging check |
| L-13 | **Production gunicorn capacity**: 3 single-threaded workers today. Choose threads or workers, then load-test staging (`scripts/load`, `scripts/loadtest_k6.js`). | F3 load figures are from a Windows development server only | Engineering lead | 2026-12-29 | Open (decision); load test blocked on staging |
| L-14 | **Manual keyboard and screen-reader pass** (NVDA with Firefox and VoiceOver with Safari) over sign-up, search, product, cart, checkout, order tracking, returns and custom-print upload. | Automated axe checks pass (F3). A manual pass has not been done | QA lead | 2027-01-05 | Open |
| L-15 | **TOTP replay** (F3 defect 11, Medium): a code can be reused for about 90 s. Needs a migration storing the last used step. | Not fixed | Engineering lead | 2026-12-18 | Open |
| L-16 | **Staff screens missing** (F3 section 5): approving and inspecting returns, personalised-order previews, B2B RFQ/quote/PO approval, support replies and notes. Today staff would need Django admin or the API for these. | Backend tested; no UI | Product owner | Decide by 2026-12-18 | Open: decide whether admin-only is acceptable for launch |
| L-17 | **Inbound support email**: mail-provider routing and `SUPPORT_INBOUND_WEBHOOK_SECRET` (the setting was fixed in F4). | API tested | Support lead | 2026-12-22 | Blocked: mail-provider account |

## Decisions (not blocking by themselves)

| ID | Decision | Owner (role) | Proposed date | Status |
| --- | --- | --- | --- | --- |
| L-18 | SMS: needed for launch? It is not implemented (`NullSMSProvider`); in India, SMS also needs DLT registration. | Product owner | 2026-12-18 | Open |
| L-19 | `backend/db_manual_test.sqlite3` is tracked in git (test data only: 1 `example.com` user, 3 orders). Remove it from git? | Project owner | 2026-12-18 | Open: needs approval to delete |
| L-20 | Keep `experimental.inlineCss`? Cache product pages briefly (ISR)? (F3 decisions 1 and 5) | Engineering lead | 2026-12-18 | Open |
| L-21 | Should the OpenAPI schema and Swagger UI (`/api/schema/`, `/api/docs/`) be public in production? They list every route but no data. | Engineering lead | 2026-12-18 | Open |
| L-22 | Shiprocket and Delhivery: pick one for launch, and verify its HTTP client against the provider's sandbox. | Operations lead | 2026-12-22 | Blocked: provider account |
| L-23 | Check the real ClamAV container detects EICAR end-to-end (`docker compose up clamav analysis_worker`). | Infrastructure lead | 2026-12-22 | Open (after L-12) |

## Done in F4 (evidence)

| Item | Evidence |
| --- | --- |
| Local backup → clean restore → smoke checks | [`f4_evidence/restore_drill_report.json`](f4_evidence/restore_drill_report.json): PASS, 2026-12-11 |
| Local fault drills (database down, payment failure, stuck queue) | [`f4_evidence/fault_drill_report.json`](f4_evidence/fault_drill_report.json): PASS after fixes |
| Schema rollback of every app | [`f4_evidence/rollback_rehearsal.md`](f4_evidence/rollback_rehearsal.md) |
| Security pass: dependency audits, image scan, permission matrix over every API route, log and data scan | [`SECURITY.md`](SECURITY.md) |

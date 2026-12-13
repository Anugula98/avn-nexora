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
| L-01 | **Live-mode Razorpay order.** One real order paid with a real card or UPI in live mode, ending at Paid with an invoice. Before that: one test-mode order paid through the hosted checkout on staging. | Test-mode keys work: 4/4 sandbox tests passed on 2026-12-11 (order created and read back, wrong secret refused, unknown payment reported). No live keys; no payment has been captured through the hosted checkout | Project owner (personally checks) | 2026-12-22 | Blocked: live keys; a staging URL Razorpay can send webhooks to |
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
| L-19 | `backend/db_manual_test.sqlite3` tracked in git | Project owner | 2026-12-11 | **Done**: removed on the owner's instruction; SQLite no longer used anywhere |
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

## Added after F4 review (2026-12-11)

| ID | Item | Owner (role) | Proposed date | Status |
| --- | --- | --- | --- | --- |
| L-24 | **Regenerate the Razorpay test-mode key secret.** The test key ID and secret were committed in `backend/config/settings/manual_test.py` and `docs/LOCAL_DEPLOYMENT.md`; they are removed from the files but remain in git history. Regenerate them in the Razorpay dashboard (Test Mode → API Keys), update `.env`, and give the webhook its own secret instead of reusing the key secret. Never commit live keys. | Project owner | 2026-12-12 | Open |
| L-25 | **Staging on Render + Neon.** _Deployed 2026-12-11; first checks in `STAGING_RENDER.md`._ Create the Neon project and the Render Blueprint (`render.yaml`), fill in the environment group, deploy, and confirm `/readyz`, the worker and beat (`docs/STAGING_RENDER.md`). Unblocks L-01, L-02, L-08 and the drills on staging. | Project owner (accounts); engineering (deploy) | 2026-12-15 | Open: config written and checked locally; needs the Render and Neon accounts |
| L-26 | **ClamAV for production.** Production settings now refuse to start without `CLAMAV_ENABLED` (system check `avn.E001`; before, uploads were silently treated as clean). Run clamd as a Render private service and set `CLAMAV_HOST`. | Engineering | 2026-12-22 | Open |
| L-27 | **Mail provider** for production (SMTP). Staging logs mails instead. | Project owner | 2026-12-22 | Open: provider being chosen |
| L-28 | **Transactional emails are never sent** (defect 36). | Engineering | 2026-12-11 | **Fixed in code** (tests); confirm on staging that mails appear in the log, and with real SMTP before launch (L-27) |
| L-29 | **Refund status tracking** (defect 37). | Engineering + finance | 2026-12-11 | **Fixed in code** (tests). Still open: subscribe the Razorpay webhook to `refund.processed` and `refund.failed`; decide the order status after a partial refund (business decision) |
| L-30 | **No background worker on staging** (found 2026-12-12). Order AVN-20261211-03F9F92E was paid but no invoice or email followed: Celery jobs queue in Redis and nothing runs them. Add the `avn-staging-worker` service (see `render.yaml`); production needs one too. Blocks invoices, emails, webhook processing, reconciliation. | Project owner | Before launch | Open: owner deferred |
| L-31 | **Storefront calls the API cross-site** (found 2026-12-12). The build uses `NEXT_PUBLIC_API_URL` = backend address, so login cookies are cross-site (Safari/Firefox/incognito cannot sign in) and admin and shop share one login. Set it to the storefront's own `/api/v1` and rebuild. | Project owner | Before launch | Fixed on staging 2026-12-13: shop rebuilt with its own address; customer login persists across pages and is separate from the admin login (Chromium). Safari/Firefox not yet tried; production needs the same setting |
| L-32 | **Free-plan sleep**: the API took 56–90 s to answer after idling; Razorpay webhooks can time out. Use a paid instance for the API. | Project owner | Before launch | Open |
| L-33 | **GST on shipping**: ₹99 shipping is charged without GST; delivery billed with goods is usually taxed at the goods' rate. | Finance / accountant | Before launch | Open: needs a tax decision |
| L-34 | **Staff work in Django admin** (owner decision 2026-12-12). Admin had no ship / deliver / approve-return / refund steps, but let staff type order and return statuses and edit or CSV-import payment records. | Engineering | 2026-12-12 | **Fixed in code** (tests): admin actions call the services; those records are locked |
| L-35 | **Refund without invoice gets no credit note**: if an order has no invoice (e.g. worker down), a refund is issued with no credit note and no warning. | Engineering + finance | Before launch | Open |
| L-36 | **A retried refund could pay twice** (found 2026-12-13). If Razorpay's answer was lost, the app saved nothing and a retry made a second refund. | Engineering | 2026-12-13 | **Fixed in code** (tests): refunds carry Razorpay's `X-Refund-Idempotency` key. Not yet run against Razorpay itself |
| L-37 | **Razorpay webhooks never reached staging** (found 2026-12-13). The test-mode webhook pointed to `https://onrender.com`; the owner corrected the URL at 14:41. A INR 100 test refund then produced accepted `refund.created` and `refund.processed` events at 14:47. | Project owner | Before launch | Delivery verified on staging (Razorpay test mode). Processing the events still needs the worker (L-30); live mode needs its own webhook and secret |
| L-38 | **Cancelling a paid order did not refund it** (found 2026-12-13). Cancelling now refunds the payment in full and credits the invoice if there is one. If the refund cannot be sent the order is still cancelled, a `refund_due` row appears under Reconciliation mismatches, and finance retries from Django admin: Orders, filter *refund due*, action *Refund cancelled order*. Also fixed: a payment arriving after cancellation is refunded; the expiry job no longer cancels an order paid meanwhile; cancelling through the staff API restores stock. Orders cancelled before this fix are not refunded automatically: use the filter. | Engineering + finance | Before launch | Fixed in `39b25ec` with tests. Verified on staging 2026-12-13 (Razorpay test mode): AVN-20261213-4D6E33A3 cancelled by the customer, one INR 805.82 refund accepted by Razorpay, stock back to 8, `refund.created` and `refund.processed` received. Not exercised on staging: failed refund and retry, credit note (no invoice without the worker, L-30) |
| L-39 | **Refund form looked like it failed after it had worked** (staging, 2026-12-13). A second submit said "select a single return" because the refunded return had left the filtered list. It now says the return is already refunded, and the button blocks a second submit. | Engineering | Before launch | Fixed in `f3cabbf` with tests; button script checked in a browser against a local stand-in page (three clicks, one request) |
| L-40 | **Cancelling a custom-print order did not stop its print job** (found 2026-12-13). Jobs not started are now cancelled with the order. Jobs already printing or made are left for staff: Django admin, Print jobs, filter *order cancelled*, action *Stop print job*. Assigning, starting, reprinting and packing are refused for a cancelled order. | Engineering | Before launch | Fixed in code with tests (PostgreSQL); migration `manufacturing.0009` (no SQL); deployed to staging 2026-12-13 (`526f14e`), new admin filter and action seen there; cancelling a real print order not exercised on staging |
| L-41 | **A late payment webhook could undo a refund's status** (found 2026-12-13). If `payment.captured` was processed after a refund, the payment went back to *captured* and a cancelled order got a false `refund_due` flag. No second refund was possible. Staging already has such an event queued for AVN-20261213-4D6E33A3, waiting for the worker (L-30). | Engineering | Before the worker starts | Fixed in `71791a1` with tests (PostgreSQL, fake provider); not yet exercised on staging (needs the worker) |
| L-42 | **Any staff account could make itself a superuser** (found 2026-12-13). The CSV/Excel import and export pages of all 127 admin models (`common/admin_mixins.py`) only checked that the user was staff. Export now needs *view*, import needs *add* and *change*, and importing users is for superusers only. Also fixed: bulk actions (prices, stock, tax, activate/deactivate) needed only *view*; staff who can edit users could grant themselves superuser or take over a superuser account; the user export contained two-factor secrets. Not covered: merging product tags (`django-taggit`) is still open to any staff. | Engineering | **Blocks launch** | Fixed with tests (PostgreSQL); deployed to staging 2026-12-13 (`526f14e`), checked there as a superuser only, not with a limited staff login. Owner reviewed staging staff 2026-12-13: two accounts, both superusers, both kept |
| L-43 | **A payment webhook could be lost** (found 2026-12-13). The event is stored before it is processed. If that first delivery then failed (e.g. Redis down), Razorpay's resend was ignored as a duplicate and the order stayed unpaid. A resend now processes a stored, unprocessed event. | Engineering | Before launch | Fixed in code with tests (PostgreSQL, fake provider, both transaction modes); not deployed |
| L-44 | **Gaps in invoice and credit note numbers** (found 2026-12-13). The number was saved before the document, so a failed invoice, a refused credit note or two workers invoicing one order used up a number. Number and document now commit together. | Engineering | Before launch | Fixed in code with tests (PostgreSQL); not deployed. Finance: check issued numbers for existing gaps |
| L-45 | **Django 6.1.4 is deployed, not 5.2.20** (found 2026-12-13). Commit `9f130ea` says 5.2.20 but pins 6.1.4, so CI and Render install 6.1.4 while the local virtualenv has 5.2.20. The suite passes on 6.1.4. | Project owner | Before launch | Open: confirm 6.1.4, then update the local virtualenv and the documents that say Django 5 |
| L-46 | **Financial year uses UTC** (found 2026-12-13). `get_financial_year` reads the UTC date, so an invoice issued between 00:00 and 05:30 IST on 1 April gets the previous year's number. | Engineering | Before 2027-04-01 | Open: proposed for session A1 (invoice numbering) |

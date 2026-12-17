> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# F4 report: documentation, operations evidence, security pass, launch gate

Session date: 2026-12-11.

Environment:

- Windows 11, PostgreSQL 17.4 (local), Docker Desktop.
- Redis 7 in Docker, used for the queue drill only.
- Python 3.14 venv for tests; the images use 3.12.
- Node 22.

Nothing was committed or pushed.

**Launch status: NO-GO** ([`LAUNCH_GATE.md`](LAUNCH_GATE.md)).

## 1. Summary

- **Documents:**
  - The repository root now holds only `README.md` among documents. 17 root files and 15 overlapping `docs/` files were moved, not deleted, to [`archive/2026-12-11/`](../2026-12-11/README.md), with a dated note mapping each to its replacement.
  - `docs/README.md` names the authoritative document for each topic. Domain documents not checked in F4 are labelled as such.
- **Documents rewritten from verified facts:** `DEPLOYMENT.md`, `SECURITY.md`, `PRODUCTION_READINESS.md`, `TESTING.md` (F4 section), `IMPLEMENTATION_TRACKER.md` (F4 status block and corrected rows), and `cloudinary_configuration.md`.
- **New documents:** `INTEGRATIONS.md` and `LAUNCH_GATE.md`.
- **Generated documents:**
  - `API_DOCUMENTATION.md` is now generated from the URL resolver by `backend/scripts/generate_api_docs.py`, with a `--check` mode. Before F4 it covered phases 0–2 only.
  - `DATABASE_ERD.md` was checked with its generator (`--check`: up to date; 155 models, 24 apps).
- **Operations evidence (local):**
  - Backup and clean restore with smoke checks: PASS.
  - Fault drills (database down, payment failure, stuck queue): PASS after fixes.
  - Schema rollback of all 24 apps: PASS.
  - Staging drills and a deployment rollback rehearsal are externally blocked; they have owners and dates in the launch gate.
- **Security pass:**
  - `pip-audit` and `npm audit` clean.
  - Trivy image scan: frontend 35 → 0; backend: the one fixable finding was fixed, and 89 have no Debian fix yet.
  - Permission matrix over every API route: 581 cases.
  - Log and data scan: 0 findings.
- **Defects:** 27 found. 15 fixed; 11 open, with a launch-gate item or recorded in `SECURITY.md`; 1 informational (section 3).

## 2. Files changed

**New**

| File | Purpose |
| --- | --- |
| `scripts/ops/restore_drill.py` | Dump, restore into a new database, compare row counts, `migrate --check`, smoke checks, JSON report |
| `scripts/ops/fault_drill.py` | Database down, payment failure, stuck queue and broker down; checks each is detected and reported |
| `scripts/ops/secret_scan.py` | Searches logs and every text/JSON database column for known secrets, card numbers (Luhn), CVVs and credentials |
| `backend/scripts/generate_api_docs.py` | Generates `docs/API_DOCUMENTATION.md`; `--check` reports drift |
| `backend/common/tests/test_permission_matrix.py` | Anonymous and customer access to every API route |
| `backend/common/tests/test_database_settings.py` | Connect timeout; `/readyz` answers 503 under `ATOMIC_REQUESTS` |
| `backend/common/tests/test_beat_schedule.py` | Required periodic jobs are scheduled; scheduled tasks exist |
| `backend/payments/tests/test_initiate_access.py` | Starting a payment needs access to the order |
| `backend/support/tests/test_inbound_secret_setting.py` | The inbound-email secret is read from the environment |
| `backend/integrations/tests/test_razorpay_contract.py` | Razorpay signatures and requests against a fake HTTP layer |
| `backend/.dockerignore`, `frontend/.dockerignore` | Keep local data and secrets out of images |
| `infrastructure/observability/prometheus.yml` | Staging scrape configuration with a bearer token, and rule loading |
| `docs/INTEGRATIONS.md`, `docs/LAUNCH_GATE.md`, `docs/README.md`, `docs/F4_REPORT.md`, `docs/archive/2026-12-11/README.md` | Documentation |
| `docs/f4_evidence/` | Restore, fault, rollback, secret-scan and image-scan evidence |

**Modified**

| File | Change |
| --- | --- |
| `backend/common/metrics.py` | Token authentication; broker reachability and queue depth; failed payment attempts |
| `backend/common/views.py` | Probes run outside the request transaction |
| `backend/config/settings/base.py` | `database_config()` with `connect_timeout`; `METRICS_TOKEN`; `SUPPORT_INBOUND_WEBHOOK_SECRET`; 4 periodic jobs added |
| `backend/config/settings/ci.py`, `e2e.py` | `connect_timeout` |
| `backend/payments/views.py` | Ownership check for every provider |
| `backend/common/tests/test_observability_phase6d.py` | Existing test now sends the token (all its assertions kept); 7 new tests |
| `backend/common/tests/test_performance_reliability_phase6c.py` | The timeout test now sends the order token (see defect 6) |
| `backend/Dockerfile` | `apt-get upgrade`; upgrade `setuptools` |
| `frontend/Dockerfile` | `npm ci`; npm removed from the runtime image; runs as `node` |
| `docker-compose.staging.yml` | Mounts the Prometheus config and the token file |
| `infrastructure/observability/prometheus-alerts.yml` | Payment alert on failed attempts; broker and queue alerts |
| `.env.example` | `METRICS_TOKEN`, `DB_CONNECT_TIMEOUT`, `SENTRY_DSN`, `SUPPORT_INBOUND_WEBHOOK_SECRET` |
| `.gitignore` | `backups/`, `secrets/` |
| `backend/verify_providers.py`, `README.md`, `docs/ui_ux_audit.md`, `docs/ui_ux_implementation_tracker.md` | Links to moved documents |
| `docs/DEPLOYMENT.md`, `SECURITY.md`, `PRODUCTION_READINESS.md`, `TESTING.md`, `IMPLEMENTATION_TRACKER.md`, `API_DOCUMENTATION.md`, `cloudinary_configuration.md` | See section 1 |
| `docs/F3_REPORT.md` | The CI-green update from the end of F3 (still uncommitted at the start of F4) |

**Moved:** 32 documents, with `git mv`, to `docs/archive/2026-12-11/`.

**Migrations:** none added; none edited.

## 3. Defects

"Fixed (test)" means a test was written first, failed, and passes after the fix.

| # | Defect | Severity | Status |
| --- | --- | --- | --- |
| 1 | No database connect timeout. With PostgreSQL unreachable, one `/readyz` took **4 min 23 s**, so every worker would block | High (availability) | Fixed (test). 503 in 10.2 s |
| 2 | Four documented periodic jobs were never scheduled: unpaid-order expiry (stock and coupons stayed held), payment reconciliation (a lost webhook left a charged customer's order unpaid), shipment tracking and quote expiry | High | Fixed (test) |
| 3 | In compose, the analysis worker cannot read uploaded files in either storage mode (no internet for Cloudinary; no shared volume for local storage) | High | **Open** (found by reading the code; L-12) |
| 4 | `/metrics` was public through Nginx (orders, payment failures, support figures) | Medium (security) | Fixed (test) |
| 5 | `/readyz` raised instead of answering 503 when the database was down under `ATOMIC_REQUESTS`. This affects the CI and e2e settings; production does not set it | Medium | Fixed (test) |
| 6 | Starting a payment checked ownership only with `REQUIRE_RAZORPAY` set (production sets it; staging with the fake provider does not) | Low (prod) / Medium (staging) | Fixed (test). The timeout test in `test_performance_reliability_phase6c.py` posted `{}` and would now get 404. It tests the timeout path, so it now sends the order token; its assertions are unchanged |
| 7 | A failed payment that was later retried successfully never appeared in the metrics or the alert | Medium | Fixed (test). New metric; alert moved to it |
| 8 | A stopped worker or unreachable broker was invisible: no queue-depth or broker metric | Medium | Fixed (test) |
| 9 | `SUPPORT_INBOUND_WEBHOOK_SECRET` was never read, so inbound email was always refused | Medium (functional) | Fixed (test) |
| 10 | Staging Prometheus used the image's default config: it scraped nothing and loaded no alerts | Medium | Fixed (`promtool check config` only; not run) |
| 11 | The frontend container ran as root | Medium (security) | Fixed (checked with `docker run … id`) |
| 12 | The frontend image had 35 HIGH/CRITICAL vulnerabilities, all in the bundled npm | Medium | Fixed (rescan: 0) |
| 13 | No `.dockerignore`. Local builds put the venv, a SQLite database, `media/`, `private_storage/` and caches into the backend image | Medium | Fixed (rebuilt image inspected) |
| 14 | Compose backend has no volume for `media/` and `private_storage/` | Medium | **Open** (L-12) |
| 15 | No scheduled backups; the RPO 15 min / RTO 30 min in the docs is not implemented | Medium | **Open** (L-08) |
| 16 | `setuptools` CVE-2025-47273 in the backend image | Low | Fixed (84.2.1 installed) |
| 17 | 89 HIGH and 1 CRITICAL OS-package vulnerabilities in the backend image with no Debian fix (mostly kernel headers pulled in by `build-essential`) | Low | **Open** (a multi-stage build would remove most) |
| 18 | `backend/db_manual_test.sqlite3` is tracked in git (test data only) | Low | **Open**: needs approval to remove (L-19) |
| 19 | Backend installs from version ranges with no lock file; the compiler ships in the image | Low | **Open** |
| 20 | `scripts/restore.ps1` restores into the existing database (fails or duplicates unless it is empty) | Low | **Open**; documented, with `restore_drill.py` as the alternative |
| 21 | `API_DOCUMENTATION.md` covered phases 0–2 only (about a third of the API) | Low (docs) | Fixed (generated, `--check`) |
| 22 | The order lookup token is compared with `==` | Low | **Open** (cannot be reproduced with a test; see SECURITY S-F4-13) |
| 23 | Razorpay webhook checks fall back to the key secret when the webhook secret is empty | Low | **Open** (set the secret; L-01) |
| 24 | The old permission tests, deleted on 2026-12-07 before F1, could never have run (wrong user model, missing `UserProfile`) | Info | Replaced by the permission matrix |
| 25 | E2E: the returns journey timed out once waiting for a product page (still "Loading…" after 10 s) during the run with DEBUG logging on | Low (test stability) | **Open**: not reproduced (re-run 6/6). Same symptom family as F3 defect 24 |
| 26 | Shiprocket and Delhivery HTTP clients have no tests of the requests they send | Medium (test gap) | **Open** (needs provider sandboxes; L-22) |
| 27 | Docs claimed unpaid-order expiry and reconciliation were "Tested: Yes" while production never ran them | Low (docs) | Fixed (tracker rows corrected) |

## 4. Test counts

| Suite | Result | Database and providers | Skips and notes |
| --- | --- | --- | --- |
| Backend pytest (all) | **952 tests: 951 passed, 1 skipped, 0 failed** (259 s) | PostgreSQL 17.4, `config.settings.ci`, eager Celery, fake or mocked providers, in-memory email | Skipped: `test_razorpay_test_mode_order_creation`, because Razorpay test-mode keys are not configured. F3 ended at 344; F4 added 608 |
| Of which: permission matrix | 581 passed (362 anonymous, 217 customer-on-staff, 2 checks of the matrix itself) | as above | |
| Re-run after a typing fix in two new test files | 588 passed (`test_beat_schedule.py`, `test_permission_matrix.py`) | as above | The full run above came before this change, which touched type annotations only |
| Frontend Vitest | 100/100 | jsdom | No frontend source changed in F4 |
| Frontend lint, `tsc` | clean | | |
| Backend ruff; mypy (CI scope); `makemigrations --check`; ERD `--check`; API docs `--check`; `check --deploy` (production settings) | all clean | | mypy over the whole backend (not CI scope) reports 22 errors in 11 files, all predating F4 and outside the CI scope |
| Playwright, Chromium, run 1 | 15/15 | e2e stack: PostgreSQL 17.4, eager Celery, Django development server, `next start`, e2e fake checkout | |
| Playwright, Chromium, run 2 (DEBUG logging, for the log scan) | 14/15 | same | Defect 25 |
| Playwright, `orders.spec.ts` re-run | 6/6 | same | |
| Playwright: Firefox, WebKit, tablet/phone, Lighthouse | **not run in F4** | | Last green: CI run 48731266246 (F3) |
| `promtool check rules` / `check config` | pass (6 rules) | prom/prometheus v3.1.0 / v2.54.1 | |

## 5. Operations evidence

See [`DEPLOYMENT.md`](DEPLOYMENT.md#backups-restore-and-rollback) and [`f4_evidence/`](../../f4_evidence).

- **Restore** (2026-12-11 07:13 UTC):
  - `avn_nexora_e2e` dumped (994,652 bytes) and restored into a new database.
  - 210 tables, 2,000 rows, 0 mismatches.
  - Smoke checks all passed, including a customer sign-in.
- **Fault drills** (07:43 UTC):
  - Database down: `/healthz` 200; `/readyz` 503 in 10.2 s.
  - Payment failure: `avn_payment_failed_attempts_total 1`, while the old metric showed 0.
  - Stuck queue: 5 tasks with no worker gave `avn_celery_queue_depth{queue="celery"} 5`.
  - Broker down: `avn_celery_broker_up 0`, with `/metrics` still answering in 2.9 s.
- **Rollback:** the latest migration of each of 24 apps was reversed and re-applied, then `migrate --check` passed.

## 6. Not verified

- The `docker compose` stack was never started, so defects 3 and 14 come from reading the configuration. The Prometheus config was checked only with `promtool`.
- Images were built locally with Docker Desktop. The CI `docker-build` job has not run the F4 Dockerfile changes, and **CI has not run on any F4 change** (needs a push).
- No live third-party call (Razorpay, Shiprocket, Delhivery, Cloudinary, SMTP, clamd). All are externally blocked; see [`INTEGRATIONS.md`](INTEGRATIONS.md).
- Firefox, WebKit, tablet/phone, Lighthouse and load tests were not re-run in F4.
- The restore drill used e2e data (2,000 rows), not a production-sized database.
- The `scripts/ops/*.py` tools have no unit tests of their own. The secret scanner was checked against a planted sample: all 7 kinds found, and 0 false positives on order numbers and timestamps.
- **Owners and dates in `LAUNCH_GATE.md` are proposals.** The repository names no people, so every owner is a role.

## 7. Left behind in this environment

Nothing was deleted. These were created in F4 and can be removed on request:

- The local database `avn_nexora_restore_drill`.
- `backups/` (git-ignored): the dump, drill reports, e2e logs and JUnit XML.
- Docker images `avn-backend:f4`, `avn-backend:f4b`, `avn-frontend:f4`, `avn-frontend:f4b`, `aquasec/trivy:0.58.1`, `prom/prometheus:v3.1.0` and `prom/prometheus:v2.54.1`.
- The Docker volume `trivy-cache`.

The temporary Redis container was already removed. Docker Desktop is still running.

## 8. After the review (2026-12-11)

On the owner's instruction:

- **SQLite removed.** `backend/db_manual_test.sqlite3` deleted from git and disk; `*.sqlite3`
  git-ignored. `config/settings/test.py` (the `pytest` default) and `manual_test.py` now use
  PostgreSQL. Full suite under the default settings: **955 tests, 951 passed, 4 skipped** (the
  opt-in sandbox tests), PostgreSQL 17.4.
- **Razorpay test keys.** `.env` already held the keys the owner supplied (unchanged; git-ignored).
  They were also **committed** as defaults in `manual_test.py` and in the archived
  `LOCAL_DEPLOYMENT.md` (defect 28, Medium): removed from both files, still in git history, to be
  regenerated (L-24).
- **Defect 29 (Low, test):** the Razorpay sandbox test could never run, because the test and CI
  settings remove `RAZORPAY_*` from the environment before the skip condition reads it. It now
  uses `RAZORPAY_SANDBOX_KEY_ID`/`SECRET`. With them set: **4/4 sandbox tests passed** against
  api.razorpay.com in test mode (order created and read back, wrong secret 401, unknown payment
  reported). Capture, webhooks and refunds through the hosted checkout remain untested (L-01, L-02).

## 9. Staging target: Render + Neon (2026-12-11)

Owner chose Render (staging host) and Neon (database). Written and checked locally; **not
deployed** (needs the accounts). Runbook: `docs/STAGING_RENDER.md`.

- New `render.yaml` Blueprint: storefront, API (migrations as pre-deploy step on Neon's direct
  URL), one Celery worker with beat, Key Value broker; Singapore region.
- Settings (test-first, `common/tests/test_hosting_settings.py`, 10 tests that failed before):
  Neon pooler disables server-side cursors; `DB_CONN_MAX_AGE`; Render host name allowed
  automatically; `EMAIL_BACKEND` overridable for staging.
- **Defect 30 (Medium):** with `CLAMAV_ENABLED` unset (the default), every upload except the EICAR
  test file was treated as clean, silently, including under production settings. New system check:
  error `avn.E001` under production settings unless ClamAV is on; explicit staging opt-out
  `ALLOW_UNSCANNED_UPLOADS` gives warning `avn.W001`. CI's deploy check now sets `CLAMAV_ENABLED`.
- **Defect 31 (Medium, deploy):** the frontend Dockerfile did not pass `INTERNAL_API_URL` to the
  build, but Next writes the `/api/v1` rewrites into the build. On any host that builds the image
  itself (Render), the storefront would have had no API proxy. Fixed; image built and the rewrites
  checked in `routes-manifest.json`.
- Backend suite: 961 passed, 4 skipped (opt-in sandbox), PostgreSQL 17.4. ruff, mypy (CI scope),
  `makemigrations --check` clean.

## 10. First checks on Render staging (2026-12-11)

Read-only checks against the deployed staging (details: `docs/STAGING_RENDER.md`). API health,
readiness (Neon reachable), HTTPS, API headers, proxy, robots and sitemap pass.

- **Defect 32 (Medium, security):** `/auth/login/` accepted a POST with no CSRF token (DRF checks
  CSRF only for signed-in requests): login CSRF. Test `accounts/tests/test_login_csrf.py` failed,
  then passed after `LoginView` enforced the check. All callers (storefront, e2e helpers, restore
  drill) already send the token. Other anonymous POSTs (register, password reset) are not changed.
- **Defect 33 (Medium, security):** storefront pages on Render had no HSTS, `X-Frame-Options` or
  `nosniff` (nginx adds them in compose, Render has no nginx), so checkout could be framed.
  `next.config.ts` now sets them and drops `X-Powered-By`; Vitest test failed, then passed.
- **Defect 34 (Low):** unknown product URLs return 200, not 404. Open.
- **After the redeploy:** both fixes confirmed live on staging (headers present; login refuses a
  missing token or a foreign origin, accepts the storefront origin). All earlier checks pass.
  Order and refund on staging are for the owner to run (walkthrough in `STAGING_RENDER.md`);
  refunds need a returnable product type, and staging has filament only.

## 11. Local end-to-end run with real Razorpay test mode (2026-12-11)

First run of the storefront against Razorpay's real checkout (all automated e2e tests use a fake
provider). Database: PostgreSQL 17.4, seeded e2e demo data (`avn_nexora_e2e`). Provider: Razorpay
**test mode** (project test keys). Courier: fake provider + signed courier webhook. Mail: console.
Driven by Claude in the browser pane (customer) and over the API (demo staff users).

| Step | Result |
| --- | --- |
| Sign in, add accessory (₹1,899) to cart, checkout | Pass. Intra-state GST 9% + 9% (₹170.91 each), shipping ₹99, total ₹2,339.82 |
| Razorpay checkout opens with the right amount, test-mode badge | Pass |
| First attempt (netbanking) fails | Pass: order stays unpaid, customer can retry |
| Pay with Razorpay test card (OTP page) | Pass: "Payment confirmed"; order **Paid**; Razorpay reports the payment `captured`, 233,982 paise; invoice `AVN-INV/2026-27/000001` ₹2,339.82 |
| Ship and deliver (staff API + courier webhook) | Pass |
| Customer requests a return in the storefront | Pass (return #1) |
| Staff approves; finance inspects with **full** refund | **Fail**: HTTP 500 (defect 35); Razorpay refused with "invalid request sent" |
| Finance inspects with a ₹500 partial refund | Pass: refund created at Razorpay (`pending`, normal in test mode), credit note `AVN-CN/2026-27/000001` ₹500, payment partially refunded, return and order refunded |
| Order / payment / refund emails | **Fail**: none sent (defect 36) |

- **Defect 35 (Medium):** a refund Razorpay refuses escaped as an HTTP 500 with no message, and
  Razorpay's reason was lost. Test `returns/tests/test_refund_provider_error.py` failed, then
  passed: `issue_refund` now raises a validation error with the provider's reason (staff see a
  400 with it), records nothing, and also handles Razorpay being unreachable. Confirmed live: the
  same call now returns 400 "Payment provider refused the refund: invalid request sent".
- **Why the full refund was refused (not a code defect, unconfirmed):** a ₹1 refund on the same
  payment was accepted (probe made directly, not through the app, so it is unrecorded in the app),
  and over-refunds get a clear message, so the request format and keys are right. Most likely the
  Razorpay test account's balance is lower than the amount, since the payment had not settled.
  Check Razorpay dashboard (test mode) → balance and the refund attempts; retry after settlement.
- **Defect 36 (High for launch):** no transactional email is ever sent. `notifications` has
  templates for order placed, paid, shipped, delivered, return approved, refund issued and invoice
  ready, but nothing calls `dispatch_notification` or `send_notification_task`. Open (new launch
  gate item L-28).
- **Defect 37 (Medium):** refunds are stored as `processed` as soon as Razorpay accepts them, but
  Razorpay reported `pending`; `refund.processed` / `refund.failed` webhooks are not handled
  (`process_payment_event` handles only `payment.captured` and `payment.failed`). A refund that
  later fails at Razorpay would still show as processed. Open.
- **Observation (Low):** after a partial refund the order status becomes **Refunded**, though
  most of the amount was kept. Needs a business decision (e.g. "partially refunded").
- Not covered locally: webhooks (Razorpay cannot reach localhost); the 30-minute expiry of an
  unpaid order (covered by unit tests only).

## 12. Customer emails wired (defect 36 / L-28, 2026-12-11)

Tests first (`notifications/tests/test_order_emails.py`, 7 tests; the 4 that check emails are
sent failed before the change). Database PostgreSQL 17.4; mail: Django's test outbox.

| Event | Sent from | Email |
| --- | --- | --- |
| Payment captured (order → paid) | `orders.services.transition` | Payment confirmed, with total |
| Invoice issued (first time only) | `invoices.services.issue_invoice_for_order` | Invoice ready, with invoice number |
| Order shipped | `transition` | Shipped, with the AWB (or "to follow") |
| Order delivered | `transition` | Delivered |
| Return approved | `returns.services.approve_return_request` | Return approved, with return AWB |
| Refund issued | `payments.services.issue_refund` | Refund issued, with amount |

- Emails are queued only after the transaction commits (a rolled-back change sends nothing),
  a repeated payment confirmation sends nothing, orders without an email address send nothing,
  and a mail failure never undoes the order change (it is logged in `NotificationLog`). The Celery
  task now retries a failed send 3 times with back-off; before, it gave up at once.
- **Deliberately not sent:** "order placed" (unpaid checkouts are cancelled after 30 minutes, so
  the payment confirmation serves as the order confirmation). Cancellation has no template.
  The invoice email does not attach the PDF yet. All texts are the editable templates in the
  admin (Email templates); their wording has not been reviewed.
- Full backend suite: 971 passed, 4 skipped (opt-in sandbox); ruff and mypy (CI scope) clean.
- Not verified: delivery through a real SMTP provider (none chosen yet, L-27). On staging the
  mails appear in the API and worker logs (console backend).

## 13. Refund status follows Razorpay (defect 37 / L-29, 2026-12-11)

Tests first (`payments/tests/test_refund_status.py`, 7 tests; failed before, pass after).
Database PostgreSQL 17.4; provider: fakes that behave like Razorpay (refunds start `pending`).

- Refunds are stored with the status Razorpay returns (normally **pending**), no longer
  `processed` straight away. Fake provider: `processed`.
- Webhooks `refund.processed` and `refund.failed` are handled (refund id now stored on the event).
  A **failed** refund: marked failed, the payment status is recomputed (a failed full refund
  goes back to *captured*), finance is flagged in the reconciliation list
  (`provider_status = refund_failed`), and an audit entry is written. A failed refund no longer
  counts against the refund cap, in Python and in the database trigger, so it can be retried.
- A refund webhook that arrives before the refund row is saved is kept unprocessed and retried
  (5 times, back-off), not dropped.
- The daily reconciliation job now asks Razorpay about refunds still pending, so refunds settle
  even when webhooks are missed or cannot arrive (local, or a misconfigured webhook).
- Migration `payments.0006_l29_refund_status`: new column, refund status choices, and the refund
  cap trigger re-created to ignore failed refunds. Tested on an empty database (test run) and on
  the seeded local database with a real refund; rolled back to 0005 (old trigger restored) and
  re-applied.
- Interface change: `PaymentProvider.refund()` returns `ProviderRefund(id, status)` instead of the
  id; new `fetch_refund()`. Two tests updated to that interface only (the Razorpay contract test
  now also checks the default status; the F1 race test's fake returns the new type), their
  assertions otherwise unchanged.
- Not done: the order status after a partial refund is still *refunded* (needs a business
  decision). The customer "refund issued" email is sent when the refund is created, not when it
  settles. Razorpay's dashboard webhook must include the two refund events (staging step).

## 14. Staging order test and staff work in Django admin (2026-12-12)

Staging (Render + Neon, Razorpay test mode): order AVN-20261211-03F9F92E, ₹805.82 (₹599 PLA +
CGST 53.91 + SGST 53.91 + ₹99 shipping), paid by the owner with a Razorpay test card; order Paid,
payment pay_UAplPJRaQg6XlW. Not seen: invoice and emails (no worker, L-30); Razorpay webhook
response (owner's dashboard). New findings: L-30 to L-35 in `LAUNCH_GATE.md`. Also: the storefront
staff stock page lists each variant twice (warehouse row and shelf row) and loads slowly; product
colour buttons have no accessible names.

Owner decision: staff work happens in Django admin. Added (tests first,
`orders/tests/test_staff_admin.py`, 13 tests; 11 failed before):
- Orders: actions **Create shipment** and **Mark delivered** (need `manage_order`); status,
  totals and lines are read-only; no adding.
- Returns: **Approve return** (`manage_order`) and **Inspect and refund / reject**
  (`manage_finance`; one return at a time; a form asks decision, amount, restock, notes).
  Status and refund fields are read-only.
- Payments, payment events, refunds: read-only. Reconciliation mismatches: only *resolved* editable.
- CSV import is turned off for these records (it wrote rows straight into the tables).
- Staff with the matching role can open these pages without extra Django model permissions.
Full suite: 991 passed, 4 skipped (opt-in Razorpay sandbox tests), PostgreSQL 17.4, fake providers.

## 15. Staging refund result and double-refund fix (2026-12-13)

Staging, Razorpay test mode: the owner confirmed a partial refund of INR 100 in Django admin.
Refund `rfnd_UBRqcbzWQSrlkP` saved as pending, payment partially refunded, return #1 and the order
refunded. An earlier confirm left no trace in the app; its cause is unknown, so the number of
refunds on the payment must be checked in Razorpay. No webhook has been accepted (L-37).

Defect (high, L-36), found by reading the code and reproduced by test: when Razorpay made a refund
but its answer was lost (read timeout, reset, 5xx) or our transaction rolled back, no refund was
saved and a retry refunded again. Timeouts also escaped as HTTP 500, and some messages said "no
refund was made" when that was not known.

- Each refund request carries `X-Refund-Idempotency`: a hash of the payment id and our own key.
- With no usable answer, staff are told the refund may have gone through and that retrying with the
  same decision and amount is safe. Refused and unconfirmed refunds are now logged.
- Tests: `payments/tests/test_refund_idempotency.py`, 7 tests, all failed before. They use the real
  Razorpay client against a stand-in server that follows Razorpay's documentation.
- `PaymentProvider.refund()` now requires `idempotency_key`. Four existing test files were adapted
  to the new signature; their assertions are unchanged.
- Unverified: behaviour against Razorpay itself. Its documentation does not say whether a refused
  refund (for example low balance) can be retried with the same key.

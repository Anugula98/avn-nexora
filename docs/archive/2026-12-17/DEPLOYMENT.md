> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Deployment

Rewritten in F4 (2026-12-11) from the files in this repository. Each statement says whether it
was **run** in F4 or only **read** from configuration. Superseded guides (Render, local, the old
production guide) are in [`archive/2026-12-11/`](../2026-12-11/README.md).

**Going live on Render: follow [`PRODUCTION_RENDER.md`](PRODUCTION_RENDER.md)** (2026-12-15; not deployed yet).
Staging: [`STAGING_RENDER.md`](STAGING_RENDER.md). This page explains the parts and the drills.

## What gets deployed

| Piece | Built from | Runs | Verified in F4 |
| --- | --- | --- | --- |
| Backend API | `backend/Dockerfile` (python:3.12-slim) | `migrate`, then `gunicorn config.wsgi --workers 3 --timeout 300` | Image built and scanned (run). Not deployed |
| Celery worker | same image | `celery -A config worker -Q celery` | Read only |
| Celery beat | same image | `celery -A config beat` | Schedule tested (`common/tests/test_beat_schedule.py`) |
| Analysis worker | `backend/Dockerfile.analysis` | Worker on the `analysis` queue; isolated network; CPU, memory and PID limits; read-only root | Read only. **See defect D-F4-11 below** |
| ClamAV | `clamav/clamav:1.4` | clamd on the isolated network | Read only |
| Frontend | `frontend/Dockerfile` (node:22-alpine, Next standalone) | `node server.js` as user `node` | Image built, scanned, user and npm removal checked (run) |
| Nginx | `nginx:1.27-alpine` with `infrastructure/nginx/default.conf` (compose) or `production.conf` | TLS, proxy, rate limits | Read only |
| PostgreSQL / Redis | `postgres:16`, `redis:7` in compose | | CI uses the same versions (run in CI) |

`docker-compose.yml` starts all of these. `docker-compose.staging.yml` overrides the backend and beat to use `config.settings.production`, and adds Prometheus and Grafana. **Neither compose file was started in F4.**

## Configuration

- Copy `.env.example` to `.env` and fill it in. Never commit `.env` or anything in `secrets/`; both are git-ignored.
- Every external credential, with its status, is listed in [`INTEGRATIONS.md`](INTEGRATIONS.md).
- Core variables:
  - `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DATABASE_URL` (or `POSTGRES_*`), `REDIS_URL` and `CELERY_BROKER_URL`.
  - `SECURE_SSL_REDIRECT` and `NEXT_PUBLIC_SITE_URL`.
  - `NEXT_PUBLIC_API_URL`: a build argument of the frontend image, baked in at build time.
- Added in F4:
  - `METRICS_TOKEN`: the bearer token Prometheus must send to `/metrics`. Without it, `/metrics` answers 404.
  - `DB_CONNECT_TIMEOUT` (default 5 s): how long a database connection attempt may take before a request fails.
  - `SUPPORT_INBOUND_WEBHOOK_SECRET`: documented before F4 but never actually read.
- Needed on the API **and the worker** (2026-12-15): `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, and `NEXT_PUBLIC_SITE_URL`, which the links in emails use. The mail server gets 10 seconds to answer.

## Uploaded files and Cloudinary

Checked in session A3 (2026-12-14) with a stand-in for Cloudinary. No live account has been used.

### Where each kind of file goes

| File | Public? | With Cloudinary | Without Cloudinary | How it is opened |
| --- | --- | --- | --- | --- |
| Product, category, brand and website pictures (including editorial and CMS pictures from the picture library) | Yes | `<prefix>/products/…`, `categories`, `brands`, `library`, `website` (type `upload`) | Product pictures: `MEDIA_ROOT`. Others need Cloudinary or a typed address | Public address |
| Product datasheets and manuals (PDF) | Yes | `<prefix>/docs/…` (raw, type `upload`) | Needs Cloudinary or a typed address | Public address |
| Customer 3D models | No | `<prefix>/private/printing/…` (raw, type `private`) | `PRIVATE_STORAGE_ROOT` | Signed link, 5 minutes by default (`PrintingStorageSettings`) |
| Personalised-order photos and design previews | No | `<prefix>/private/printing/personalised/…` | `PRIVATE_STORAGE_ROOT` | Signed link with Cloudinary. From disk: no expiring link, but login and ownership are checked on every request |
| Support attachments | No | `<prefix>/private/support/…` | `PRIVATE_STORAGE_ROOT/support` | Login, permission and a 5-minute link |
| Return photos | No | `<prefix>/private/returns/…` | `PRIVATE_STORAGE_ROOT/returns` | Login, permission and a 5-minute link |
| Workshop failure and inspection photos | No | `<prefix>/private/manufacturing/…` | `PRIVATE_STORAGE_ROOT` | No download screen exists |
| Invoices and credit notes (PDF) | No | Never sent | `PRIVATE_STORAGE_ROOT/invoices` | Invoices: login, ownership and a 5-minute link |
| Uploads through the hidden `media_master` API | By type | Public pictures; a private folder refuses public files | Customer files: `PRIVATE_STORAGE_ROOT/customer_uploads` | API is off |

`<prefix>` is `CLOUDINARY_FOLDER_PREFIX`. Give staging and production different prefixes (or accounts).
Only `common/media_service.py` and `media_master/services.py` publish files, and only
`printing/storage.py` stores private ones. `common/tests/test_private_files.py` fails if a private
file gets a public address or if a new module starts uploading.

Files saved before A3 stay where they are and still open: invoices in `MEDIA_ROOT/private_invoices`,
attachments in `MEDIA_ROOT/private_support`. Never let a web server serve `MEDIA_ROOT` directly while
those folders exist. Django serves `/media/` only with `DEBUG=True`.

### Setup

1. Create the Cloudinary account and a key for this environment only.
2. Set `CLOUDINARY_URL` (or `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY` and
   `CLOUDINARY_API_SECRET`) on the API **and the worker**, as secrets on the host. Never use a
   `NEXT_PUBLIC_` variable for them. Set `CLOUDINARY_FOLDER_PREFIX`.
3. Run `python manage.py check --deploy`. `avn.E002` means the three values are only partly set, or
   `CLOUDINARY_URL` cannot be read, and stops the start. If `CLOUDINARY_URL` is set, private files use
   it and ignore the three values. `avn.W002` means no Cloudinary: files stay on this server's disk. With a
   persistent, backed-up volume instead, set `ALLOW_LOCAL_FILE_STORAGE=True` to silence it.
   `avn.E003` means the courier login or pickup location is missing (see `INTEGRATIONS.md`).
   `avn.E004` means the mail server or the shop address for email links is missing. Every code is
   explained in [`PRODUCTION_RENDER.md`](PRODUCTION_RENDER.md#4-first-deploy).
4. Compare the account's limits for raw files with the 3D upload limit
   (`PrintingStorageSettings.max_file_size_mb`, 10 MB by default) and lower ours if needed. A file
   the account refuses for its size is reported to the customer as a storage problem.
5. Upload one product picture, one 3D model and one support attachment, then redeploy and open them
   again (launch gate L-05).

### Checks before a file is stored

- Public pictures: the content must be a real JPEG, PNG, WebP or AVIF, up to 10 MB (5 MB through the
  product API). Datasheets and manuals: a real PDF, up to 10 MB.
- Private files: extension, size and content signature. 3D models, customer photos, return photos and
  support attachments also pass the malware scan when ClamAV is on.

### When Cloudinary does not answer

| Situation | What happens |
| --- | --- |
| Pictures do not load in the shop | An icon or a named placeholder replaces them. Browsing, cart, checkout and payment do not use Cloudinary |
| A customer uploads or opens a private file | 503 with "try again in a few minutes". Nothing is half saved; a 3D upload can be repeated |
| A 3D model is waiting for its check | The task tries again 5 times over about half an hour, then marks the check as failed |
| Staff upload a picture | The form shows the error and keeps the old picture |
| Invoices | Not affected. If the PDF is gone (some hosts wipe the disk at each deploy), it is rebuilt from the stored invoice record. Credit-note PDFs are not rebuilt; the record stays |

Every call has a 30-second limit, so a hanging service cannot block a worker.

## Periodic jobs (Celery beat)

`CELERY_BEAT_SCHEDULE` in `backend/config/settings/base.py`. All 12 jobs are checked by `common/tests/test_beat_schedule.py`.

| Job | Every |
| --- | --- |
| `events.tasks.publish_events_task` (added P1.4; logs only) | 1 min |
| `inventory.tasks.release_expired_reservations_task` | 5 min |
| `inventory.tasks.reconcile_stock_task` (added P1.3; alerts only) | 1 day |
| `payments.tasks.expire_unpaid_orders_task` (added F4) | 5 min |
| `payments.tasks.catch_up_payments_task` (added A4; payments and invoices whose job was lost, up to 7 days back) | 5 min |
| `shipping.tasks.poll_shipment_tracking_task` (added F4) | 15 min |
| `printing.tasks.cleanup_abandoned_model_files` (also deletes finished uploads past their period) | 1 h |
| `notifications.tasks.send_unsent_emails_task` | 5 min |
| `quotations.tasks.expire_stale_quotes_task` (added F4) | 1 h |
| `payments.tasks.reconcile_payments_task` (added F4) | 1 day |
| `manufacturing.tasks.check_printer_maintenance_reminders_task` | 1 day |
| `common.tasks.check_soft_link_orphans_task` | 1 day |

Exactly one beat process must run per environment.

## Health and monitoring

- **`/healthz`:** process liveness; always 200 while the process runs.
- **`/readyz`:** checks PostgreSQL and the cache. Answers 503 with the failing check named.
  - F4 fixed two problems. With `ATOMIC_REQUESTS` it raised instead of answering 503, and with no connect timeout one probe took 4 min 23 s when the database was unreachable.
  - Measured in F4 against an unreachable database: answered 503 in 10.2 s (two addresses × 5 s).
- **`/metrics`:** Prometheus text format, requires `Authorization: Bearer $METRICS_TOKEN`, and off
  without that setting. nginx answers 404 for it (A4); Prometheus reads `backend:8000/metrics` inside
  the network. On Render the API host is public, so there the token is the only protection.
  Checked 2026-12-14: staging answers 404 on both hosts.
- **Alert rules:** `infrastructure/observability/prometheus-alerts.yml`, each with the first thing to
  do. `prometheus-alerts.test.yml` proves which alert fires for which failure; CI runs both with
  `promtool`.
- **No Alertmanager routing exists, so alerts reach nobody yet** (launch gate L-11).
- **Sentry:** set `SENTRY_DSN` (and `SENTRY_ENVIRONMENT`, for example `staging`). Before A4 the package
  was not installed and the setting was ignored without a word. Request bodies, cookies, headers,
  query strings, variables and job arguments are never sent (`config/sentry.py`). No real Sentry
  project has received an event yet (L-11).

| Failure | Alert |
| --- | --- |
| API or PostgreSQL down | `BackendReadinessDown` |
| Redis down | `CeleryBrokerUnreachable` |
| Worker or scheduler stopped | `WorkerStopped`, `CeleryQueueBacklog`, `StockCheckNotRunning` |
| Payment provider does not answer | `PaymentProviderErrors` |
| Many failed payments | `PaymentFailureSpike` |
| Webhooks refused, or stored but not processed | `WebhooksRejected`, `PaymentWebhooksStuck` |
| Many server errors | `ServerErrors` |
| Stock or payment differences | `StockMismatch`, `PaymentMismatch` |
| Paid order without an invoice | `PaidOrderWithoutInvoice` |

Server errors, provider errors and refused webhooks are counted in Redis, so they are not counted
while Redis itself is down.

### What customers see in an outage

Measured 2026-12-14 in a browser with `scripts/ops/drill_stack.py` and
`frontend/e2e/ops/outage_drill.mjs`: each part was really stopped, with an order waiting at the payment
step. Demo data, fake payment provider, Windows. Report:
[`a4_evidence/outage_drill_report.json`](../../a4_evidence/outage_drill_report.json).

| Stopped | The customer sees | The waiting order |
| --- | --- | --- |
| PostgreSQL | The home page stays. Shop: "The catalog is temporarily unavailable." Checkout and payment: "The shop is temporarily unavailable. Please try again in a few minutes." | Paid on the second try, once the database was back |
| Redis | Everything works, but slowly (each step up to 14 s on Windows). Confirmation emails queued in that time are lost | Paid at once. The invoice follows within 10 minutes of Redis and the worker running |
| Payment provider | Browsing works. Confirming a new order: "The order was saved. Retry to reopen payment." | Not affected |
| Mail server (tested 2026-12-15) | Sign-up: "We could not send the confirmation email, so no account was created. Please try again in a few minutes." Password reset: the usual answer, but no mail; the error is in the log | Not affected. Order emails are retried 3 times |
| Worker | Nothing. Invoices and emails wait | Paid at once; the invoice came when the worker was back |

Fixed in A4: without Redis a payment hung for 64 seconds and was not recorded; a shop with its
database down said "No matching products"; jobs lost with Redis were never made up for.

## Backups, restore and rollback

### Tools

- **`scripts/ops/restore_drill.py` (F4):**
  - `pg_dump -Fc` the source database.
  - Restore it into a **new, empty** database.
  - Compare exact row counts per table.
  - Run `migrate --check` and `check` on the copy.
  - With `--files`: back up and restore the private files too, and compare checksums (A4).
  - Run smoke checks: `/healthz`, `/readyz`, product listing, every order and invoice readable, and with a customer login: a past order and its invoice download, from the restored file (A4).
  - Writes a JSON report.
- **`scripts/backup.ps1` and `scripts/restore.ps1` (older):**
  - They dump plain SQL through `docker compose exec`.
  - `restore.ps1` pipes it into the *existing* database, which fails or duplicates rows unless that database is empty.
  - Prefer the drill script's method for real restores. The `.ps1` scripts were **not run** in F4.
- **Targets (set 2026-12-14, the project owner confirms them under L-08):**

  | | Target | Needs |
  | --- | --- | --- |
  | Most data that may be lost (RPO) | 15 minutes | Continuous backup by the database host (point-in-time restore). A nightly dump alone can lose a day |
  | Time until the shop works again (RTO) | 1 hour | Someone who is reached by the alert, and access to the database host |

  The older 30-minute RTO assumed a person already at the keyboard. **Nothing implements the RPO
  yet:** check the point-in-time restore window of the database plan.
- **Files:** invoices can be rebuilt from the database. Customer models, photos and attachments
  cannot: with Cloudinary, turn on its backup; with a disk, back up `PRIVATE_STORAGE_ROOT`.

### Restore drill, 2026-12-14 (A4)

Local PostgreSQL 17.4, demo data (215 tables, 2,431 rows, 338 private files in a local folder).
**PASS.** Report: [`a4_evidence/restore_drill_report.json`](../../a4_evidence/restore_drill_report.json).

| Step | Seconds |
| --- | --- |
| Back up the database and files | 0.8 |
| Restore the database into a new one | 38.1 |
| Restore the files | 1.0 |
| Compare every row count, `migrate --check`, `check` | 15.6 |
| Login, catalogue, a past order, its invoice | 5.7 |
| **Recovery in total** | **60.5** |

A stranger got 404 for the same order. The drill showed that an invoice looked for its file only in
the old server's folder; it now looks in this server's folder first. Real data will take longer.

```sh
export PG_BIN="C:/Program Files/PostgreSQL/17/bin" DRILL_LOGIN_PASSWORD=...
python scripts/ops/restore_drill.py --source avn_nexora_e2e --target avn_nexora_restore_drill \
  --replace --files backend/private_storage --login-email e2e-customer@demo.avnnexora.invalid
```

### Evidence from F4, run locally on 2026-12-11 (PostgreSQL 17.4)

| Drill | Result | Evidence |
| --- | --- | --- |
| Backup → restore into a clean database → smoke checks | **PASS** | [`f4_evidence/restore_drill_report.json`](../../f4_evidence/restore_drill_report.json) |
| Fault: database down | **PASS** (after two fixes) | [`f4_evidence/fault_drill_report.json`](../../f4_evidence/fault_drill_report.json) |
| Fault: payment failure visible in metrics | **PASS** (after adding `avn_payment_failed_attempts_total`) | same file |
| Fault: stuck queue (no worker; broker down) | **PASS** (after adding queue-depth and broker metrics) | same file |
| Schema rollback (each app's latest migration down and up) | **PASS** | [`f4_evidence/rollback_rehearsal.md`](../../f4_evidence/rollback_rehearsal.md) |

Restore drill details:

- Source: `avn_nexora_e2e` after the e2e journeys ran. 210 tables, 2,000 rows.
- The dump was 994,652 bytes.
- Row counts matched in every table.
- `migrate --check` and `check` passed on the copy.
- Smoke checks: `/healthz` 200, `/readyz` 200, 7 products listed, customer sign-in 200, 8 orders and 8 invoices readable, ₹8,970.82 in captured payments.

### Not done here: externally blocked (owners and dates in `LAUNCH_GATE.md`)

- Restore of a **production-sized** backup on the production database server version.
- Staging fault drills with real alert delivery. Needs a staging worker (L-30), a Prometheus and a person who receives the alerts (L-11).
- Restore of the staging database at its host (Neon), and of files kept in Cloudinary.
- A **deployment** rollback rehearsal on staging: previous images, previous frontend build and traffic switch.

### Rollback procedure (rehearsed locally 2026-12-14, not on staging)

1. Before deploying: take a backup (`pg_dump -Fc`) and note the current image tags.
2. Deploy. The backend container runs `migrate` on start.
3. To roll back the code only: redeploy the previous image tags.
4. If the release added migrations, redeploying the old images alone is often enough: the old code ran on the database with an extra nullable column. Reverse the migration only when the old code fails, or later and calmly: reversing **deletes what the new columns and tables hold**. To reverse: first run `python manage.py migrate <app> <previous_migration>` for each app, using the new image, because it still has the migration files. Then redeploy the previous images. F4 showed every app's latest migration can be reversed on seeded data.
5. If data was damaged: restore the pre-deploy backup into a new database, check it with `restore_drill.py`, then switch `DATABASE_URL`.

### Rollback rehearsal, 2026-12-14 (A4)

`scripts/ops/rollback_rehearsal.py` on the drill stack: a copy of the backend with one new nullable
column was deployed, an order was taken on it, then it was rolled back. **PASS.** Report:
[`a4_evidence/rollback_rehearsal.json`](../../a4_evidence/rollback_rehearsal.json).

| Step | Seconds | Without an answer |
| --- | --- | --- |
| Backup | 0.5 | |
| Migrate forwards | 6.0 | |
| Switch to the new version | 5.4 | 2.9 |
| Switch back to the old code (works on the new database) | 5.5 | 2.2 |
| Reverse the migration and check | 10.8 | none |
| **Rollback in total** | **16.7** | |

The order taken on the new version was still there. Not covered: container images, the shop's build
and Render's traffic switch (L-10).

## Known deployment defects and risks (F4)

| ID | Finding | Severity | Status |
| --- | --- | --- | --- |
| D-F4-11 | In compose, `analysis_worker` reads uploaded files with `printing.storage.read_object_bytes`. With Cloudinary it needs the internet, but it is only on the `internal: true` network. With local storage it needs `private_storage`, but no volume is shared with the backend. **Custom-print analysis cannot work in either mode.** Found by reading the code, not by running it. | High | Open; needs a design decision (shared read-only volume, or restricted egress to Cloudinary). Launch gate L-12. Only compose: on Render one worker does both jobs and reads the files from Cloudinary |
| D-F4-12 | The compose `backend` has no volume for `media/` or `private_storage/`. Uploads are lost whenever the container is recreated, unless Cloudinary is configured. | Medium | Open. L-12 |
| D-F4-13 | Production gunicorn runs 3 single-threaded workers with a 300 s timeout, so three slow requests block the site. Carried over from F3. | Medium | `render.production.yaml` uses 3 processes with 4 threads each and 60 s (2026-12-15). Load test open. L-13 |
| D-F4-14 | `migrate` runs on every backend container start, so several replicas would race. | Low | Solved on Render: migrations run once, before each deploy. Open for compose |
| D-F4-15 | The backend image kept `build-essential` (a compiler) and installs from version ranges, with no lock file. | Low | Compiler removed in A5. Open: a lock file |
| D-F4-16 | Staging Prometheus ran the image's default config: it scraped nothing and loaded no alerts. | Medium | Fixed (config file added; checked with `promtool` only) |

## Repository and CI

From the archived `github.md`.

- **Repository:** GitHub, default branch `main`.
- **Pushing:** if a push that changes `.github/workflows/ci.yml` is refused with "refusing to allow an OAuth App to create or update workflow … without `workflow` scope", refresh the token with `gh auth refresh -h github.com -s workflow`, or use a personal access token with the `repo` and `workflow` scopes.
- **CI (`.github/workflows/ci.yml`):** runs on pushes and pull requests to `main`. Its jobs are:
  - **backend:** ruff; mypy; migrations in sync with models; migrate an empty database plus the integrity precheck; the OpenAPI schema matches the committed copy; `check --deploy` with production settings; the ERD is current; pytest with coverage on PostgreSQL 16 and Redis 7; `pip-audit --skip-editable`.
  - **frontend:** generated API types match the schema; lint; typecheck; Vitest with a coverage floor; production build; `npm audit --audit-level=high`.
  - **docker-build.**
  - **e2e:** 7 jobs, namely Chromium ×3 shards, tablet/phone, Firefox, WebKit and Lighthouse.
- The last fully green run is listed in [`TESTING.md`](TESTING.md).

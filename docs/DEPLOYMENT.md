# AVN Nexora Deployment Guide

## Deployment Targets

1. **Docker Compose (Local / VPS / Staging):**
   - Copy `.env.example` to `.env` and fill in secrets and integration keys.
   - Start all services (`postgres`, `redis`, `backend`, `celery_worker`, `clamav`, `analysis_worker`, `frontend`, `nginx`):
     ```bash
     docker compose up --build -d
     ```
   - `analysis_worker` (built from `backend/Dockerfile.analysis`) and `clamav` run on the isolated `analysis_internal` (`internal: true`) network with CPU, memory, PID, and time limits and no outbound internet access.
   - Verify health: `http://localhost/healthz` and `http://localhost/readyz`.
2. **Render (Cloud PaaS):**
   - Follow [RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md) for configuring PostgreSQL, Redis, `backend/Dockerfile`, `frontend/Dockerfile`, Celery worker, and Razorpay/Shiprocket/SMTP/Cloudinary environment variables.

## Scheduled Background Tasks (Celery)

Ensure a Celery worker (and Celery Beat in production) runs the following periodic tasks:
- `inventory.tasks.release_expired_reservations_task` (every 1–5 minutes)
- `payments.tasks.expire_unpaid_orders_task` (every 5 minutes)
- `payments.tasks.reconcile_payments_task` (daily)
- `shipping.tasks.poll_shipment_tracking_task` (every 15 minutes)
- `printing.tasks.cleanup_abandoned_model_files` (hourly via `CELERY_BEAT_SCHEDULE`)
- `quotations.tasks.expire_stale_quotes_task` (periodic)

## Phase 3 Custom Printing & Analysis Configuration

- **Isolated Analysis Queue:** Run a dedicated worker on the `analysis` queue (`celery -A config worker -Q analysis --concurrency=1 --max-memory-per-child=524288 --time-limit=90 --soft-time-limit=60`).
- **Environment Variables:**
  - `CLOUDINARY_URL` (or `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`) and `CLOUDINARY_FOLDER_PREFIX` (defaults to `avn-nexora`) for product media, 3D models & personalised assets
  - `CLAMAV_ENABLED` (`True` when `clamav` is running), `CLAMAV_HOST` (`clamav`), `CLAMAV_PORT` (`3310`), `CLAMAV_TIMEOUT_SECONDS` (`15`)
  - `ANALYSIS_SOFT_TIME_LIMIT_SECONDS` (`60`), `ANALYSIS_TIME_LIMIT_SECONDS` (`90`)
  - `MODEL_3MF_MAX_ENTRIES` (`256`), `MODEL_3MF_MAX_EXPANDED_BYTES` (`209715200`), `MODEL_3MF_MAX_COMPRESSION_RATIO` (`100.0`)
- **Admin Setup Before Accepting Quotes:**
  1. Configure `PrinterProfile` build volumes, `PrintMaterial` / `PrintColor` / `PrintLayerHeight` / `PrintInfillOption` / `PrintFinishOption` / `PrintDeliveryOption`, and `PersonalisedProductType` (in non-production dev/staging, run `python manage.py seed_printing_options`).
  2. Publish an initial `PricingConfigVersion` via `/api/v1/pricing/admin/versions/` or Django Admin.

---

## Observability, Backups & Rollback (Phase 6D)

- **Sentry:** Set `SENTRY_DSN` (and optional `SENTRY_TRACES_SAMPLE_RATE`) in production environment variables; initialized in `backend/config/settings/production.py` with `send_default_pii=False`.
- **Prometheus & Grafana:**
  - Backend exposes `/metrics` in Prometheus text format (`avn_orders_total`, `avn_payment_failures_total`, `avn_dead_letter_tasks_total`, `avn_manufacturing_queue_depth`, `avn_support_sla_breached_total`).
  - Alert rules: `infrastructure/observability/prometheus-alerts.yml`.
  - Dashboard: `infrastructure/observability/grafana-dashboard.json`.
- **Production Nginx & Staging:**
  - Production HTTPS + rate limiting config: `infrastructure/nginx/production.conf`.
  - Staging override mirroring production: `docker compose -f docker-compose.yml -f docker-compose.staging.yml up -d`.
- **Backup & Restore Targets:**
  - **RPO (Recovery Point Objective):** 15 minutes (continuous WAL archiving / scheduled snapshots).
  - **RTO (Recovery Time Objective):** 30 minutes.
  - Run `.\scripts\backup.ps1` for PostgreSQL dumps and `.\scripts\restore.ps1 -BackupSqlPath <path>` to restore.
- **Migration & Rollback Procedure:**
  1. Take a pre-deploy database snapshot via `.\scripts\backup.ps1`.
  2. Run `python manage.py migrate --noinput`.
  3. If a bad deployment occurs: roll back the container image tag, run `python manage.py migrate <app> <previous_migration>` if schema changes occurred, or restore from the pre-deploy backup.
- **Verification Status:** Live clean-environment restore, staging fault drill (DB down, payment failure, stuck queue), and live rollback rehearsal are **pending / externally blocked** until a staging cluster is provisioned.

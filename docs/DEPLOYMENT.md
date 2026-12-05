# AVN Nexora Deployment Guide

## Deployment Targets

1. **Docker Compose (Local / VPS / Staging):**
   - Copy `.env.example` to `.env` and fill in secrets and integration keys.
   - Start all services (`postgres`, `redis`, `minio`, `backend`, `celery_worker`, `clamav`, `analysis_worker`, `frontend`, `nginx`):
     ```bash
     docker compose up --build -d
     ```
   - `analysis_worker` (built from `backend/Dockerfile.analysis`) and `clamav` run on the isolated `analysis_internal` (`internal: true`) network with CPU, memory, PID, and time limits and no outbound internet access.
   - Verify health: `http://localhost/healthz` and `http://localhost/readyz`.
2. **Render (Cloud PaaS):**
   - Follow [RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md) for configuring PostgreSQL, Redis, `backend/Dockerfile`, `frontend/Dockerfile`, Celery worker, and Phase 2 Razorpay/Shiprocket/SMTP/S3 environment variables.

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
  - `S3_PRIVATE_BUCKET_NAME` (private bucket for 3D models & personalised assets; defaults to `S3_BUCKET_NAME`)
  - `CLAMAV_ENABLED` (`True` when `clamav` is running), `CLAMAV_HOST` (`clamav`), `CLAMAV_PORT` (`3310`), `CLAMAV_TIMEOUT_SECONDS` (`15`)
  - `ANALYSIS_SOFT_TIME_LIMIT_SECONDS` (`60`), `ANALYSIS_TIME_LIMIT_SECONDS` (`90`)
  - `MODEL_3MF_MAX_ENTRIES` (`256`), `MODEL_3MF_MAX_EXPANDED_BYTES` (`209715200`), `MODEL_3MF_MAX_COMPRESSION_RATIO` (`100.0`)
- **Admin Setup Before Accepting Quotes:**
  1. Configure `PrinterProfile` build volumes, `PrintMaterial` / `PrintColor` / `PrintLayerHeight` / `PrintInfillOption` / `PrintFinishOption` / `PrintDeliveryOption`, and `PersonalisedProductType` (in non-production dev/staging, run `python manage.py seed_printing_options`).
  2. Publish an initial `PricingConfigVersion` via `/api/v1/pricing/admin/versions/` or Django Admin.

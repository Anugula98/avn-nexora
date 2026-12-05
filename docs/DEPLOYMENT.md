# AVN Nexora Deployment Guide

## Deployment Targets

1. **Docker Compose (Local / VPS / Staging):**
   - Copy `.env.example` to `.env` and fill in secrets and integration keys.
   - Start all services (`postgres`, `redis`, `minio`, `backend`, `celery_worker`, `frontend`, `nginx`):
     ```bash
     docker compose up --build -d
     ```
   - Verify health: `http://localhost/healthz` and `http://localhost/readyz`.
2. **Render (Cloud PaaS):**
   - Follow [RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md) for configuring PostgreSQL, Redis, `backend/Dockerfile`, `frontend/Dockerfile`, Celery worker, and Phase 2 Razorpay/Shiprocket/SMTP/S3 environment variables.

## Scheduled Background Tasks (Celery)

Ensure a Celery worker (and Celery Beat in production) runs the following periodic tasks:
- `inventory.tasks.release_expired_reservations_task` (every 1–5 minutes)
- `payments.tasks.expire_unpaid_orders_task` (every 5 minutes)
- `payments.tasks.reconcile_payments_task` (daily)
- `shipping.tasks.poll_shipment_tracking_task` (every 15 minutes)

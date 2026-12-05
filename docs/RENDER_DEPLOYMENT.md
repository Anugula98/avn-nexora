# Render Deployment Guide — AVN Nexora (Backend & Frontend)

This guide covers deploying both the **Django backend** (with PostgreSQL, Redis, and Celery) and the **Next.js frontend** on [Render](https://render.com) from `https://github.com/Anugula98/avn-nexora`.

---

## 1. Provision Data Stores on Render

1. **PostgreSQL**
   - In Render Dashboard → **New** → **PostgreSQL**.
   - Name: `avn-nexora-db`.
   - Copy the **Internal Database URL** (`DATABASE_URL`).

2. **Redis (Key Value)**
   - In Render Dashboard → **New** → **Key Value**.
   - Name: `avn-nexora-redis`.
   - Copy the **Internal Redis URL** (`REDIS_URL`).

---

## 2. Deploy the Backend (Django + Gunicorn via `backend/Dockerfile`)

`backend/Dockerfile` automatically runs `python manage.py migrate --noinput` before starting `gunicorn` on `0.0.0.0:${PORT:-8000}`.

1. Click **New** → **Web Service** → connect `Anugula98/avn-nexora`.
2. Configure:
   - **Name:** `avn-nexora-backend`
   - **Runtime:** `Docker` (Dockerfile Path: `backend/Dockerfile`, Docker Build Context: `backend`)
   - **Health Check Path:** `/healthz` (root `/` also returns `200 OK` JSON)

3. **Environment Variables (Backend):**
   | Variable | Value |
   | --- | --- |
   | `DJANGO_SETTINGS_MODULE` | `config.settings.production` |
   | `DJANGO_SECRET_KEY` | *(generate a long random string)* |
   | `DJANGO_DEBUG` | `False` |
   | `DJANGO_ALLOWED_HOSTS` | `avn-nexora-backend.onrender.com` |
   | `DATABASE_URL` | *(Internal Database URL from Step 1)* |
   | `REDIS_URL` | *(Internal Redis URL from Step 1)* |
   | `CELERY_BROKER_URL` | *(same as `REDIS_URL`)* |
   | `CELERY_RESULT_BACKEND` | *(same as `REDIS_URL`)* |
   | `CSRF_TRUSTED_ORIGINS` | `https://avn-nexora-frontend.onrender.com` |
   | `CORS_ALLOWED_ORIGINS` | `https://avn-nexora-frontend.onrender.com` |
   | `NEXT_PUBLIC_SITE_URL` | `https://avn-nexora-frontend.onrender.com` |
   | `EMAIL_HOST` | *(your SMTP host)* |
   | `EMAIL_PORT` | `587` |
   | `EMAIL_USE_TLS` | `True` |
   | `EMAIL_HOST_USER` | *(your SMTP username)* |
   | `EMAIL_HOST_PASSWORD` | *(your SMTP password)* |
   | `DEFAULT_FROM_EMAIL` | `noreply@avnnexora.in` |
   | `S3_ENDPOINT_URL` | *(S3 / Cloudflare R2 endpoint URL for media & private invoices)* |
   | `S3_ACCESS_KEY_ID` | *(S3 access key)* |
   | `S3_SECRET_ACCESS_KEY` | *(S3 secret key)* |
   | `S3_BUCKET_NAME` | `avn-nexora-media` |
   | `S3_PRIVATE_BUCKET_NAME` | `avn-nexora-private` *(or same as `S3_BUCKET_NAME`; stores 3D models & personalised assets privately)* |
   | `CLAMAV_ENABLED` | `False` *(set `True` only if a private ClamAV `clamd` service is reachable via `CLAMAV_HOST`/`CLAMAV_PORT`)* |
   | `ANALYSIS_SOFT_TIME_LIMIT_SECONDS` | `60` |
   | `ANALYSIS_TIME_LIMIT_SECONDS` | `90` |
   | `MODEL_3MF_MAX_ENTRIES` | `256` |
   | `MODEL_3MF_MAX_EXPANDED_BYTES` | `209715200` |
   | `MODEL_3MF_MAX_COMPRESSION_RATIO` | `100.0` |
   | `RAZORPAY_KEY_ID` | *(Phase 2: Razorpay key ID; leave empty for fake provider)* |
   | `RAZORPAY_KEY_SECRET` | *(Phase 2: Razorpay key secret)* |
   | `RAZORPAY_WEBHOOK_SECRET` | *(Phase 2: Razorpay webhook signing secret)* |
   | `SHIPROCKET_EMAIL` | *(Phase 2: Shiprocket API email; leave empty for fake provider)* |
   | `SHIPROCKET_PASSWORD` | *(Phase 2: Shiprocket API password)* |
   | `SHIPROCKET_WEBHOOK_TOKEN` | *(Phase 2: Shiprocket webhook `X-Api-Key` token)* |

---

## 3. Deploy the Celery & Analysis Workers (Optional / Paid Tier)

1. Click **New** → **Background Worker** → connect `Anugula98/avn-nexora`.
2. Configure the default worker:
   - **Name:** `avn-nexora-celery`
   - **Root Directory:** `backend`
   - **Start Command:** `celery -A config worker -Q celery -l INFO`
3. *(Optional Phase 3 & 4)* Add a dedicated **Analysis Worker** using `backend/Dockerfile.analysis` (consumes the `analysis` queue with `--concurrency=1 --max-memory-per-child=524288 --time-limit=90 --soft-time-limit=60`) and a **Celery Beat** scheduler (`celery -A config beat -l INFO`) for `cleanup_abandoned_model_files`, `expire_stale_quotes_task`, and `check_printer_maintenance_reminders_task`.
4. Copy all backend environment variables (`DJANGO_SETTINGS_MODULE`, `DJANGO_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `CELERY_*`, `S3_*`, `EMAIL_*`, `RAZORPAY_*`, `SHIPROCKET_*`, `CLAMAV_*`, `ANALYSIS_*`, `MODEL_3MF_*`).

---

## 4. Deploy the Frontend (Next.js via `frontend/Dockerfile`)

`frontend/Dockerfile` sets `HOSTNAME=0.0.0.0` so Next.js standalone binds properly behind Render's proxy.

1. Click **New** → **Web Service** → connect `Anugula98/avn-nexora`.
2. Configure:
   - **Name:** `avn-nexora-frontend`
   - **Runtime:** `Docker` (Dockerfile Path: `frontend/Dockerfile`, Docker Build Context: `frontend`)

3. **Environment Variables (Frontend):**
   | Variable | Value |
   | --- | --- |
   | `NEXT_PUBLIC_API_URL` | `https://avn-nexora-backend.onrender.com/api/v1` |
   | `INTERNAL_API_URL` | `https://avn-nexora-backend.onrender.com/api/v1` |
   | `NEXT_PUBLIC_SITE_URL` | `https://avn-nexora-frontend.onrender.com` |

---

## 5. Post-Deploy Verification

- Backend root status: `https://avn-nexora-backend.onrender.com/` (`200 OK`)
- Backend health & readiness: `https://avn-nexora-backend.onrender.com/healthz` and `/readyz`
- OpenAPI docs: `https://avn-nexora-backend.onrender.com/api/docs/`
- Frontend storefront: `https://avn-nexora-frontend.onrender.com/shop`
- Phase 3 custom printing & quotes: `/custom-print`, `/personalised`, `/quotes`, and `/admin/quotations`
- Phase 4 manufacturing console: `/admin/manufacturing` (`Manufacturing Operator` / `Super Admin` RBAC)
- Phase 5 B2B & support portals: `/b2b` (business registration, GSTIN validation & enterprise enquiries) and `/support` (knowledge base, tickets & service requests)
- Phase 6 CMS, legal & observability: `/legal/terms`, `/sitemap.xml`, and backend `/metrics` (Prometheus text format)
- **Important:**
  - Before accepting real payments or issuing live GST invoices, update `SellerSettings` and `ReturnPolicySettings` via admin and have tax/legal settings reviewed by a qualified professional.
  - Before accepting custom 3D print quotes, configure `PrinterProfile` build volumes (e.g. Bambu Lab H2D), `PrintMaterial` / print options, `PersonalisedProductType`, and publish an initial `PricingConfigVersion` via `/api/v1/pricing/admin/versions/` or Django Admin. (`seed_printing_options` is blocked in production settings.)
  - Before running manufacturing jobs, enter specifications (build volume, nozzle sizes, supported materials, status) for the seeded `Bambu Lab H2D` `Printer` and register `Spool` inventory via `/api/v1/manufacturing/printers/` and `/api/v1/manufacturing/spools/`. Keep `bambu_lab_connector` disabled by default (`ManualPrinterConnector` is the baseline; see [BAMBU_LAB_INTEGRATION.md](BAMBU_LAB_INTEGRATION.md)).
  - For B2B & Support (Phase 5): set `SUPPORT_INBOUND_WEBHOOK_SECRET` in backend environment variables if routing inbound customer email replies to `/api/v1/support/inbound-email/`, configure `TicketAssignmentRule`, `CannedReply`, and `HelpArticle` entries via `/api/v1/support/admin/*` or Django Admin, and keep `Organisation.credit_terms_enabled` off by default until credit terms are explicitly approved per verified organisation.
  - For Hardening & Launch (Phase 6): set `SENTRY_DSN` for error tracking, ensure all staff in `Super Admin`, `Finance`, `Order Manager`, `Quotation Manager`, and `Support Agent` roles have TOTP MFA enrolled before logging in, seed and have a legal professional review the CMS legal templates (`/api/v1/cms/admin/legal/seed/`), and complete all sign-offs in [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md).

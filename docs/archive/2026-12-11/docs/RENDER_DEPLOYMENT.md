# Render Deployment Guide — AVN Nexora (Backend & Frontend)

**Status:** ✅ Production Ready | **Last Updated:** December 2026 | **Deployment Platform:** Render.com

This guide covers deploying both the **Django backend** (with PostgreSQL, Redis, and Celery) and the **Next.js frontend** on [Render](https://render.com) from `https://github.com/Anugula98/avn-nexora`.

> **Quick Summary:** Deploy 3 Render services (Backend, Frontend, Celery Worker) + PostgreSQL + Redis databases. Total deployment time: ~15-20 minutes. Monthly cost: ~$30-50 (hobby tier) or $200-300+ (production tier).

---

## Overview: Architecture on Render

```
┌─────────────────────────────────────┐
│   Render.com Infrastructure         │
├─────────────────────────────────────┤
│                                     │
│  Frontend (Next.js)                │
│  └─ avn-nexora-frontend            │
│     (Docker, 0.0.0.0:3000)         │
│                                     │
│  Backend (Django + Gunicorn)       │
│  └─ avn-nexora-backend             │
│     (Docker, 0.0.0.0:8000)         │
│                                     │
│  Celery Worker (Background Jobs)   │
│  └─ avn-nexora-celery              │
│     (Async task processing)        │
│                                     │
│  PostgreSQL Database               │
│  └─ avn-nexora-db                  │
│     (Internal URL for services)    │
│                                     │
│  Redis Cache & Broker              │
│  └─ avn-nexora-redis               │
│     (Internal URL for services)    │
│                                     │
└─────────────────────────────────────┘
```

---

## 1. Provision Data Stores on Render

1. **PostgreSQL**
   - In Render Dashboard → **New** → **PostgreSQL**.
   - Name: `avn-nexora-db`.
   - Region: Same as your services (recommended: US-East, EU-West, or Asia-Pacific)
   - Plan: **Hobby** ($7/month) or **Standard** ($15/month+)
   - Copy the **Internal Database URL** (`DATABASE_URL`).
   - **Note:** Internal URLs are only accessible within Render; external connections require a public URL.

2. **Redis (Key Value)**
   - In Render Dashboard → **New** → **Key Value**.
   - Name: `avn-nexora-redis`.
   - Region: Same as PostgreSQL and services
   - Plan: **Hobby** ($1/month) or **Standard** ($10/month+)
   - Copy the **Internal Redis URL** (`REDIS_URL`).
   - **Note:** Internal URLs only work within Render.com services.

**Cost Estimate (Render Hobby Tier):** PostgreSQL $7 + Redis $1 = **$8/month**

---

## 2. Deploy the Backend (Django + Gunicorn via `backend/Dockerfile`)

`backend/Dockerfile` automatically runs `python manage.py migrate --noinput` before starting `gunicorn` on `0.0.0.0:${PORT:-8000}`.

### Backend Deployment Steps:

1. Click **New** → **Web Service** → connect `Anugula98/avn-nexora`.
2. Configure:
   - **Name:** `avn-nexora-backend`
   - **Repository:** `Anugula98/avn-nexora` (Branch: `main`)
   - **Runtime:** `Docker` 
   - **Dockerfile Path:** `backend/Dockerfile`
   - **Docker Build Context:** `backend`
   - **Health Check Path:** `/healthz` (or root `/` returns `200 OK` JSON)
   - **Plan:** **Hobby** ($7/month) or **Standard** ($12/month+)
   - **Region:** Same as PostgreSQL & Redis

3. **Environment Variables (Backend):**
   
   | Variable | Value | Notes |
   | --- | --- | --- |
   | `DJANGO_SETTINGS_MODULE` | `config.settings.production` | Production settings module |
   | `DJANGO_SECRET_KEY` | *(generate a 50-char random string)* | **Keep SECRET!** Use `django-insecure-` or `openssl rand -hex 25` |
   | `DJANGO_DEBUG` | `False` | Never `True` in production |
   | `DJANGO_ALLOWED_HOSTS` | `avn-nexora-backend.onrender.com` | Add comma-separated for multiple domains |
   | `DATABASE_URL` | *(Internal Database URL from Step 1)* | PostgreSQL connection string |
   | `REDIS_URL` | *(Internal Redis URL from Step 1)* | Redis cache & broker URL |
   | `CELERY_BROKER_URL` | *(same as `REDIS_URL`)* | Message broker for Celery tasks |
   | `CELERY_RESULT_BACKEND` | *(same as `REDIS_URL`)* | Result backend for task results |
   | `CSRF_TRUSTED_ORIGINS` | `https://avn-nexora-frontend.onrender.com` | Frontend CSRF origin |
   | `CORS_ALLOWED_ORIGINS` | `https://avn-nexora-frontend.onrender.com` | Frontend CORS origin |
   | `NEXT_PUBLIC_SITE_URL` | `https://avn-nexora-frontend.onrender.com` | Frontend public URL |
   | **Email Configuration** | | |
   | `EMAIL_HOST` | *(your SMTP host, e.g., smtp.gmail.com)* | SMTP server address |
   | `EMAIL_PORT` | `587` | SMTP port (587 for TLS) |
   | `EMAIL_USE_TLS` | `True` | Enable TLS encryption |
   | `EMAIL_HOST_USER` | *(your SMTP username)* | SMTP username (email address) |
   | `EMAIL_HOST_PASSWORD` | *(your SMTP password/token)* | **Keep SECRET!** Use app-specific passwords for Gmail |
   | `DEFAULT_FROM_EMAIL` | `noreply@avnnexora.in` | Default "From" address in emails |
   | **File Storage (Cloudinary)** | | |
   | `CLOUDINARY_URL` | *(optional connection URL)* | e.g., `cloudinary://api_key:api_secret@cloud_name` (alternative to the three keys below) |
   | `CLOUDINARY_CLOUD_NAME` | *(your Cloudinary cloud name)* | Cloudinary cloud name from Dashboard |
   | `CLOUDINARY_API_KEY` | *(your Cloudinary API key)* | **Keep SECRET!** Cloudinary API key |
   | `CLOUDINARY_API_SECRET` | *(your Cloudinary API secret)* | **Keep SECRET!** Cloudinary API secret |
   | `CLOUDINARY_FOLDER_PREFIX` | `avn-nexora` | Folder prefix for product media and private 3D model assets |
   | **ClamAV Antivirus** | | |
   | `CLAMAV_ENABLED` | `False` | Set `True` only if private `clamd` service available |
   | `CLAMAV_HOST` | *(if enabled)* | ClamAV daemon host |
   | `CLAMAV_PORT` | `3310` | ClamAV daemon port |
   | **Analysis & Model Processing** | | |
   | `ANALYSIS_SOFT_TIME_LIMIT_SECONDS` | `60` | Soft timeout for 3D model analysis tasks |
   | `ANALYSIS_TIME_LIMIT_SECONDS` | `90` | Hard timeout for analysis (must be > soft limit) |
   | `MODEL_3MF_MAX_ENTRIES` | `256` | Max files in 3MF archive |
   | `MODEL_3MF_MAX_EXPANDED_BYTES` | `209715200` | Max 200MB uncompressed 3MF size |
   | `MODEL_3MF_MAX_COMPRESSION_RATIO` | `100.0` | Max compression ratio to prevent zip bombs |
   | **Payment Gateway (Razorpay)** | | |
   | `RAZORPAY_KEY_ID` | *(your Razorpay key ID)* | From Razorpay dashboard; use test keys for staging |
   | `RAZORPAY_KEY_SECRET` | *(your Razorpay key secret)* | **Keep SECRET!** |
   | `RAZORPAY_WEBHOOK_SECRET` | *(your Razorpay webhook secret)* | Webhook signature verification key |
   | **Logistics (Shiprocket)** | | |
   | `SHIPROCKET_EMAIL` | *(your Shiprocket email)* | Shiprocket API credentials (for Phase 2+) |
   | `SHIPROCKET_PASSWORD` | *(your Shiprocket password)* | **Keep SECRET!** |
   | `SHIPROCKET_WEBHOOK_TOKEN` | *(your Shiprocket webhook token)* | X-Api-Key for webhook verification |
   | **Observability** | | |
   | `SENTRY_DSN` | *(optional: Sentry error tracking)* | Error tracking and monitoring |
   | `LOG_LEVEL` | `INFO` | Python logging level (DEBUG, INFO, WARNING, ERROR) |

**Cost Estimate (Render Standard Tier):** Backend $12 + Frontend $12 + Celery $7 + PostgreSQL $15 + Redis $10 = **~$56/month**

---

## 3. Deploy the Celery & Analysis Workers (Paid Tier Only)

**Note:** Render's hobby tier does NOT support Background Workers. Upgrade to Standard or higher ($7+/month per worker).

### Default Celery Worker:

1. Click **New** → **Background Worker** → connect `Anugula98/avn-nexora`.
2. Configure:
   - **Name:** `avn-nexora-celery`
   - **Repository:** `Anugula98/avn-nexora` (Branch: `main`)
   - **Root Directory:** `backend`
   - **Start Command:** `celery -A config worker -Q celery -l INFO`
   - **Plan:** **Standard** ($7/month minimum)
   - **Region:** Same as backend & databases

3. **Environment Variables:** Copy ALL backend environment variables (from Section 2).

### Optional: Dedicated Analysis Worker (Phase 3+)

For heavy 3D model analysis, add a dedicated worker:

1. Click **New** → **Background Worker** → connect `Anugula98/avn-nexora`.
2. Configure:
   - **Name:** `avn-nexora-analysis-worker`
   - **Root Directory:** `backend`
   - **Start Command:** `celery -A config worker -Q analysis -l INFO --concurrency=1 --max-memory-per-child=524288 --time-limit=90 --soft-time-limit=60`
   - **Plan:** **Standard** ($7/month)

3. **Environment Variables:** Same as default Celery worker.

### Optional: Celery Beat Scheduler (Phase 3+)

For scheduled tasks (cleanup, quote expiration, printer maintenance):

1. Click **New** → **Background Worker** → connect `Anugula98/avn-nexora`.
2. Configure:
   - **Name:** `avn-nexora-celery-beat`
   - **Root Directory:** `backend`
   - **Start Command:** `celery -A config beat -l INFO --scheduler django_celery_beat.schedulers:DatabaseScheduler`
   - **Plan:** **Standard** ($7/month)
   - **Region:** Same as backend

3. **Environment Variables:** Same as default Celery worker.

**Note:** Only ONE Celery Beat instance should run at a time. Keep it on a single Standard worker.

---

## 4. Deploy the Frontend (Next.js via `frontend/Dockerfile`)

`frontend/Dockerfile` sets `HOSTNAME=0.0.0.0` so Next.js standalone binds properly behind Render's proxy.

`frontend/Dockerfile` sets `HOSTNAME=0.0.0.0` so Next.js standalone binds properly behind Render's proxy.

### Frontend Deployment Steps:

1. Click **New** → **Web Service** → connect `Anugula98/avn-nexora`.
2. Configure:
   - **Name:** `avn-nexora-frontend`
   - **Repository:** `Anugula98/avn-nexora` (Branch: `main`)
   - **Runtime:** `Docker` 
   - **Dockerfile Path:** `frontend/Dockerfile`
   - **Docker Build Context:** `frontend`
   - **Plan:** **Hobby** ($7/month) or **Standard** ($12/month+)
   - **Region:** Same as backend services

3. **Environment Variables (Frontend):**
   
   | Variable | Value | Notes |
   | --- | --- | --- |
   | `NEXT_PUBLIC_API_URL` | `https://avn-nexora-backend.onrender.com/api/v1` | Public API endpoint (used by browser) |
   | `INTERNAL_API_URL` | `https://avn-nexora-backend.onrender.com/api/v1` | Server-side API endpoint (used by Next.js SSR) |
   | `NEXT_PUBLIC_SITE_URL` | `https://avn-nexora-frontend.onrender.com` | Frontend public URL |
   | `NEXT_PUBLIC_ENVIRONMENT` | `production` | Environment identifier |

---

## 5. Post-Deploy Verification

---

## 5. Post-Deploy Verification

### Health Checks (5 min after deployment):

- **Backend Root:** `https://avn-nexora-backend.onrender.com/` → `200 OK` JSON response
- **Backend Health:** `https://avn-nexora-backend.onrender.com/healthz` → `200 OK` (service status)
- **Backend Readiness:** `https://avn-nexora-backend.onrender.com/readyz` → `200 OK` (database ready)
- **API Docs:** `https://avn-nexora-backend.onrender.com/api/docs/` → Interactive Swagger UI
- **Frontend Shop:** `https://avn-nexora-frontend.onrender.com/shop` → Renders product listing

### Core Features Verification:

| Feature | URL | Expected | Phase |
| --- | --- | --- | --- |
| Home Page | `/` | Landing page, login | Phase 1 |
| Product Shop | `/shop` | Product listing, filters | Phase 1 |
| Custom Printing | `/custom-print` | 3D model upload, pricing | Phase 3 |
| Personalised Products | `/personalised` | Customization options | Phase 3 |
| Quotes | `/quotes` | Quote management | Phase 3 |
| Admin Dashboard | `/admin` | Settings, users, orders | Phase 1 |
| Manufacturing Console | `/admin/manufacturing` | Printer jobs, materials | Phase 4 |
| B2B Portal | `/b2b` | Business registration, GSTIN | Phase 5 |
| Support Portal | `/support` | Tickets, knowledge base | Phase 5 |
| Legal Pages | `/legal/terms` | T&C, Privacy, Shipping | Phase 6 |
| Sitemap | `/sitemap.xml` | XML sitemap for SEO | Phase 6 |

### Critical Configuration Before Accepting Real Payments:

1. **Update Seller Settings:**
   - Go to Django Admin → `SellerSettings` or visit `/api/v1/admin/seller-settings/`
   - Set business name, address, GST number, PAN
   - Configure tax rates for GST (5%, 12%, 18%, 28% applicable)
   - **Have a tax professional review before issuing invoices**

2. **Configure Return Policy:**
   - Django Admin → `ReturnPolicySettings`
   - Set return window (days), refund conditions, shipping responsibility
   - **Legal review required before going live**

3. **Setup Printing (if offering custom prints - Phase 3):**
   - Register printer via `/api/v1/manufacturing/printers/` (e.g., Bambu Lab H2D)
   - Define build volumes, nozzle sizes, supported materials
   - Register material spools via `/api/v1/manufacturing/spools/`
   - Publish a `PricingConfigVersion` via `/api/v1/pricing/admin/versions/`
   - `seed_printing_options` task is blocked in production

4. **Enable Payment Processing (Phase 2):**
   - Ensure `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` are set to **production keys** (not test keys)
   - Ensure `RAZORPAY_WEBHOOK_SECRET` is configured for signature verification
   - Test a small payment ($0.01) end-to-end before large purchases
   - Webhooks must be accessible at `https://avn-nexora-backend.onrender.com/api/v1/webhooks/razorpay/`

5. **Enable Logistics (if shipping - Phase 2):**
   - Configure `SHIPROCKET_EMAIL`, `SHIPROCKET_PASSWORD`, and webhook token
   - Test shipment creation and tracking before go-live

6. **B2B & Support (Phase 5):**
   - Set `SUPPORT_INBOUND_WEBHOOK_SECRET` for inbound email routing
   - Configure `TicketAssignmentRule`, `CannedReply`, and `HelpArticle` entries
   - Keep `Organisation.credit_terms_enabled = False` by default (enable per verified organisation)

7. **MFA & Security (Phase 6 - Hardening):**
   - Ensure all staff in Super Admin, Finance, Order Manager, Quotation Manager, and Support Agent roles have TOTP MFA enrolled
   - Set `SENTRY_DSN` for error tracking and alerting
   - Seed legal templates via `/api/v1/cms/admin/legal/seed/` and have legal review

---

## 6. Troubleshooting Common Issues

### "Service failing to build/deploy"
- Check the **Logs** tab in Render Dashboard
- Ensure all required environment variables are set
- Verify Dockerfile paths are correct
- Ensure Docker images build locally: `docker build -f backend/Dockerfile backend/`

### "Database connection refused"
- Verify `DATABASE_URL` is set and uses the **internal** URL (not external)
- Ensure PostgreSQL service is in **Running** state
- Check if database migrations ran: `python manage.py migrate --noinput` (auto-runs in Dockerfile)

### "Redis connection refused"
- Verify `REDIS_URL` is set and uses the **internal** URL
- Ensure Redis service is in **Running** state
- Check if `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` are both set to Redis URL

### "Frontend can't reach backend API"
- Verify backend service is **Running** and healthy
- Check `NEXT_PUBLIC_API_URL` matches the actual backend URL
- Ensure CORS is configured: `CORS_ALLOWED_ORIGINS` must include frontend URL
- Check browser console for CORS errors

### "Celery tasks not processing"
- Ensure Celery worker is in **Running** state
- Verify `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` are set
- Check worker logs for task errors
- If using hobby tier, workers are not supported (upgrade to Standard)

### "File uploads failing (Cloudinary)"
- Verify Cloudinary credentials are correct: `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` (or `CLOUDINARY_URL`)
- Ensure your Cloudinary account is active and within quota/file size limits
- Check `CLOUDINARY_FOLDER_PREFIX` matches your intended environment folder

---

## 7. Scaling & Maintenance

### Scaling Up:
- **Increase Web Service Memory:** Render Dashboard → Service → Plan → upgrade to Higher Tier
- **Add More Celery Workers:** Create additional Background Worker services pointing to same DB/Redis
- **Database Scaling:** PostgreSQL can be resized, but requires brief downtime

### Monitoring:
- Monitor service health via Render Dashboard metrics
- Set up alerts for failed deployments or service crashes
- Review logs regularly for errors
- Track database connection pool usage

### Backups:
- Render's PostgreSQL includes **automated daily backups** (7-day retention for paid plans)
- Test backup restoration regularly
- For critical data, download backups to local storage

### Manual Backup Restoration:
```bash
# Dump current database (local)
pg_dump postgres://user:pass@hostname/dbname > backup.sql

# Download from Render (requires pg_dump installed)
pg_dump $(echo $DATABASE_URL) > backup.sql

# Restore to Render PostgreSQL
psql $(echo $DATABASE_URL) < backup.sql
```

---

## 8. Cost Breakdown (Render.com pricing as of Dec 2026)

| Service | Hobby Tier | Standard Tier | Pro Tier |
| --- | --- | --- | --- |
| **Web Service (Backend)** | $7/mo | $12/mo | $25/mo |
| **Web Service (Frontend)** | $7/mo | $12/mo | $25/mo |
| **Background Worker (Celery)** | ❌ Not available | $7/mo | $15/mo |
| **PostgreSQL Database** | $7/mo | $15/mo | $100/mo |
| **Redis Cache** | $1/mo | $10/mo | $100/mo |
| **Total (Hobby)** | ❌ N/A (no workers) | — | — |
| **Total (Standard)** | — | **$56/mo** | — |
| **Total (Pro)** | — | — | **$265/mo** |

**Recommended:** Start with **Standard Tier** (~$56/month) for production use with Celery workers.

---

## 9. Deployment Checklist

Before going live:

- [ ] PostgreSQL & Redis services created and running
- [ ] All backend environment variables set (25+ required)
- [ ] Backend web service deployed and healthy (`/healthz` → 200 OK)
- [ ] Frontend web service deployed and accessible
- [ ] Celery worker deployed and processing tasks (if Standard+ tier)
- [ ] Seller settings configured and legally reviewed
- [ ] Payment gateway (Razorpay) set to production mode and tested
- [ ] Shipping provider (Shiprocket) configured and tested
- [ ] File uploads (Cloudinary) tested with real file
- [ ] All staff have MFA enabled
- [ ] Sentry/monitoring configured
- [ ] Database backups verified
- [ ] Run one test payment end-to-end
- [ ] Notify stakeholders of go-live

**Estimated Deployment Time:** 15-20 minutes (after preparation)

---

## 10. Getting Help

- **Render Support:** https://render.com/support
- **Django Docs:** https://docs.djangoproject.com/
- **Next.js Docs:** https://nextjs.org/docs
- **Celery Docs:** https://docs.celeryproject.io/
- **GitHub Issues:** https://github.com/Anugula98/avn-nexora/issues

---

**Last Updated:** December 2026 | **Status:** Production-Ready ✅

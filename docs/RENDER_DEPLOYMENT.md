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

## 2. Deploy the Backend (Django + Gunicorn)

1. Click **New** → **Web Service** → connect `Anugula98/avn-nexora` (`main` branch).
2. Configure:
   - **Name:** `avn-nexora-backend`
   - **Runtime:** `Python 3` (or `Docker` using `backend/Dockerfile`)
   - **Root Directory:** `backend`
   - **Build Command:**
     ```bash
     pip install . && python manage.py migrate --noinput
     ```
   - **Start Command:**
     ```bash
     gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 3
     ```
   - **Health Check Path:** `/healthz`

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
   | `S3_ENDPOINT_URL` | *(S3 / Cloudflare R2 endpoint URL for media)* |
   | `S3_ACCESS_KEY_ID` | *(S3 access key)* |
   | `S3_SECRET_ACCESS_KEY` | *(S3 secret key)* |
   | `S3_BUCKET_NAME` | `avn-nexora-media` |

---

## 3. Deploy the Celery Worker (Optional / Paid Tier)

1. Click **New** → **Background Worker** → connect `Anugula98/avn-nexora`.
2. Configure:
   - **Name:** `avn-nexora-celery`
   - **Root Directory:** `backend`
   - **Build Command:** `pip install .`
   - **Start Command:** `celery -A config worker -l INFO`
3. Copy the same `DJANGO_SETTINGS_MODULE`, `DJANGO_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, and `S3_*` environment variables from the backend service.

---

## 4. Deploy the Frontend (Next.js)

1. Click **New** → **Web Service** → connect `Anugula98/avn-nexora` (`main` branch).
2. Configure:
   - **Name:** `avn-nexora-frontend`
   - **Runtime:** `Node` (or `Docker` using `frontend/Dockerfile`)
   - **Root Directory:** `frontend`
   - **Build Command:**
     ```bash
     npm install && npm run build
     ```
   - **Start Command:**
     ```bash
     npm start
     ```

3. **Environment Variables (Frontend):**
   | Variable | Value |
   | --- | --- |
   | `NEXT_PUBLIC_API_URL` | `https://avn-nexora-backend.onrender.com/api/v1` |
   | `INTERNAL_API_URL` | `https://avn-nexora-backend.onrender.com/api/v1` |
   | `NEXT_PUBLIC_SITE_URL` | `https://avn-nexora-frontend.onrender.com` |

---

## 5. Production Notes

- **Cross-site session cookies:** Because `SESSION_COOKIE_SAMESITE = "Lax"` is configured in `backend/config/settings/base.py`, session cookies require the frontend and backend to share a top-level domain (e.g., `app.yourdomain.com` and `api.yourdomain.com`) or proxy `/api/*` through Next.js `rewrites()`.
- **Media persistence:** Render's local disk is ephemeral. Configure `S3_*` with AWS S3 or Cloudflare R2 so uploaded product images persist across deploys.
- **Verify deployment:**
  - Backend health: `https://avn-nexora-backend.onrender.com/healthz`
  - Backend readiness: `https://avn-nexora-backend.onrender.com/readyz`
  - OpenAPI docs: `https://avn-nexora-backend.onrender.com/api/docs/`
  - Frontend storefront: `https://avn-nexora-frontend.onrender.com/shop`

# Local Development Deployment Guide — AVN Nexora

**Purpose:** Set up AVN Nexora for local development with Docker Compose, database, Redis cache, and Celery workers running locally.

**Time to Setup:** ~15-20 minutes (including Docker image builds)

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Environment Setup](#environment-setup)
3. [Docker Compose Deployment](#docker-compose-deployment)
4. [Database Setup](#database-setup)
5. [Running Services](#running-services)
6. [Verification & Testing](#verification--testing)
7. [Stopping & Cleanup](#stopping--cleanup)
8. [Troubleshooting](#troubleshooting)

---

## Prerequisites

### Required Software:
- **Docker Desktop** (v20.10+) - https://www.docker.com/products/docker-desktop
  - Include Docker Compose v2.0+
  - Allocate at least 4GB RAM and 2 CPU cores
  
- **Git** (v2.30+) - https://git-scm.com/

- **Python 3.11+** (optional, for running commands outside Docker)

- **PostgreSQL Client** (optional, `psql` for manual DB connections)
  - Windows: https://www.postgresql.org/download/windows/
  - macOS: `brew install postgresql`
  - Linux: `sudo apt-get install postgresql-client`

### System Requirements:
- **Disk Space:** Minimum 10GB (for Docker images + database)
- **RAM:** Minimum 4GB available (preferably 8GB)
- **Network:** Local network access (localhost, 127.0.0.1)

---

## Environment Setup

### Step 1: Clone Repository

```bash
git clone https://github.com/Anugula98/avn-nexora.git
cd avn-nexora
```

### Step 2: Create `.env` File

Copy the example environment file and customize:

```bash
# Windows (PowerShell)
Copy-Item .env.example .env

# macOS/Linux
cp .env.example .env
```

### Step 3: Configure `.env` for Local Development

Edit `.env` with the following values:

```env
# Django Settings
DJANGO_SETTINGS_MODULE=config.settings.local
DJANGO_SECRET_KEY=django-insecure-local-dev-key-not-for-production-min-50-chars-long
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,host.docker.internal

# Database (PostgreSQL)
# Format: postgresql://username:password@host:port/dbname
DATABASE_URL=postgresql://avn_user:avn_password@db:5432/avn_nexora_dev
POSTGRES_USER=avn_user
POSTGRES_PASSWORD=avn_password
POSTGRES_DB=avn_nexora_dev
POSTGRES_HOST_AUTHENTICATION_METHOD=md5

# Redis Cache & Broker
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/1

# CORS & CSRF
CSRF_TRUSTED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000,http://host.docker.internal:3000
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000,http://host.docker.internal:3000

# Frontend URLs
NEXT_PUBLIC_SITE_URL=http://localhost:3000
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
INTERNAL_API_URL=http://backend:8000/api/v1

# Email (Console Backend - prints to stdout)
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
EMAIL_HOST=localhost
EMAIL_PORT=1025
EMAIL_USE_TLS=False

# File Storage (Local filesystem)
# Leave empty for local file storage in MEDIA_ROOT / PRIVATE_STORAGE_ROOT
CLOUDINARY_URL=
CLOUDINARY_CLOUD_NAME=
CLOUDINARY_API_KEY=
CLOUDINARY_API_SECRET=
CLOUDINARY_FOLDER_PREFIX=avn-nexora

# 3D Model Analysis
CLAMAV_ENABLED=False
ANALYSIS_SOFT_TIME_LIMIT_SECONDS=60
ANALYSIS_TIME_LIMIT_SECONDS=90
MODEL_3MF_MAX_ENTRIES=256
MODEL_3MF_MAX_EXPANDED_BYTES=209715200
MODEL_3MF_MAX_COMPRESSION_RATIO=100.0

# Payment Gateway (Test/Fake)
# Use test credentials for development
RAZORPAY_KEY_ID=rzp_test_<your test key id>
RAZORPAY_KEY_SECRET=<redacted in F4: set in .env>
RAZORPAY_WEBHOOK_SECRET=<redacted in F4: set in .env>
RAZORPAY_PAYMENT_PROVIDER=fake  # Use 'fake' for testing without real Razorpay calls

# Shipping Provider (Fake for local)
SHIPROCKET_EMAIL=test@example.com
SHIPROCKET_PASSWORD=testpassword
SHIPROCKET_WEBHOOK_TOKEN=test-webhook-token
SHIPROCKET_PROVIDER=fake  # Use 'fake' for testing

# Logging
LOG_LEVEL=INFO
SENTRY_DSN=  # Leave empty for local development

# Development Features
ENABLE_FAKE_PAYMENT_PROVIDER=True
ENABLE_DEBUG_TOOLBAR=True
ALLOW_INSECURE_COOKIES=True
```

### Step 4: Create `.env.local` for Frontend (Optional)

If running frontend outside Docker:

```bash
# frontend/.env.local
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_SITE_URL=http://localhost:3000
INTERNAL_API_URL=http://localhost:8000/api/v1
```

---

## Docker Compose Deployment

### Directory Structure:

```
avn-nexora/
├── docker-compose.yml          # Main orchestration file
├── docker-compose.override.yml # Local overrides (optional)
├── backend/
│   ├── Dockerfile
│   ├── manage.py
│   └── ...
├── frontend/
│   ├── Dockerfile
│   └── ...
└── .env                         # Environment variables
```

### Step 1: Review docker-compose.yml

The `docker-compose.yml` file defines:

```yaml
version: '3.8'

services:
  # PostgreSQL Database
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
      interval: 10s
      timeout: 5s
      retries: 5

  # Redis Cache & Broker
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

  # Django Backend (Gunicorn + Django)
  backend:
    build:
      context: backend
      dockerfile: Dockerfile
    command: >
      sh -c "python manage.py migrate &&
             python manage.py seed_printing_options &&
             gunicorn config.wsgi:application --bind 0.0.0.0:8000 --reload"
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - REDIS_URL=${REDIS_URL}
      - DJANGO_SETTINGS_MODULE=${DJANGO_SETTINGS_MODULE}
      - DJANGO_SECRET_KEY=${DJANGO_SECRET_KEY}
      - DJANGO_DEBUG=${DJANGO_DEBUG}
      - DJANGO_ALLOWED_HOSTS=${DJANGO_ALLOWED_HOSTS}
    volumes:
      - ./backend:/app
      - media_volume:/app/media
    ports:
      - "8000:8000"
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/healthz"]
      interval: 10s
      timeout: 5s
      retries: 5

  # Celery Worker
  celery:
    build:
      context: backend
      dockerfile: Dockerfile
    command: celery -A config worker -Q celery -l INFO
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - REDIS_URL=${REDIS_URL}
      - CELERY_BROKER_URL=${CELERY_BROKER_URL}
      - CELERY_RESULT_BACKEND=${CELERY_RESULT_BACKEND}
    volumes:
      - ./backend:/app
      - media_volume:/app/media
    depends_on:
      - backend
      - redis
      - db

  # Celery Beat (Scheduler)
  celery-beat:
    build:
      context: backend
      dockerfile: Dockerfile
    command: celery -A config beat -l INFO --scheduler django_celery_beat.schedulers:DatabaseScheduler
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - REDIS_URL=${REDIS_URL}
      - CELERY_BROKER_URL=${CELERY_BROKER_URL}
      - CELERY_RESULT_BACKEND=${CELERY_RESULT_BACKEND}
    volumes:
      - ./backend:/app
    depends_on:
      - backend
      - redis
      - db

  # Next.js Frontend
  frontend:
    build:
      context: frontend
      dockerfile: Dockerfile
    environment:
      - NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}
      - INTERNAL_API_URL=${INTERNAL_API_URL}
      - NEXT_PUBLIC_SITE_URL=${NEXT_PUBLIC_SITE_URL}
    volumes:
      - ./frontend:/app
      - /app/.next
    ports:
      - "3000:3000"
    depends_on:
      - backend
    command: npm run dev

volumes:
  postgres_data:
  media_volume:
```

### Step 2: Build Images

```bash
# Build all Docker images
docker-compose build

# Or build specific service
docker-compose build backend
docker-compose build frontend
```

**Expected Output:**
```
Building backend
...
Building frontend
...
Successfully built abc123def456
Successfully built xyz789mnop123
```

---

## Running Services

### Start All Services:

```bash
# Start in foreground (logs visible in terminal)
docker-compose up

# Or start in background (detached mode)
docker-compose up -d

# View logs after detaching
docker-compose logs -f backend
docker-compose logs -f celery
docker-compose logs -f frontend
```

### Wait for Services to Be Ready:

After `docker-compose up`, wait for health checks to pass:

```
db is up-and-running
redis is up-and-running
backend: Starting development server
celery: Ready to accept tasks!
frontend: Ready in 2.3s
```

**Typical startup time:** 30-60 seconds

### Individual Service Startup:

```bash
# Start only backend & database
docker-compose up db backend

# Start only frontend
docker-compose up frontend

# Start only Celery workers
docker-compose up celery celery-beat
```

---

## Database Setup

### Step 1: Run Migrations

Migrations run automatically on `docker-compose up`, but you can run them manually:

```bash
docker-compose exec backend python manage.py migrate
```

### Step 2: Create Superuser (Admin)

```bash
docker-compose exec backend python manage.py createsuperuser
```

**Prompts:**
```
Username: admin
Email: admin@avnnexora.in
Password: (enter your password)
Password (again): (confirm)
```

### Step 3: Seed Initial Data

```bash
# Seed printing options
docker-compose exec backend python manage.py seed_printing_options

# Create test products
docker-compose exec backend python manage.py create_test_products

# Create test orders
docker-compose exec backend python manage.py create_test_orders
```

### Step 4: Access Django Admin

1. Open browser → `http://localhost:8000/admin`
2. Login with superuser credentials created above
3. Navigate to manage users, products, orders, etc.

---

## Verification & Testing

### Health Checks:

```bash
# Backend API
curl http://localhost:8000/healthz
# Expected: {"status": "ok"}

# Frontend
curl http://localhost:3000
# Expected: HTML content

# Redis
docker-compose exec redis redis-cli ping
# Expected: PONG

# Database
docker-compose exec db psql -U avn_user -d avn_nexora_dev -c "SELECT version();"
```

### API Testing:

```bash
# List products
curl http://localhost:8000/api/v1/products/

# Create test order
curl -X POST http://localhost:8000/api/v1/orders/ \
  -H "Content-Type: application/json" \
  -d '{"customer_email": "test@example.com", "items": [{"product_id": 1, "quantity": 1}]}'

# Check Celery tasks
curl http://localhost:8000/api/v1/admin/tasks/
```

### Frontend Testing:

```bash
# Navigate to storefront
http://localhost:3000/shop

# Test custom printing upload
http://localhost:3000/custom-print

# Test admin dashboard
http://localhost:3000/admin
```

### Celery Task Testing:

```bash
# List active tasks
docker-compose exec celery celery -A config inspect active

# Monitor task events (in separate terminal)
docker-compose exec celery celery -A config events

# Trigger a test task
curl -X POST http://localhost:8000/api/v1/admin/test-task/
```

---

## Common Development Workflows

### Reloading Backend Code:

Changes in `backend/` directory are automatically picked up (thanks to `--reload` flag in Gunicorn).

If models changed:
```bash
docker-compose exec backend python manage.py makemigrations
docker-compose exec backend python manage.py migrate
docker-compose exec backend python manage.py runserver 0.0.0.0:8000
```

### Reloading Frontend Code:

Changes in `frontend/` directory are automatically hot-reloaded by Next.js dev server.

### Running Django Shell:

```bash
docker-compose exec backend python manage.py shell

# In shell:
from shop.models import Product
Product.objects.count()
```

### Running Tests:

```bash
# Backend tests
docker-compose exec backend python manage.py test

# Specific test suite
docker-compose exec backend python manage.py test shop.tests

# Frontend tests
docker-compose exec frontend npm test

# Run with coverage
docker-compose exec backend coverage run --source='.' manage.py test
docker-compose exec backend coverage report
```

### Database Access (psql):

```bash
# Connect to PostgreSQL directly
docker-compose exec db psql -U avn_user -d avn_nexora_dev

# Or from local machine (if psql installed)
psql postgresql://avn_user:avn_password@localhost:5432/avn_nexora_dev
```

### Viewing Logs:

```bash
# All services
docker-compose logs

# Specific service
docker-compose logs backend
docker-compose logs celery
docker-compose logs -f frontend  # Follow logs

# Last 100 lines
docker-compose logs --tail=100 backend

# Real-time logs
docker-compose logs -f
```

---

## Stopping & Cleanup

### Stop Services (keep data):

```bash
# Stop all services
docker-compose stop

# Stop specific service
docker-compose stop backend

# Resume stopped services
docker-compose start
```

### Stop & Remove Containers (keep volumes):

```bash
docker-compose down
```

### Full Cleanup (remove everything including volumes):

```bash
docker-compose down -v

# This removes:
# - All containers
# - All volumes (DATABASE WILL BE LOST!)
# - Networks
```

### Remove Only Image Cache:

```bash
docker-compose down --rmi all
```

---

## Troubleshooting

### "Port 8000 already in use"

```bash
# Find process using port 8000
# Windows:
netstat -ano | findstr :8000
taskkill /PID <PID> /F

# macOS/Linux:
lsof -i :8000
kill -9 <PID>

# Or change port in docker-compose.yml:
ports:
  - "8001:8000"  # Use 8001 instead
```

### "Database connection refused"

```bash
# Check if db service is running
docker-compose ps

# View db logs
docker-compose logs db

# Restart database
docker-compose restart db

# Wait for health check
docker-compose up db
# Wait for "database system is ready to accept connections"
```

### "Redis connection refused"

```bash
# Check if redis service is running
docker-compose ps redis

# Restart redis
docker-compose restart redis

# Test redis connection
docker-compose exec redis redis-cli ping
```

### "Frontend can't reach backend"

```bash
# Check if backend is running
docker-compose ps backend

# Check CORS configuration in .env
# Should have: CORS_ALLOWED_ORIGINS=http://localhost:3000,...

# Restart both services
docker-compose restart backend frontend

# Check browser console for CORS errors (F12 → Console tab)
```

### "Celery tasks not running"

```bash
# Check if celery worker is running
docker-compose ps celery

# View celery logs
docker-compose logs celery

# Monitor tasks in real-time
docker-compose exec celery celery -A config events

# Check task queue
docker-compose exec celery celery -A config inspect active
```

### "Out of disk space"

```bash
# Check Docker disk usage
docker system df

# Clean up unused volumes
docker volume prune

# Clean up unused images
docker image prune

# Full cleanup (warning: removes all docker data)
docker system prune -a --volumes
```

### "Permission denied" errors

```bash
# macOS/Linux: grant permissions to docker.sock
sudo chmod 666 /var/run/docker.sock

# Or add user to docker group
sudo usermod -aG docker $USER
newgrp docker
```

### "Service keeps restarting"

```bash
# View service logs
docker-compose logs <service-name>

# Check health status
docker-compose ps

# Increase timeout in docker-compose.yml:
healthcheck:
  timeout: 10s  # increase from 5s
```

---

## Performance Tips

### Allocate More Resources:
1. Docker Desktop → Preferences → Resources
2. Set CPUs: 4+
3. Set Memory: 8GB+
4. Set Swap: 2GB+

### Use `.dockerignore`:
```
node_modules
.git
.pytest_cache
*.pyc
__pycache__
venv
.env.local
```

### Use BuildKit for Faster Builds:
```bash
export DOCKER_BUILDKIT=1
docker-compose build
```

### Cache Dependencies:
In `Dockerfile`:
```dockerfile
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
```

---

## Development Cheat Sheet

| Task | Command |
| --- | --- |
| Start all services | `docker-compose up` |
| Stop services | `docker-compose stop` |
| Remove everything | `docker-compose down -v` |
| View logs | `docker-compose logs -f` |
| Run migrations | `docker-compose exec backend python manage.py migrate` |
| Create superuser | `docker-compose exec backend python manage.py createsuperuser` |
| Run tests | `docker-compose exec backend python manage.py test` |
| Backend shell | `docker-compose exec backend python manage.py shell` |
| Access database | `docker-compose exec db psql -U avn_user -d avn_nexora_dev` |
| Monitor Celery | `docker-compose exec celery celery -A config events` |
| View service logs | `docker-compose logs <service-name>` |
| Rebuild images | `docker-compose build --no-cache` |
| List services | `docker-compose ps` |
| Execute command | `docker-compose exec <service> <command>` |

---

## Next Steps

1. ✅ Follow setup steps above
2. ✅ Run `docker-compose up`
3. ✅ Create superuser and login to admin
4. ✅ Seed test data
5. ✅ Access frontend at http://localhost:3000
6. ✅ Make code changes and see hot-reload
7. ✅ Run tests: `docker-compose exec backend python manage.py test`
8. ✅ Ready to develop!

---

**Last Updated:** December 2026 | **Status:** Development Ready ✅

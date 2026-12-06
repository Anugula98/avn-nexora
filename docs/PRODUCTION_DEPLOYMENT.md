# Production Deployment Guide — AVN Nexora

**Status:** ✅ Production-Ready | **Last Updated:** December 2026 | **Version:** 1.0

**Deployment Platforms Supported:**
- AWS Elastic Beanstalk (Recommended)
- Render.com (Managed PaaS)
- DigitalOcean App Platform
- Google Cloud Run
- Self-hosted Kubernetes

**Estimated Deployment Time:** 2-4 hours (after preparation)
**Estimated Monthly Cost:** $500-1,500 (varies by platform and scale)

---

## Table of Contents

1. [Pre-Deployment Checklist](#pre-deployment-checklist)
2. [Architecture Overview](#architecture-overview)
3. [Platform Selection](#platform-selection)
4. [Core Infrastructure](#core-infrastructure)
5. [Deployment Steps](#deployment-steps)
6. [Configuration & Secrets](#configuration--secrets)
7. [Database Setup](#database-setup)
8. [Monitoring & Logging](#monitoring--logging)
9. [Payment Gateway Integration](#payment-gateway-integration)
10. [Backup & Disaster Recovery](#backup--disaster-recovery)
11. [Scaling & Maintenance](#scaling--maintenance)
12. [Post-Deployment](#post-deployment)
13. [Troubleshooting](#troubleshooting)

---

## Pre-Deployment Checklist

### Infrastructure Team:
- [ ] Cloud account created and configured (AWS/GCP/DO/Azure)
- [ ] VPC/Network security groups configured
- [ ] SSL/TLS certificates obtained (or auto-managed)
- [ ] Domain registered and DNS configured
- [ ] Load balancer configured
- [ ] Database backup strategy defined
- [ ] Monitoring/alerting infrastructure set up

### Backend Team:
- [ ] Code reviewed and tested
- [ ] All migrations tested on production schema
- [ ] Environment variables documented
- [ ] Secrets securely generated and stored
- [ ] Health check endpoints verified (`/healthz`, `/readyz`)
- [ ] API documentation updated

### QA Team:
- [ ] All acceptance tests passed
- [ ] Load testing completed (target: 1,000 req/sec)
- [ ] Database backup/restore tested
- [ ] Failover procedures tested
- [ ] Security scanning completed
- [ ] Payment flow end-to-end tested

### Security Team:
- [ ] Security audit completed
- [ ] SSL/TLS certificate validation
- [ ] Secrets management reviewed
- [ ] Database encryption enabled
- [ ] Network security groups verified
- [ ] API rate limiting configured
- [ ] DDoS protection enabled

### Operations Team:
- [ ] Runbook reviewed and updated
- [ ] On-call procedures established
- [ ] Escalation paths defined
- [ ] Incident response procedures documented
- [ ] Monitoring dashboards created
- [ ] Alert thresholds set

### Business/Product:
- [ ] Go-live date confirmed
- [ ] Stakeholder communication plan ready
- [ ] Customer notification templates prepared
- [ ] Seller settings reviewed by legal
- [ ] Payment provider account verified
- [ ] Shipping provider account verified
- [ ] Support team trained

---

## Architecture Overview

### Production Architecture Diagram:

```
┌──────────────────────────────────────────────────────────────┐
│                       Internet / CDN                          │
└────────────────────────┬─────────────────────────────────────┘
                         │
                    ┌────▼────┐
                    │ Domain   │
                    │ (api.*)  │
                    └────┬────┘
                         │
        ┌────────────────┴────────────────┐
        │                                 │
    ┌───▼────┐                      ┌────▼────┐
    │  CDN   │                      │ Load    │
    │(images)│                      │Balancer │
    └────────┘                      └────┬────┘
                                        │
        ┌───────────────────────────────┼───────────────────────────────┐
        │                               │                               │
   ┌────▼─────┐                   ┌────▼─────┐                   ┌────▼─────┐
   │ Backend  │                   │ Backend  │                   │ Backend  │
   │Instance 1│                   │Instance 2│                   │Instance 3│
   │(Django)  │                   │(Django)  │                   │(Django)  │
   └────┬─────┘                   └────┬─────┘                   └────┬─────┘
        │                              │                              │
        └──────────────────────────────┼──────────────────────────────┘
                                       │
            ┌──────────────────────────┼──────────────────────────┐
            │                          │                          │
        ┌───▼────┐                ┌────▼────┐              ┌─────▼─────┐
        │PostgreSQL               │Redis    │              │Cloudinary │
        │Database                 │Cache &  │              │Media &    │
        │(Multi-AZ)               │Broker   │              │Storage    │
        │• Daily backups          └────┬────┘              └─────────┘
        │• Point-in-time recovery  │
        │• Read replicas (optional)└─────────────────┐
        └────────────────────────┐                   │
                                 │          ┌────────▼────────┐
                                 │          │  Celery Workers │
                                 │          │  (Background     │
                                 │          │   Tasks)         │
                                 │          │                  │
                                 │          │  • 3D Analysis   │
                                 │          │  • Email         │
                                 │          │  • Reports       │
                                 │          │  • Webhooks      │
                                 │          └──────────────────┘
                                 │
                        ┌────────▼─────────┐
                        │  Monitoring &    │
                        │  Logging         │
                        │  • Datadog       │
                        │  • CloudWatch    │
                        │  • Sentry        │
                        └──────────────────┘
```

### Component Responsibilities:

| Component | Role | Count | Uptime SLA |
| --- | --- | --- | --- |
| Load Balancer | Traffic distribution, SSL/TLS termination | 1 | 99.9% |
| Backend (Gunicorn) | Django application server | 3+ | 99.95% |
| PostgreSQL | Persistent data store | 1 primary + 1 standby | 99.95% |
| Redis | Cache, message broker | 1 primary + 1 replica | 99.9% |
| Celery Worker | Background jobs | 2+ | 99.5% |
| Cloudinary | File uploads, media, 3D assets | Managed | 99.99% |
| CDN | Static assets, images | Managed | 99.9% |
| DNS | Domain routing | Managed | 99.99% |

---

## Platform Selection

### AWS Elastic Beanstalk (Recommended)

**Best for:** Enterprise, high-traffic, mission-critical

**Pros:**
- Fully managed infrastructure
- Auto-scaling built-in
- Integrated monitoring (CloudWatch)
- RDS for managed PostgreSQL
- Cloudinary for media & file storage
- Multi-AZ high availability
- Extensive documentation

**Cons:**
- Higher cost ($500-1,500/month)
- Steeper learning curve
- Vendor lock-in

**Setup Time:** 2-3 hours

**Monthly Cost Estimate:**
- Application: $50-100 (auto-scaling instances)
- Database (RDS): $200-300
- Cache (ElastiCache): $50-100
- Storage (Cloudinary): $0-45 (free tier or Plus plan)
- Load Balancer: $50-100
- Networking/Data transfer: $50-100
- **Total: $420-750/month**

---

### Render.com (Managed PaaS)

**Best for:** Startups, rapid deployment, simplicity

**Pros:**
- Easiest deployment (5 minutes)
- Native Docker support
- PostgreSQL managed
- Redis managed
- Cheap for small scale ($50-150/month)
- Good documentation

**Cons:**
- Limited customization
- Smaller ecosystem
- Potential vendor lock-in
- Performance not as proven at scale

**Setup Time:** 15-20 minutes

**Monthly Cost Estimate:**
- Backend: $12-25
- Frontend: $12-25
- Celery Worker: $7-15
- Database: $15-50
- Cache: $10-30
- **Total: $56-145/month**

See [RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md) for detailed instructions.

---

### DigitalOcean App Platform

**Best for:** Small-medium businesses, cost-conscious teams

**Pros:**
- Simple deployment
- Good balance of price and features
- Droplet flexibility
- Database backups included
- Good documentation

**Cons:**
- Smaller ecosystem than AWS
- Less automation than Render
- Support team smaller

**Setup Time:** 1-2 hours

**Monthly Cost Estimate:**
- App Platform: $12-25 per app
- Database: $60-100
- Droplets (if needed): $5-20 each
- Object Storage: $5-10
- **Total: $150-300/month**

---

### Google Cloud Run (Serverless)

**Best for:** Spiky traffic patterns, rapid scaling

**Pros:**
- Serverless (pay per request)
- Automatic scaling
- Good for API services
- Integrated monitoring

**Cons:**
- Not ideal for long-running tasks
- Stateless only
- Complex cold starts

**Setup Time:** 2-3 hours

**Monthly Cost Estimate:** $300-600 (highly variable)

---

## Core Infrastructure

### Database: PostgreSQL 16

**Recommended Configuration:**

```yaml
Version: PostgreSQL 16
Storage: 500GB (expandable)
Instance Type: db.t3.large (2 vCPU, 8GB RAM) for production
Multi-AZ: Yes (for high availability)
Backup:
  - Automated daily backups: 7-day retention
  - Point-in-time recovery: 7 days
  - Manual backup: Before each major deployment
Replication:
  - Read replica: 1 (for reporting/analytics)
  - Failover replica: 1 (Multi-AZ)
Security:
  - Encryption at rest: Yes (AES-256)
  - Encryption in transit: Yes (SSL/TLS)
  - Private subnet: Yes
  - Security group: Restricted to backend IPs only
```

**Initial Setup:**

```sql
-- Create database
CREATE DATABASE avn_nexora_prod;

-- Create application user
CREATE USER avn_app WITH PASSWORD 'strong_random_password_min_32_chars';

-- Grant privileges
GRANT CONNECT ON DATABASE avn_nexora_prod TO avn_app;
GRANT USAGE ON SCHEMA public TO avn_app;
GRANT CREATE ON SCHEMA public TO avn_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO avn_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO avn_app;

-- Create extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "jsonb_plpython3u";
```

---

## Deployment Steps

(Continued in next section due to length...)

### Step 1: Prepare Code

```bash
# Check out code
git clone https://github.com/Anugula98/avn-nexora.git
cd avn-nexora
git checkout main
git pull origin main

# Tag release
git tag -a v1.0.0 -m "Production release v1.0.0"
git push origin v1.0.0

# Build Docker images
docker build -f backend/Dockerfile -t avn-nexora-backend:v1.0.0 backend/
docker build -f frontend/Dockerfile -t avn-nexora-frontend:v1.0.0 frontend/

# Push to registry (AWS ECR, Docker Hub, etc.)
docker tag avn-nexora-backend:v1.0.0 registry.example.com/avn-nexora-backend:v1.0.0
docker push registry.example.com/avn-nexora-backend:v1.0.0
```

### Step 2: Provision Infrastructure

```bash
# Create VPC and security groups
# Create load balancer
# Create PostgreSQL database
# Create Redis cluster
# Configure Cloudinary account & API credentials
# Configure DNS records
```

### Step 3: Deploy Databases

```bash
# PostgreSQL setup (commands above)
# Run migrations
docker run --rm \
  -e DATABASE_URL="postgresql://user:pass@host/dbname" \
  registry.example.com/avn-nexora-backend:v1.0.0 \
  python manage.py migrate --noinput

# Seed initial data
docker run --rm \
  -e DATABASE_URL="postgresql://user:pass@host/dbname" \
  registry.example.com/avn-nexora-backend:v1.0.0 \
  python manage.py seed_printing_options
```

### Step 4: Deploy Backend Services

```bash
# Using AWS Elastic Beanstalk
eb create avn-nexora-backend \
  --instance-type t3.medium \
  --scale 3 \
  --envvars DJANGO_SETTINGS_MODULE=config.settings.production,...

# Or using Kubernetes
kubectl create namespace production
kubectl apply -f backend-deployment.yaml -n production
kubectl apply -f backend-service.yaml -n production
```

### Step 5: Deploy Frontend

```bash
# Using Elastic Beanstalk or Render
eb create avn-nexora-frontend \
  --instance-type t3.small \
  --scale 2 \
  --envvars NEXT_PUBLIC_API_URL=https://api.avnnexora.com,...
```

### Step 6: Deploy Workers

```bash
# Celery worker
eb create avn-nexora-worker \
  --instance-type t3.small \
  --scale 1 \
  -c celery-worker-config.yml

# Celery beat (scheduler)
eb create avn-nexora-beat \
  --instance-type t3.nano \
  --scale 1
```

---

## Configuration & Secrets

### Environment Variables (Production):

```env
# Django Settings
DJANGO_SETTINGS_MODULE=config.settings.production
DJANGO_SECRET_KEY=<generate-with-openssl-rand-hex-25>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=api.avnnexora.com,www.avnnexora.com
DJANGO_LOG_LEVEL=INFO

# Database (use managed service)
DATABASE_URL=postgresql://user:password@db-prod.amazonaws.com/avn_nexora_prod

# Redis
REDIS_URL=redis://redis-prod.amazonaws.com:6379/0
CELERY_BROKER_URL=redis://redis-prod.amazonaws.com:6379/0
CELERY_RESULT_BACKEND=redis://redis-prod.amazonaws.com:6379/1

# CORS & CSRF
CSRF_TRUSTED_ORIGINS=https://www.avnnexora.com,https://admin.avnnexora.com
CORS_ALLOWED_ORIGINS=https://www.avnnexora.com
SECURE_HSTS_SECONDS=31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS=True
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True

# URLs
NEXT_PUBLIC_SITE_URL=https://www.avnnexora.com
NEXT_PUBLIC_API_URL=https://api.avnnexora.com/api/v1
INTERNAL_API_URL=https://api.avnnexora.com/api/v1

# Email
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=noreply@avnnexora.in
EMAIL_HOST_PASSWORD=<app-specific-password>
DEFAULT_FROM_EMAIL=noreply@avnnexora.in

# Cloudinary File Storage
CLOUDINARY_URL=cloudinary://<API_KEY>:<API_SECRET>@<CLOUD_NAME>
CLOUDINARY_CLOUD_NAME=<CLOUD_NAME>
CLOUDINARY_API_KEY=<API_KEY>
CLOUDINARY_API_SECRET=<API_SECRET>
CLOUDINARY_FOLDER_PREFIX=avn-nexora-prod

# Payment Gateway (Razorpay PRODUCTION KEYS)
RAZORPAY_KEY_ID=rzp_live_<production-key-id>
RAZORPAY_KEY_SECRET=<production-key-secret>
RAZORPAY_WEBHOOK_SECRET=<production-webhook-secret>

# Shipping (Shiprocket PRODUCTION)
SHIPROCKET_EMAIL=<your-email@company.com>
SHIPROCKET_PASSWORD=<production-password>
SHIPROCKET_WEBHOOK_TOKEN=<production-webhook-token>

# 3D Model Processing
ANALYSIS_SOFT_TIME_LIMIT_SECONDS=60
ANALYSIS_TIME_LIMIT_SECONDS=90
MODEL_3MF_MAX_ENTRIES=256
MODEL_3MF_MAX_EXPANDED_BYTES=209715200

# Monitoring
SENTRY_DSN=https://<key>@sentry.io/<project-id>
LOG_LEVEL=INFO

# Security & Compliance
SECURE_SSL_REDIRECT=True
SECURE_PROXY_SSL_HEADER=HTTP_X_FORWARDED_PROTO,https
ALLOWED_HOSTS=api.avnnexora.com
X_FRAME_OPTIONS=DENY
SECURE_BROWSER_XSS_FILTER=True
SECURE_CONTENT_SECURITY_POLICY=True
```

### Secrets Management:

**Using AWS Secrets Manager:**

```bash
# Create secret
aws secretsmanager create-secret \
  --name avn-nexora/prod/django-secret-key \
  --secret-string "$(openssl rand -hex 25)"

# Create all secrets
aws secretsmanager create-secret --name avn-nexora/prod/database-password --secret-string "<password>"
aws secretsmanager create-secret --name avn-nexora/prod/email-password --secret-string "<password>"
aws secretsmanager create-secret --name avn-nexora/prod/razorpay-keys --secret-string '{"key_id":"...","key_secret":"...","webhook_secret":"..."}'
```

**Rotation Policy:**
- Database password: Every 90 days
- API keys: Every 90 days
- Webhook secrets: Manually + on key rotation
- SSL certificates: Auto-renew 30 days before expiry

---

## Database Setup

### Initial Schema:

```bash
# Run migrations
python manage.py migrate --noinput

# Create superuser
python manage.py createsuperuser --noinput \
  --username admin \
  --email admin@avnnexora.in

# Seed initial data
python manage.py seed_printing_options
```

### Backup Procedures:

```bash
# Automated backups (via RDS)
# - Daily snapshot at 2 AM UTC
# - 7-day retention
# - Automated failover to standby

# Manual backup before deployment
aws rds create-db-snapshot \
  --db-instance-identifier avn-nexora-prod \
  --db-snapshot-identifier avn-nexora-prod-backup-$(date +%Y%m%d)

# Point-in-time restore
aws rds restore-db-instance-from-db-snapshot \
  --db-instance-identifier avn-nexora-prod-restore \
  --db-snapshot-identifier avn-nexora-prod-backup-20261207
```

---

## Monitoring & Logging

### CloudWatch/Datadog Dashboards:

**Key Metrics:**
- Request latency (p50, p95, p99)
- Error rate (%)
- Database connection pool usage
- CPU utilization
- Memory usage
- Disk usage
- Network I/O
- Payment processing latency
- Celery task queue depth

**Alerts:**
- Error rate > 1% → Alert
- Request latency > 500ms → Alert
- Database CPU > 80% → Alert
- Storage > 80% → Alert
- Failed payments → Alert

### Logging:

```bash
# Application logs → CloudWatch
# Database slow query log → CloudWatch
# Access logs → object/archive storage
# Error tracking → Sentry
```

---

(Continued with sections 9-13...)

**Last Updated:** December 2026 | **Status:** Production-Ready ✅

# PRODUCTION LAUNCH CHECKLIST - AVN NEXORA

**Start Date:** ___________  
**Target Launch Date:** ___________  
**Launch Owner:** ___________

---

## PRE-LAUNCH PHASE (Before Any Deployment)

### Environment & Infrastructure Setup

- [ ] **Secret Management**
  - [ ] Generate DJANGO_SECRET_KEY (use: `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`)
  - [ ] Request Razorpay Live credentials (or Sandbox for testing)
  - [ ] Generate strong PostgreSQL password (20+ chars, random)
  - [ ] Generate strong Redis password (if needed)
  - [ ] Obtain SMTP email credentials (SendGrid, AWS SES, etc.)
  - [ ] Store all secrets in secure vault (1Password, AWS Secrets Manager, HashiCorp Vault)
  - [ ] **NEVER** commit secrets to git; use env var injection only

- [ ] **Domain & DNS**
  - [ ] Register production domain (avnnexora.com)
  - [ ] Point DNS to production IP/load balancer
  - [ ] Add CNAME records for subdomains if needed
  - [ ] Request SSL certificate (Let's Encrypt recommended)
  - [ ] Add certificate to nginx/reverse proxy

- [ ] **Database**
  - [ ] Provision PostgreSQL 16 server (AWS RDS / self-hosted)
  - [ ] Configure automated daily backups
  - [ ] Set backup retention to 30 days minimum
  - [ ] Test backup restore procedure (manually restore to test DB)
  - [ ] Configure connection pooling (PgBouncer: 20-50 connections)
  - [ ] Enable slow query logging (log queries >500ms)
  - [ ] Create production database: `createdb avn_nexora_prod`
  - [ ] Create service user with limited permissions
  - [ ] Configure VPC/security group to allow backend only

- [ ] **Redis Cache**
  - [ ] Provision Redis 7 server (AWS ElastiCache / self-hosted)
  - [ ] Enable persistence (AOF or RDB)
  - [ ] Configure maxmemory policy: `allkeys-lru` or `volatile-lru`
  - [ ] Set up automatic failover (Redis Sentinel) if HA required
  - [ ] Enable encryption at rest (if using AWS)
  - [ ] Restrict network access to backend only

- [ ] **Storage**
  - [ ] Configure Cloudinary account (or S3/MinIO backend)
  - [ ] Create folder structure for uploads, invoices, models
  - [ ] Enable virus scanning integration (ClamAV)
  - [ ] Configure retention policy for abandoned uploads (24 hours)
  - [ ] Enable versioning for invoices (immutable)

- [ ] **Monitoring & Logging**
  - [ ] Setup Prometheus server (or managed service)
  - [ ] Configure Grafana dashboards for key metrics:
    - [ ] Payment conversion funnel
    - [ ] API response times (p50, p95, p99)
    - [ ] Database connection pool utilization
    - [ ] Task queue depth (Celery)
  - [ ] Configure alerting rules for critical thresholds
  - [ ] Setup Sentry or similar for error tracking
  - [ ] Configure centralized logging (ELK, Loki, CloudWatch)
  - [ ] Test log aggregation pipeline with sample events

- [ ] **Email**
  - [ ] Configure email provider (SendGrid, AWS SES, etc.)
  - [ ] Verify email authentication (DKIM, SPF, DMARC)
  - [ ] Send test email to ops team
  - [ ] Set up email templates for order, invoice, refund notifications
  - [ ] Configure bounce/complaint handling

### Code Preparation

- [ ] **Dependencies**
  - [ ] Run `pip-audit --desc` to check for CVEs
  - [ ] Run `pip-audit --fix` for auto-patchable vulnerabilities
  - [ ] Run `ruff check --select S .` for security linting issues
  - [ ] Run `mypy .` to verify type annotations
  - [ ] All linting and type checks must PASS

- [ ] **Security Checks**
  - [ ] Run `python manage.py check --deploy` (must show 0 warnings)
  - [ ] Scan Docker images: `trivy image python:3.12-slim`
  - [ ] Review git history for accidentally committed secrets: `git log --all -S password`
  - [ ] Verify `.gitignore` excludes `.env`, `secrets/`, `*.pem`, `*.key`

- [ ] **Static Assets**
  - [ ] Run `python manage.py collectstatic --noinput`
  - [ ] Verify static files copied to `staticfiles/` directory
  - [ ] Configure nginx to serve static files with long Cache-Control headers
  - [ ] Upload static files to CDN if applicable

- [ ] **Database Migrations**
  - [ ] Run all migrations in development first
  - [ ] Review migration plan for production (zero-downtime migrations if possible)
  - [ ] Backup production database BEFORE running migrations
  - [ ] Have rollback plan if migration fails

---

## INTEGRATION TESTING PHASE (Staging Environment)

### Critical Path Tests (Must ALL Pass Before Launch)

- [ ] **TEST 1: Payment Order → Paid → Invoice**
  ```
  Steps:
  1. Create test customer account via API
  2. Add product to cart (/api/v1/cart/add/)
  3. Place order via /api/v1/orders/ (checkout)
  4. Initiate payment: POST /api/v1/payments/initiate/{order_number}/
  5. Verify Razorpay order created (check response)
  6. Complete payment in Razorpay test gateway (use test card)
  7. Confirm Razorpay webhook received by backend
  8. Verify order status changed from PENDING_PAYMENT to PAID
  9. Verify invoice PDF generated and stored securely
  10. Download invoice and verify correctness:
      - Correct order number
      - Correct GST calculation (18% of subtotal)
      - Correct total amount
      - PDF contains QR code
  11. Verify print job created in manufacturing
  ```
  **Expected Result:** ALL PASS, Order reaches PAID state, Invoice generated, No duplicates
  
  **Test Date:** ____________  
  **Tester:** ____________  
  **Status:** ☐ PASS ☐ FAIL (describe failure)

- [ ] **TEST 2: Refund Flow**
  ```
  Steps:
  1. Take a PAID order from TEST 1
  2. Issue refund via POST /api/v1/refunds/
  3. Verify Razorpay refund request received (check test dashboard)
  4. Verify refund marked as "processed" in backend
  5. Verify order status changed to REFUNDED
  6. Verify credit note PDF generated with GST reversal
  7. Verify shipping label cancelled (if already generated)
  8. Verify customer notified of refund (email sent)
  9. Attempt to refund same order again - should fail (idempotency)
  10. Verify financial reconciliation:
      - Credit note linked to refund
      - GST liability reduced
      - Audit log captures refund
  ```
  **Expected Result:** ALL PASS, Refund processed once, Credit note generated, Financial records consistent
  
  **Test Date:** ____________  
  **Tester:** ____________  
  **Status:** ☐ PASS ☐ FAIL (describe failure)

- [ ] **TEST 3: Webhook Idempotency**
  ```
  Steps:
  1. Create a test order and payment
  2. Trigger webhook via Razorpay dashboard (test mode)
  3. Verify order marked PAID (check database)
  4. Trigger same webhook 4 more times
  5. Query database: SELECT COUNT(*) FROM orders WHERE id=X;
  6. Verify order status is still PAID (unchanged)
  7. Verify no duplicate invoices generated
  8. Verify audit log shows single PAID transition
  ```
  **Expected Result:** Order remains PAID after 5 webhook triggers; single invoice
  
  **Test Date:** ____________  
  **Tester:** ____________  
  **Status:** ☐ PASS ☐ FAIL (describe failure)

- [ ] **TEST 4: Load Testing (100 Concurrent Orders)**
  ```
  Steps:
  1. Load test framework (JMeter, Locust, or k6)
  2. Create 100 concurrent user sessions
  3. Each user: Create order → Add items → Checkout → Initiate payment
  4. Monitor metrics:
     - Database connection pool (should not exceed 50 connections)
     - API response time (p99 should be <2 seconds)
     - Celery queue depth (should drain within 30 seconds)
     - Memory usage (backend should not exceed 80%)
  5. Verify zero payment processing failures
  6. Verify no race conditions in invoice numbering
  ```
  **Expected Result:** All 100 orders processed successfully; stable performance
  
  **Test Date:** ____________  
  **Tester:** ____________  
  **Status:** ☐ PASS ☐ FAIL (describe failure)

- [ ] **TEST 5: Database Backup & Restore**
  ```
  Steps:
  1. Trigger manual backup: `pg_dump -Fc avn_nexora_prod > backup.dump`
  2. Verify backup file created and compressed
  3. Create test database: `createdb avn_nexora_restore_test`
  4. Restore from backup: `pg_restore -d avn_nexora_restore_test backup.dump`
  5. Run queries to verify data integrity:
     - SELECT COUNT(*) FROM orders;
     - SELECT COUNT(*) FROM payments;
     - SELECT COUNT(*) FROM invoices;
  6. Compare counts with production database
  7. Clean up test database: `dropdb avn_nexora_restore_test`
  ```
  **Expected Result:** Backup and restore complete without errors; data counts match
  
  **Test Date:** ____________  
  **Tester:** ____________  
  **Status:** ☐ PASS ☐ FAIL (describe failure)

- [ ] **TEST 6: Health Checks & Readiness Endpoints**
  ```
  Steps:
  1. curl http://backend:8000/healthz
     - Expected: 200 OK with health status
  2. curl http://backend:8000/readyz
     - Expected: 200 OK if all services ready, 503 if not
  3. curl http://backend:8000/metrics
     - Expected: 200 OK with Prometheus metrics
  4. Stop PostgreSQL; curl /readyz
     - Expected: 503 Service Unavailable
  5. Restart PostgreSQL; curl /readyz
     - Expected: 200 OK within 30 seconds
  ```
  **Expected Result:** All health checks respond correctly
  
  **Test Date:** ____________  
  **Tester:** ____________  
  **Status:** ☐ PASS ☐ FAIL (describe failure)

### Additional Tests (Should Pass)

- [ ] **API Permission Tests**
  - [ ] Anonymous user attempting /api/v1/orders/ gets 401
  - [ ] Non-admin user attempting /api/v1/products/1/ PATCH gets 403
  - [ ] Customer viewing another user's order gets 404 or 403
  - [ ] Admin user with correct permission succeeds

- [ ] **File Upload Tests** (if ClamAV enabled)
  - [ ] Upload valid STL file: succeeds
  - [ ] Upload oversized file (>100MB): rejected with 413
  - [ ] Upload .exe file: rejected (dangerous magic bytes)
  - [ ] Upload EICAR test file: detected and quarantined by ClamAV

- [ ] **Invoice PDF Tests**
  - [ ] Invoice PDF generated within 5 seconds of payment
  - [ ] PDF stored in private directory (no direct HTTP access)
  - [ ] PDF download requires valid signed URL
  - [ ] PDF contains correct order data, GST, totals

---

## DEPLOYMENT PHASE (Production)

### Pre-Deployment Checklist

- [ ] **Final Verification**
  - [ ] All integration tests PASSED ✅
  - [ ] All secrets provisioned and verified accessible
  - [ ] SSL certificates installed and valid
  - [ ] Database backups configured and tested
  - [ ] Monitoring infrastructure online and receiving data
  - [ ] On-call rotation setup for production support
  - [ ] Incident response plan documented

- [ ] **Communication**
  - [ ] Notify team of deployment window
  - [ ] Notify customers (if applicable) of maintenance window
  - [ ] Prepare deployment rollback procedure
  - [ ] Have status page or communication channel ready

### Deployment Steps

- [ ] **Build & Push Docker Images**
  ```bash
  cd backend
  docker build -t avnnexora-backend:latest .
  docker tag avnnexora-backend:latest registry.example.com/avnnexora-backend:v1.0.0
  docker push registry.example.com/avnnexora-backend:v1.0.0
  ```

- [ ] **Environment Variables**
  - [ ] Create `.env.production` file with all secrets (never commit)
  - [ ] Verify: DJANGO_SECRET_KEY is 50+ characters
  - [ ] Verify: RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET are set
  - [ ] Verify: DATABASE_URL points to production PostgreSQL
  - [ ] Verify: REDIS_URL points to production Redis
  - [ ] Verify: EMAIL credentials configured
  - [ ] Verify: ALLOWED_HOSTS matches production domain

- [ ] **Database Migration**
  ```bash
  python manage.py migrate --noinput
  ```
  - [ ] Run in one container/pod; other replicas wait for completion
  - [ ] Verify migrations complete without errors
  - [ ] Spot-check database: `psql avn_nexora_prod -c "SELECT COUNT(*) FROM django_migrations;"`

- [ ] **Static Files**
  ```bash
  python manage.py collectstatic --noinput
  ```
  - [ ] Upload to CDN or public S3 bucket
  - [ ] Configure nginx to serve from CDN with Cache-Control headers

- [ ] **Service Startup**
  - [ ] Start PostgreSQL container/service
  - [ ] Start Redis container/service
  - [ ] Start backend container (3+ replicas for HA)
  - [ ] Start Celery worker (1+ instances)
  - [ ] Start Celery Beat (1 instance)
  - [ ] Start nginx reverse proxy
  - [ ] Verify health checks: `curl http://backend:8000/healthz` → 200 OK

- [ ] **Smoke Tests** (5 minutes after deployment)
  - [ ] curl https://avnnexora.com/healthz → 200 OK
  - [ ] curl https://avnnexora.com/api/v1/catalog/products/ → 200 OK
  - [ ] Create test customer account
  - [ ] Login and create order (don't complete payment yet)
  - [ ] Check monitoring dashboard for errors (should be 0)
  - [ ] Check logs for warnings (should be minimal)

- [ ] **Deployment Sign-Off**
  ```
  Deployment completed at: ____________
  Deployed by: ____________
  Verified by: ____________
  Status: ☐ SUCCESS ☐ ROLLBACK
  ```

---

## POST-LAUNCH MONITORING (First 7 Days)

### Critical Metrics to Watch

| Metric | Healthy Range | Alert Threshold | Check Frequency |
|--------|---------------|-----------------|-----------------|
| API Error Rate | <1% | >5% (500 errors) | Every 5 min |
| Payment Success Rate | >99% | <95% | Every 15 min |
| Order Processing Time | <2 seconds (p95) | >5 seconds | Every 15 min |
| Database Connection Pool | 10-40 conn | >45 conn | Every 5 min |
| Celery Queue Depth | 0-10 tasks | >100 tasks | Every 5 min |
| Memory Usage | <70% | >80% | Every 5 min |
| Disk Space | >20% free | <10% free | Every 60 min |
| Log Error Count | <10/min | >50/min | Continuous |

### Daily Tasks (First 7 Days)

- [ ] **Day 1:**
  - [ ] Monitor dashboard every hour
  - [ ] Manually test one payment order end-to-end
  - [ ] Review error logs (Sentry)
  - [ ] Check database size and backup completion
  - [ ] Update status page or announce launch

- [ ] **Day 2-3:**
  - [ ] Review payment conversion metrics
  - [ ] Check for any API errors or anomalies
  - [ ] Manually test one refund
  - [ ] Verify backups are running daily
  - [ ] Check all alerts are functioning

- [ ] **Day 4-7:**
  - [ ] Review performance metrics for optimization opportunities
  - [ ] Test invoice PDF generation for 50+ orders
  - [ ] Run security vulnerability scan (`pip-audit`)
  - [ ] Review and optimize slow queries
  - [ ] Plan capacity for expected growth

### Post-Launch Retrospective (Day 7)

- [ ] **Team Meeting**
  - [ ] What went well?
  - [ ] What could be improved?
  - [ ] Any performance issues?
  - [ ] Any security concerns?
  - [ ] Action items for optimization

- [ ] **Documentation**
  - [ ] Document any issues encountered
  - [ ] Update runbooks for common tasks
  - [ ] Record performance baselines
  - [ ] Plan next review date

---

## SIGN-OFF

**Launch Approval:**
- [ ] Architecture Lead: ____________ Date: ______
- [ ] Security Lead: ____________ Date: ______
- [ ] Operations Lead: ____________ Date: ______
- [ ] Product Owner: ____________ Date: ______

**Launch Execution:**
- [ ] Deployment Completed: ____________ Date: ______
- [ ] All Smoke Tests Passed: ____________ Date: ______
- [ ] Go-Live Confirmed: ____________ Date: ______

---

**Notes / Issues:**
```
[Space for any issues or notes during launch]
```

---

**Next Review Date:** ____________  
**Launch Retrospective Scheduled:** ____________  
**Post-Launch Monitoring Until:** ____________  

---

**Reference Documents:**
- PRODUCTION_READINESS_AUDIT_PART_B.md
- AUDIT_PART_B_EXECUTIVE_SUMMARY.md
- Deployment Architecture Diagram (see infrastructure/docs/)

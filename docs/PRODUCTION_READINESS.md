# Production Readiness & Launch Checklist — AVN Nexora

**Current Launch Status:** **NO-GO (Externally Blocked)** — All application code, automated unit/API/security/observability tests, and documentation are implemented, but live external credentials, legal/tax sign-off, and live staging/E2E walkthroughs remain required before public launch.

## Feature & Readiness Matrix

| Area | Implemented | Tested | Pending | Externally Blocked (Owner & Target Date) |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 0: Foundations, Auth, RBAC, Staff MFA, Audit, Flags** | Yes | Yes | - | - |
| **Phase 1: Catalog, Search, Inventory Reservations, Cart, Wishlist** | Yes | Yes | - | - |
| **Phase 2: Checkout, GST Split, Razorpay, Shiprocket, Invoices, Returns** | Yes | Yes (fake providers) | - | Live Razorpay & Shiprocket keys + live-mode test order & refund (**Ops Lead**, Target: Pre-launch T-7d) |
| **Phase 3: Secure 3D Upload, Isolated Analysis, 3D Viewer, Pricing, Quotes, Personalised** | Yes | Yes | - | Production Cloudinary account & ClamAV container provisioning (**Infra Lead**, Target: Pre-launch T-7d) |
| **Phase 4: Printer Registry (H2D), Print Jobs, Operator Flow, Spools, QC, KPIs** | Yes | Yes | - | Admin entry of final Bambu Lab H2D physical specifications (**Manufacturing Lead**, Target: Pre-launch T-3d) |
| **Phase 5: B2B Accounts, Bulk/Negotiated Pricing, RFQ, PO Approvals, Support Desk, Service Requests, KB** | Yes | Yes | - | Production SMTP & inbound email webhook routing (`SUPPORT_INBOUND_WEBHOOK_SECRET`) (**Support & Infra Lead**, Target: Pre-launch T-5d) |
| **Phase 6A: CMS, SEO, Sitemap, Legal Templates** | Yes | Yes | - | Qualified legal & CA review of Terms, Privacy, Shipping, Returns, Warranty, and GST settings (**Legal & Finance Counsel**, Target: Pre-launch T-5d) |
| **Phase 6B: OWASP Security Review, Mandatory Staff MFA, Dependency Audit** | Yes | Yes | - | Data-protection / DPDP compliance sign-off (**Legal & Security Lead**, Target: Pre-launch T-5d) |
| **Phase 6C: DB Indexes, Redis Cache, Celery DLQ, Graceful Degradation, Load Scripts** | Yes | Yes (unit/API) | - | Live k6/Locust load test run against staging (**Infra Lead**, Target: Pre-launch T-4d) |
| **Phase 6D: Prometheus `/metrics`, Grafana, Sentry, Backups, HTTPS Nginx, Rollback** | Yes | Yes (`/metrics` API) | - | Clean-environment DB restore drill, staging fault drill, & rollback rehearsal (**Infra Lead**, Target: Pre-launch T-3d) |
| **Phase 6E: Accessibility Spec, Full Docs, Launch Walkthrough** | Yes | Yes (Playwright spec added) | - | Live Playwright E2E + Lighthouse >= 90 + manual screen-reader pass & end-to-end live order/refund walkthrough (**QA & Product Owner**, Target: Pre-launch T-1d) |

## Pre-Launch Sign-Off Checklist

- [ ] **Live Credentials Configured:** `DJANGO_SECRET_KEY`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, `SHIPROCKET_EMAIL`, `SHIPROCKET_PASSWORD`, `SHIPROCKET_WEBHOOK_TOKEN`, `EMAIL_HOST*`, `CLOUDINARY_*`, `SENTRY_DSN`, `SUPPORT_INBOUND_WEBHOOK_SECRET`.
- [ ] **GST & Legal Sign-Off:** `SellerSettings`, `ReturnPolicySettings`, and CMS legal pages (`terms`, `privacy`, `shipping`, `returns`, `warranty`) reviewed by qualified tax and legal professionals.
- [ ] **Data Protection Review:** DPDP Act consent, retention, and private 3D model storage signed off.
- [ ] **Live-Mode Test Orders:** One complete live-mode order walked through from registration → payment → shipment → delivery, and one partial/full refund + credit note verified.
- [ ] **Staging Drills Passed:** Backup restore, DB/payment/queue fault alerts, and deployment rollback rehearsed and recorded in `DEPLOYMENT.md`.

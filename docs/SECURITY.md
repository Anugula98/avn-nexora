# AVN Nexora Security Baseline (v1)

## Authentication & Sessions

- Custom `User` model using `email` as the login identifier.
- Session-based authentication with `HttpOnly`, `SameSite=Lax` cookies and CSRF protection (`X-CSRFToken`).
- Production enforces `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS` (1 year, subdomains, preload), `SESSION_COOKIE_SECURE`, and `CSRF_COOKIE_SECURE`.
- Password validation enforces minimum length (10 chars), attribute similarity, common password rejection, and numeric-only rejection.
- Optional TOTP MFA (`pyotp`), controlled globally via the `mfa_required` feature flag or per-user enrollment.

## Authorization (RBAC)

- Roles are implemented as Django `Group`s with explicit, named permissions:
  `Super Admin`, `Product Manager`, `Inventory Manager`, `Order Manager`, `Quotation Manager`, `Manufacturing Operator`, `Finance`, `Support Agent`, `Marketing`, `Content Editor`, `Customer`.
- Every admin API endpoint uses `RBACPermission` with an explicit `required_permission`.
- **Default Deny:** Any endpoint using `RBACPermission` without a declared `required_permission` rejects all requests.

## Rate Limiting

- Cache/Redis-backed rate limiting protects `/api/v1/auth/login/`, `/api/v1/auth/register/`, and `/api/v1/auth/password-reset/`.

## Auditability

- `audit.AuditLog` is append-only at the application layer (`save()` blocks updates; `delete()` and queryset bulk `update()`/`delete()` raise errors).
- Records user creation, profile/address updates, role changes, feature flag updates, and login/logout events with old and new JSON snapshots.

## Dependency & Supply Chain Security

- No hardcoded credentials; all secrets are injected via environment variables.
- CI runs `pip-audit` (backend) and `npm audit` (frontend) on every pull request.

## External Credentials Required for Live Operation (Phase 2)

| Integration | Environment Variables | Notes |
| --- | --- | --- |
| **Razorpay (Payments)** | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | Sandbox keys for testing; live keys + webhook secret required for production. Never store card data. |
| **Shiprocket (Shipping)** | `SHIPROCKET_EMAIL`, `SHIPROCKET_PASSWORD`, `SHIPROCKET_WEBHOOK_TOKEN` | Leave empty for `FakeShippingProvider` in local dev/tests. |
| **SMTP (Transactional Email)** | `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Required in `production.py` for order/invoice/return notifications. |
| **S3 / R2 (Media & Private Invoices)** | `S3_ENDPOINT_URL`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_BUCKET_NAME` | Required for persistent media and private invoice storage in production. |

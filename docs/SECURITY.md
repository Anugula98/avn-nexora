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
| **Cloudinary (Media & Private 3D Assets)** | `CLOUDINARY_URL` or `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`, `CLOUDINARY_FOLDER_PREFIX` | Required for persistent media and private 3D asset storage in production. |
| **Support Inbound Email Webhook** | `SUPPORT_INBOUND_WEBHOOK_SECRET` | Required if routing inbound email replies to `/api/v1/support/inbound-email/`. |

## Phase 6B – OWASP Top 10 Security Review Findings

| ID | Category | Finding & Remediation | Severity | Status |
| --- | --- | --- | --- | --- |
| SEC-01 | A07: Identification & Auth Failures | Staff roles handling money or customer data (`Super Admin`, `Finance`, `Order Manager`, `Quotation Manager`, `Support Agent`) were not forced to use TOTP MFA. Enforced mandatory MFA enrollment at login and blocked MFA disablement for these roles (`accounts/rbac.py`, `accounts/services.py`). | High | Fixed & Tested |
| SEC-02 | A03: Injection (XSS) | `JSON.stringify(page.structured_data)` inside `<script type="application/ld+json">` in SSR CMS/legal pages did not escape `<`, risking `</script>` breakout if an editor entered HTML tags in SEO fields. Escaped `<` as `\u003c` (`legal/[slug]/page.tsx`, `pages/[slug]/page.tsx`). | Medium | Fixed |
| SEC-03 | A01: Broken Access Control (Open Redirect) | `RedirectRuleSerializer` and `BannerSerializer` accepted arbitrary `target_path` / `link_url` values. Enforced relative `/` paths on redirects and blocked `javascript:`, `data:`, `vbscript:` schemes (`cms/serializers.py`). | Medium | Fixed & Tested |
| SEC-04 | A01: Broken Access Control (RBAC & IDOR) | Audited all admin and customer endpoints across all 19 apps. Verified `RBACPermission` default-deny and object-level isolation across orders, invoices, returns, printing, quotations, B2B, support, and CMS (`test_security_owasp_phase6b.py`). | High | Verified & Tested |
| SEC-05 | A06: Vulnerable & Outdated Components | Ran `pip-audit` (`No known vulnerabilities found`) and `npm audit --audit-level=high` (`found 0 vulnerabilities`). | Low | Clean |

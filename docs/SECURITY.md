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

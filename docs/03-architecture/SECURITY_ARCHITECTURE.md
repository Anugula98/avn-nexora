# Security architecture

How the system protects accounts, money and files. Requirements with their tests: [security requirements](../09-security/SECURITY_REQUIREMENTS.md). Dangers: [threat model](../09-security/THREAT_MODEL.md).

```mermaid
flowchart TB
    B[Browser] -->|TLS| W[Shop: security headers]
    W -->|visitor address and shared secret| A[API]
    A --> L{Limit reached?}
    L -- Yes --> X[429]
    L -- No --> S{Session, two-step login, CSRF}
    S --> P{Named permission}
    P --> O{Own record?}
    O --> V[Service: rules, locks, audit]
    V --> D[(PostgreSQL: constraints, triggers)]
```

## Design

- **Users and sessions:**
  - Users are a custom `accounts.User` model; the email address is the login.
  - Authentication uses Django sessions with CSRF protection; the frontend sends `X-CSRFToken`.
  - Production enforces secure cookies, HSTS and an SSL redirect. CI checks this on every run with `manage.py check --deploy` under production settings.
- **Passwords:** Django validators enforce a minimum of 10 characters, reject passwords similar to the user's details, reject common passwords and reject all-numeric ones.
- **MFA:**
  - TOTP (`pyotp`) is mandatory for the staff roles in `accounts/rbac.py::MFA_REQUIRED_ROLES`.
  - Each code works once. `User.mfa_last_used_step` stores the 30-second step of the last accepted code, and only a newer one is accepted, also when two requests arrive together. One step of clock drift either way is allowed.
  - The Django admin and Wagtail login pages only check the password. `accounts/two_step.py` marks such a session as pending: until the code is entered at `/admin/two-step/`, the visitor counts as signed out everywhere, including the API. Five attempts a minute are allowed.
  - Staff without two-step login set it up on their first sign-in, so whoever signs in first with the password chooses the phone. Give new staff a fresh password, and let them sign in straight away.
  - The secret cannot be replaced while two-step login is on. Only superusers can turn it off for someone else.
- **Authorization:**
  - The DRF default is `IsAuthenticated`.
  - Staff endpoints use `RBACPermission` with a named `required_permission`; if none is declared, every request is refused.
  - Public endpoints are listed, each with a reason, in `backend/common/tests/test_permission_matrix.py::PUBLIC`. Adding a route there is a reviewed decision.
- **One customer's records:** `backend/common/tests/test_access_by_role.py` creates one record of every kind for a customer, then tries every route on it as a visitor, another customer, another company's admin and unrelated staff. A new route with an id fails that test until it is added.
- **Company (B2B) accounts:** members see each other's orders, so only staff add members. A buyer types the prices of a purchase order, so it becomes an order without staff only at quoted or catalogue prices (A5).
- **Guest access to orders:** a guest reaches an order only with its email address or its lookup token, through `orders.services.get_order_for_lookup`.
  - Order numbers contain 32 random bits.
  - Lookup tokens are 24 random bytes.
- **Rate limits:** sign-in, registration and password reset are limited to 5 attempts per minute (`common/ratelimit.py`). Nginx `production.conf` adds limits at the proxy.
- **Audit log:** `audit.AuditLog` is append-only in the application. It records account and role changes, feature-flag changes, and sign-in and sign-out.
- **Request limits and visitor addresses** ([PROD-061](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-061), `backend/common/ratelimit.py`):
  - Sign-in, sign-up, password reset and sending the verification email again are limited per visitor address. The audit log stores the same address.
  - `X-Forwarded-For` is never believed on a real server: a visitor can write it.
  - A request straight to the API host counts for the address in `CLIENT_IP_HEADER`, a header our own proxy sets: `CF-Connecting-IP` on Render, `X-Real-IP` behind our nginx.
  - A request through the shop counts for the address the shop passes on (`frontend/src/proxy.ts`). The shop proves who it is with `SHOP_PROXY_SECRET`. Render's outgoing addresses are shared with other Render customers, so an address could not prove that.
  - Without these settings every visitor shares one limit. That is safe but refuses real customers, so production warns (`avn.W006`).
  - File uploads through the shop skip this step, so they are recorded under the shop server's address. No limit applies to them.
- **Uploads:**
  - Uploaded 3D files are scanned by ClamAV.
  - They are analysed in an isolated worker with resource limits and no internet access.
  - They are served only through expiring signed links.
- **Secrets:**
  - Secrets come only from the environment.
  - `.env`, `secrets/` and `backups/` are git-ignored; `.env` files and local data are also kept out of Docker build contexts (F4).
- **Monitoring privacy:** Sentry gets no request bodies, cookies, headers, query strings or variables (`backend/config/sentry.py`, A4). `/metrics` needs a bearer token (F4), and nginx refuses it (A4).

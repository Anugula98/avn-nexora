# API overview

The REST API of the shop, built with Django REST Framework. The website uses it; there is no public API for other companies and no API key.

| | |
| --- | --- |
| Base path | `/api/v1/` |
| Editorial content | `/api/v2/cms/` (Wagtail, read only) |
| Format | JSON; file uploads as form data, 3D files as a raw body |
| Size | 274 routes, 353 operations, 29 areas |
| Signing in | Session cookie with CSRF token |
| Machine-readable schema | `frontend/openapi/schema.yml` |

## Documents

- [Catalogue of every operation](API_CATALOG.md), with a page per area
- [Standards](API_STANDARDS.md)
- [Authentication](AUTHENTICATION.md) and [authorization](AUTHORIZATION.md)
- [Error codes](ERROR_CODES.md)

## How a call travels

```mermaid
sequenceDiagram
    participant B as Browser
    participant N as Next.js (shop address)
    participant D as Django
    participant S as Service function
    participant P as PostgreSQL
    B->>N: /api/v1/... with cookie and CSRF token
    N->>D: Same request, plus the visitor's address and a shared secret
    D->>D: Session, permission, limits
    D->>S: Business rule
    S->>P: Transaction
    P-->>S: Saved
    S-->>B: JSON
```

3D files go from the browser straight to Django, because the shop's server cuts uploads above 11 MB.

## Routes for other systems

| Route | Called by | Protection |
| --- | --- | --- |
| `POST /api/v1/payments/webhook/` | Razorpay | Signature over the body |
| `POST /api/v1/shipping/webhook/` | Shiprocket | Shared token |
| `POST /api/v1/support/inbound-email/` | Mail provider | Shared secret |
| `GET /healthz`, `GET /readyz` | Host and monitoring | Public, no data |
| `GET /metrics` | Prometheus | Bearer token |

## Documentation in the running system

`/api/docs/` and `/api/schema/` show the schema. Production hides them unless `API_DOCS_ENABLED=true`.

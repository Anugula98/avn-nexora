# AVN Nexora Architecture (v1)

## Pattern: Modular Monolith

AVN Nexora is structured as a **modular monolith** in Django:

- Each Django app owns its own database models, migrations, serializers, views, and business logic.
- **Cross-app boundary rule:** An app must never import another app's `models.py` directly. All cross-app interactions must go through the owning app's `services.py` module.

## Phase 0 Apps

| App | Responsibility |
| --- | --- |
| `common` | Shared utilities, structured JSON logging, health/readiness probes, rate limiting, and DB/Redis-backed feature flags (`common.flags`). |
| `accounts` | Custom email-based `User` model, registration, email verification, session auth, password reset, optional TOTP MFA, saved addresses (with Indian PIN code), and RBAC groups/permissions. |
| `audit` | Append-only `AuditLog` model and `audit.services` recording actor, action, model, object ID, old/new JSON values, and request metadata. |

## Infrastructure Topology

```
Client -> Nginx (:80)
             ├── /api/*, /healthz, /readyz -> Django + Gunicorn (:8000)
             └── /*                        -> Next.js (:3000)

Django <-> PostgreSQL (:5432)
Django <-> Redis (:6379) <-> Celery Worker
```

## Feature Flags

Controlled via `common.flags` (PostgreSQL + Redis cache). Seeded disabled by default:
- `slicer_auto_quote`
- `image_to_3d`
- `digital_marketplace`
- `multi_vendor`
- `mfa_required`

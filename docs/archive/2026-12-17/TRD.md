> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Technical Requirements Document (TRD) — AVN Nexora

- **Architecture:** Modular monolith in Django 6.1 + DRF (`backend/`). Apps communicate via `services.py` and never import another app's models directly across domain boundaries.
- **Data Stores:** PostgreSQL (primary relational store, GIN full-text indexes, composite query indexes) and Redis (session/cache, rate limiting, Celery broker, catalog hot-read caching).
- **Async Processing:** Celery workers (`celery_worker` for general/scheduled tasks, `analysis_worker` on isolated `internal: true` network with ClamAV & Trimesh).
- **Frontend:** Next.js App Router + TypeScript + Tailwind CSS + React Three Fiber (`frontend/`).
- **Observability & Reliability:** Structured JSON logs, `/healthz`, `/readyz`, `/metrics` (Prometheus), `DeadLetterTask` persistence, `10s` outbound provider timeouts, `503` graceful degradation.

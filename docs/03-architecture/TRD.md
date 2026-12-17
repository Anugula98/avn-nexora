# Technical requirements document (TRD)

What the system must do technically. Measurable requirements with their state are the [non-functional requirements](../02-product/NON_FUNCTIONAL_REQUIREMENTS.md); this page gives the technical frame.

## Overview and context

A web shop with custom manufacturing for India: one Next.js site, one Django API, one worker, PostgreSQL and Redis. See the [system architecture](SYSTEM_ARCHITECTURE.md).

## Technology

| Layer | Choice | Version |
| --- | --- | --- |
| Language, API | Python, Django, Django REST Framework | 3.12, 6.1, 3.18 |
| Content, staff screens | Wagtail, Unfold | 8.1 |
| Jobs | Celery with Redis | 5.4, 7 |
| Database | PostgreSQL | 16 or later |
| Shop | Next.js, React, TypeScript, Tailwind CSS | 16.5, 19, 5.8, 3.4 |
| 3D | three.js, React Three Fiber; trimesh on the server | |
| Tests | pytest, Vitest, Playwright | |
| Host | Render, Neon, Cloudinary | |

Exact ranges are in `backend/pyproject.toml` and `frontend/package.json`.

## Principles

1. A modular monolith: modules talk through services, not through each other's tables.
2. Business rules live on the server. The shop shows and asks.
3. The database protects money and stock itself, with constraints and locks.
4. Anything that may be repeated gives the same result once.
5. Deny by default. A route without a named permission refuses everybody.
6. Show a failure and its reason; never lose it silently.

## Requirements by part

| Part | Requirement |
| --- | --- |
| Shop | Works on phone, tablet and desktop, in Chromium, Firefox and WebKit. WCAG AA checks pass. 3D is optional; a picture replaces it on weak devices |
| API | Typed schema in the repository. CI fails when code and schema differ |
| Database | PostgreSQL only. Migrations must also work backwards |
| Sign-in | Session cookies with CSRF protection; two-step login for staff roles that see money or customer data |
| Permissions | 13 named permissions, 12 roles ([matrix](../09-security/ACCESS_CONTROL_MATRIX.md)) |
| Integrations | Each behind an adapter with a fake version, a time limit of 10 seconds (Cloudinary 30) and a defined failure |
| Performance | 95% of catalogue calls under 300 ms, cart under 400 ms, checkout under 500 ms. Not proved on a server |
| Scalability | The shop and API keep no state in memory, so more instances are possible |
| Security | No secret in the repository, private files only for their owner, virus scan before use |
| Reliability | Payments, invoices, order emails and events survive a lost queue |
| Logs, monitoring | JSON logs, metrics, 15 alert rules, error reports without personal data |
| Deployment | Render blueprints; production only by hand |
| Infrastructure | At least 2 GB for the worker and 4 GB for the scanner |

## Constraints

- Delhivery gives no test key for our server, so the first real call happens in production.
- Render blocks mail port 25; only 587 is supported.
- The analysis library needs up to 1.4 GB for large files, so files are limited to 10 MB.
- The API runs synchronously, so pages ask again instead of receiving updates.

## Technical acceptance

| Criterion | State on 2026-12-17 |
| --- | --- |
| All CI jobs are green for the commit that goes live | Not checked: no access to GitHub in this session |
| `check --deploy` shows no warning with production settings | CI runs it with dummy values |
| Schema, types, ERD and generated documents are current | Checked locally |
| Worker, scanner, mail, courier and storage work in production | Not done: production does not exist |
| Restore and rollback rehearsed on the real host | Only locally |
| Load test at the expected traffic | Not done |

The launch decision is in [production launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md).

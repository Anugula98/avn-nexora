# Build and release

How a change gets from your computer to the customers.

```mermaid
flowchart LR
    A[Branch] --> B[Pull request]
    B --> C{CI green?}
    C -- No --> A
    C -- Yes --> D[main]
    D --> E[Staging deploys by itself]
    E --> F{Works?}
    F -- No --> A
    F -- Yes --> G[Backup of the database]
    G --> H[Deploy production by hand]
    H --> I{Works?}
    I -- No --> J[Roll back]
```

## Branches

| Branch | For | Host | State on 2026-12-30 |
| --- | --- | --- | --- |
| `main` | Production, avnnexora.com | Oracle server | In use; *Deploy* is started by hand |
| `release/staging` | Test before production | Vercel, planned | Branch exists, nothing builds from it yet |
| `release/dev` | Development | Render, planned | Branch exists, nothing builds from it yet |

CI runs for pull requests to `main` and for `main` only, not for the two release branches yet ([PROD-025](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-025)).

## What is built

| Image | From | Starts |
| --- | --- | --- |
| API, worker | `backend/Dockerfile` (Python 3.12) | gunicorn or Celery |
| Analysis worker, only compose | `backend/Dockerfile.analysis` | Celery queue `analysis` |
| Shop | `frontend/Dockerfile` (Node.js 22) | `node server.js` as an ordinary user |

## Generated files

Run in `backend`, and commit the result. CI or the documentation check fails on old copies.

| After a change of | Command |
| --- | --- |
| Serializers or routes | `python manage.py spectacular --file ../frontend/openapi/schema.yml --validate --fail-on-warn` with `DJANGO_SETTINGS_MODULE=config.settings.ci`; then `npm run api:types` in `frontend` |
| Routes | `python scripts/generate_api_docs.py` |
| Models | `python scripts/generate_erd.py` |
| Models, routes, modules | `python scripts/generate_reference_docs.py`, after the one above |
| `pyproject.toml`, or to take newer versions | `scripts/lock_dependencies.py --write` in the image's Python; the command is at the top of that file. Images and CI install the versions in `requirements.lock` |
| Any document | `python scripts/validate_docs.py` |

## Release to production

1. CI is green for the commit, and staging works.
2. Read the new migrations. Can the old code run on the new tables? If not, plan a pause.
3. Make a backup: a Neon branch.
4. In Render deploy the API, then the worker, then the shop.
5. Open the shop, sign in, look at the worker log, Sentry and `/readyz`.
6. Write a line in the [release notes](../13-project-management/RELEASE_NOTES.md).

Something is wrong: [roll back](DEPLOYMENT_GUIDE.md#rollback). Rolling back does not undo changes in the database.

There are no version numbers today. A release is known by its commit.

## Not reproducible yet

The API is installed from version ranges without a lock file. Two builds on different days can contain different libraries ([PROD-090](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-090)).

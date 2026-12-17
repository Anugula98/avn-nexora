# Development setup

From a clone to a running shop.

## With Docker

```powershell
Copy-Item .env.example .env
docker compose up --build
```

| Address | What |
| --- | --- |
| `http://localhost` | Shop |
| `http://localhost/admin/` | Django admin |
| `http://localhost/healthz`, `/readyz` | Health |

Create a staff account: `docker compose exec backend python manage.py createsuperuser`. Shortcut for starting: `.\scripts\up.ps1` or `make up`.

## Without Docker

You need Python 3.12, Node.js 22, PostgreSQL 16 or later, and Redis 6.2 or later.

1. Run `.\scripts\setup-venv.ps1` (Linux, macOS: `make venv`). It creates `venv` and installs the API.
2. Set `POSTGRES_HOST`, `REDIS_URL` and `CELERY_BROKER_URL` in `.env` to your computer.
3. In `backend`: `python manage.py migrate`, then `python manage.py runserver`.
4. In `frontend`: `npm ci`, then `npm run dev`. The shop answers on `http://localhost:3000`.
5. For jobs, in `backend`: `celery -A config worker -Q celery,analysis -B`. On Windows use `python ../scripts/ops/local_worker.py`.

`frontend/.env.local` holds the API address for the shop: `NEXT_PUBLIC_API_URL`, `INTERNAL_API_URL`.

## First data

`python manage.py seed_demo_catalog` gives demo products and `python manage.py seed_storefront --publish` a home page. The real catalogue is loaded with the [import guide](../12-operations/CATALOGUE_IMPORT_GUIDE.md).

## Without outside accounts

With empty keys, development uses a fake payment, a fake courier, local files and mails in the log. So the whole purchase works offline.

## Real email

1. In a Google account, turn on two-step verification and create an app password.
2. In `.env`, never in a tracked file, set `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST=smtp.gmail.com`, `EMAIL_PORT=587`, `EMAIL_USE_TLS=True`, `EMAIL_HOST_USER`, `DEFAULT_FROM_EMAIL` and `EMAIL_HOST_PASSWORD`.
3. Restart the API and the worker, then sign up with an address you can open.

## Before you push

Run `.\scripts\lint.ps1` and the tests of the modules you changed. After a change of models, routes or documents, see [generated files](BUILD_AND_RELEASE.md#generated-files).

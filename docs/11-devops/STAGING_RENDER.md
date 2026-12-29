# Staging on Render + Neon

Production has its own page and file: [PRODUCTION_RENDER.md](PRODUCTION_RENDER.md), `render.production.yaml`.

Staging runs on [Render](https://render.com) from the Blueprint in [`render.yaml`](../../render.yaml),
with the database on [Neon](https://neon.com). Mail is not set up yet: staging writes mails to the
service log. Razorpay runs in **test mode** only.

Status (2026-12-20): **deployed** by the owner as `avn-nexora-frontend` and `avn-nexora-backend`
(names differ from `render.yaml`). Results of the first checks: "Staging checks" below.

The real shop is https://avnnexora.com on the [Oracle server](ORACLE_SERVER_RUNBOOK.md). A shop on an address of Render or Vercel shows a notice that it is a test shop, sends `X-Robots-Tag: noindex, nofollow`, and names no sitemap (`frontend/src/lib/testSite.ts`). No setting is needed. An own domain for a copy must be added there.

## Current addresses (2026-12-20)

| What | Address |
| --- | --- |
| Shop (test copy) | https://avn-nexora-frontend.onrender.com |
| API and Django admin | https://avn-nexora-backend.onrender.com (admin: `/admin/`) |
| Razorpay webhook (test mode) | `https://avn-nexora-backend.onrender.com/api/v1/payments/webhook/` |
| Old Vercel shop | https://avn-nexora-vo5q.vercel.app sends every page to the same page on the Render shop (permanent, 308) |

Address settings on the two services:

| Service | Key | Value |
| --- | --- | --- |
| Shop | `NEXT_PUBLIC_SITE_URL` | `https://avn-nexora-frontend.onrender.com` |
| Shop | `NEXT_PUBLIC_API_URL` | `https://avn-nexora-frontend.onrender.com/api/v1` |
| Shop | `INTERNAL_API_URL` | `https://avn-nexora-backend.onrender.com/api/v1` |
| API | `NEXT_PUBLIC_SITE_URL` | `https://avn-nexora-frontend.onrender.com` |

- `NEXT_PUBLIC_SITE_URL` never ends in `/api/v1`. With it, `robots.txt`, the sitemap and the page
  addresses given to search engines are wrong (found and fixed 2026-12-20).
- The API needs `NEXT_PUBLIC_SITE_URL` too. Without it, links in emails and the admin's shop links
  open `http://localhost` (found and fixed 2026-12-20).
- To check both from outside: `/robots.txt` on the shop names `/sitemap.xml` on the shop's own address, and
  `/api/v1/cms/about/` on the API contains the shop's address, not `localhost`.
- The Vercel redirect is the rule "Redirect shop to Render" in the Vercel project `avn-nexora-vo5q`
  (CDN, Routing Rules). Keep that project: deleting it removes the redirect. It builds from another
  GitHub repository, so a push to this one does not update it.
- The running services use Render's free plan in Oregon, not the plans and region below. They sleep when
  idle, so the first visit can take 50 seconds or more.

## What gets created

This section and "Steps" describe a new setup from `render.yaml`. For the services that run today,
use "Current addresses" above instead of the `avn-staging-...` names.

| Render service | Type | Plan | Purpose |
| --- | --- | --- | --- |
| `avn-staging-web` | web (Docker, `frontend/`) | starter | Next.js storefront: the public URL. Proxies `/api/v1` and `/media` to the API |
| `avn-staging-api` | web (Docker, `backend/`) | starter | Django API. Runs migrations before each deploy (pre-deploy command) |
| `avn-staging-worker` | background worker | starter | Celery for both queues, with the beat scheduler built in (`-B`). Keep **one** instance |
| `avn-staging-redis` | Key Value | free | Celery broker and results. Internal connections only |

Region: Singapore (closest Render region to India). Paid plans are needed for the worker and for
the pre-deploy command; check current prices on Render before creating.

## Steps

1. **Neon.** Create a project in **AWS ap-southeast-1 (Singapore)**, PostgreSQL 17 (what CI and
   local tests use; Neon's default may be newer). Create the database `avn_nexora`. Copy two
   connection strings from *Connect*:
   - the **pooled** one (host contains `-pooler`) → `DATABASE_URL`
   - the **direct** one (no `-pooler`) → `DATABASE_URL_DIRECT` (migrations only)
   Both must end in `?sslmode=require`.
2. **Render.** *New → Blueprint*, connect the GitHub repository, branch `main`. Render reads
   `render.yaml`. It asks for the three `sync: false` values of the web service; use the service
   names Render shows (if a name is taken Render adds a suffix; check the URLs):
   - `INTERNAL_API_URL` = `https://avn-staging-api.onrender.com/api/v1`
   - `NEXT_PUBLIC_API_URL` = `https://avn-staging-web.onrender.com/api/v1`
   - `NEXT_PUBLIC_SITE_URL` = `https://avn-staging-web.onrender.com`
   These are **build-time** values: changing them needs a redeploy, not just a restart.
3. **Environment group `avn-staging-shared`** (Dashboard → Environment Groups). Add:

   | Key | Value |
   | --- | --- |
   | `DATABASE_URL` | Neon pooled string |
   | `DATABASE_URL_DIRECT` | Neon direct string |
   | `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS` | `https://avn-staging-web.onrender.com` |
   | `NEXT_PUBLIC_SITE_URL` | `https://avn-staging-web.onrender.com`, for links in emails and the admin |
   | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | **test-mode** keys, regenerated first ([PROD-024](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-024)) |
   | `RAZORPAY_WEBHOOK_SECRET` | its own value, also entered in the Razorpay webhook (step 5) |
   | `SHIPROCKET_WEBHOOK_TOKEN` | any long random value (production settings refuse webhooks without it) |
   | `SUPPORT_INBOUND_WEBHOOK_SECRET` | long random value |
   | `CLOUDINARY_URL` | Cloudinary staging account (see "Uploaded files") |
   | `SENTRY_DSN` | optional |

   `DJANGO_SECRET_KEY`, `METRICS_TOKEN` and `SHOP_PROXY_SECRET` are generated by Render.

   The services that run today were made by hand, so add two settings ([PROD-061](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-061)) to **both** the API and the shop:
   `CLIENT_IP_HEADER` = `CF-Connecting-IP`, and `SHOP_PROXY_SECRET` = one long random value, the same on both.
   Until then, all customers of the shop share one limit on sign-up and password reset (`avn.W006`).

   Leave the API's *Docker Command* empty, as it is today: the image's own command updates the database and
   allows 300 seconds per upload. The `--threads 4` in `render.yaml` is part of a whole command; alone it would
   stop the API from starting. No worker runs there (seen 2026-12-20), so 3D checks and queued emails wait.
4. **Deploy** and check: `https://avn-staging-api.onrender.com/readyz` returns 200 (database and
   cache reachable), the storefront loads, the worker log shows `celery@... ready` and beat
   sending `expire-unpaid-orders` every 5 minutes.
5. **Razorpay webhook** (test mode dashboard → Webhooks): URL
   `https://avn-staging-api.onrender.com/api/v1/payments/webhook/` (path from the
   API catalogue), secret = `RAZORPAY_WEBHOOK_SECRET`, events `payment.captured`,
   `payment.failed`, `refund.processed`, `refund.failed`.
6. **Seed / admin user:** run `python manage.py createsuperuser` from the API service's *Shell*
   tab. Do not load the e2e demo users on a public URL.
7. Run the staging checks in [PRODUCTION_LAUNCH_BLOCKERS.md](../PRODUCTION_LAUNCH_BLOCKERS.md): paid test-mode order ([PROD-001](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-001)), refund ([PROD-002](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-002)),
   restore drill against a Neon branch ([PROD-008](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)), fault drills, rollback rehearsal.

## Differences from production (on purpose, staging only)

- `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend`: mails go to the API/worker log.
  **Always needed on staging since 2026-12-15:** without it, or a real mail server plus
  `NEXT_PUBLIC_SITE_URL`, the service does not start (`avn.E004`). With it, `avn.W004` is expected.
- Razorpay **test** keys: `avn.W005` is expected here, never on production.
- `ALLOW_UNSCANNED_UPLOADS=true`: no ClamAV on staging. The new system check `avn.E001`
  refuses to deploy production settings without `CLAMAV_ENABLED`; staging shows warning `avn.W001`.
  Production needs a clamd service (a Render private service running the ClamAV image).
- `ALLOW_FAKE_COURIER=true`: always needed on staging. Without it the service does not start (`avn.E003`). With no Delhivery key, shipments use the fake courier (`avn.W003`).
  Production must not set it. Delhivery gives no test key for our server, so staging keeps the fake courier (owner, 2026-12-15); the real one is first used in production.
- Free Key Value: no persistence; queued tasks are lost if it restarts.

## Uploaded files

Render services do not share disks, and their own disks are wiped on every deploy. So the
worker cannot read files the API received (the Render form of [PROD-012](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-012)). With `CLOUDINARY_URL` set,
print-file uploads (`printing/storage.py`) and catalog images go to Cloudinary, which all services
can reach. Without it, uploads are lost at the next deploy and 3D analysis fails. Every file type was
checked in A3: see "Uploaded files and Cloudinary" in [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md).

## Neon specifics handled in settings

- `DATABASE_URL` host with `-pooler` → `DISABLE_SERVER_SIDE_CURSORS` (PgBouncer transaction mode).
- `DB_CONN_MAX_AGE=300` (below Neon's 5-minute suspend), health checks on reused connections.
- `DB_CONNECT_TIMEOUT=10`: a suspended Neon compute takes a moment to wake.
- Migrations use the direct URL (`preDeployCommand`).
- `RENDER_EXTERNAL_HOSTNAME` (set by Render) is added to `ALLOWED_HOSTS` automatically.

## What was verified (locally, 2026-12-11)

- `render.yaml` parses as YAML and matches the Blueprint fields in Render's docs. It has **not**
  been validated by Render (`render blueprints validate render.yaml` needs the Render CLI and an
  account) or deployed.
- Frontend image built with the staging build arguments: the `/api/v1` and `/media` rewrites in
  the build point at the API URL; runs as user `node`.
- Backend: 10 new tests for the settings above (`common/tests/test_hosting_settings.py`); full
  suite on PostgreSQL 17.4: 961 passed, 4 skipped (opt-in Razorpay sandbox tests).
- `check --deploy` with production settings: fails without ClamAV (`avn.E001`), passes with
  `CLAMAV_ENABLED=True`, warns with `ALLOW_UNSCANNED_UPLOADS=true`.
- Not tested against Neon or Render: connection through the Neon pooler, cold starts, Render's
  build, the pre-deploy command, Key Value, webhooks over the public URL.

## Staging checks (2026-12-11, read-only, from outside)

Storefront https://avn-nexora-frontend.onrender.com, API https://avn-nexora-backend.onrender.com.
Database: Neon (through the API); providers: none exercised.

| Check | Result |
| --- | --- |
| API `/healthz`, `/readyz` (database and cache) | 200, both `ok` |
| `DEBUG` off (plain 404 page), HTTP → HTTPS redirect (301) | Pass |
| API security headers (HSTS, nosniff, `X-Frame-Options: DENY`, referrer policy) | Pass |
| `/metrics` not public | Pass (404: `METRICS_TOKEN` not set, so the endpoint is off) |
| Storefront pages `/`, `/shop`, a product, `/cart`, `/checkout`, `/login`, `/account` | 200 |
| Storefront `/api/v1` proxy to the API (product list, 16 products; CSRF cookie `Secure`, `SameSite=Lax`) | Pass |
| `robots.txt` and `sitemap.xml` use the storefront URL | Pass |
| Storefront security headers | **Fail** → fixed in code (defect 33); needs a redeploy |
| Login checks the CSRF token | **Fail** → fixed in code (defect 32); needs a redeploy |
| Unknown product URL returns 200 ("Product Not Found" page) instead of 404 | Open, Low (defect 34): search engines may index it |
| Pagination `next` links point at the API host, not the storefront | Info: the storefront does not follow them |

Not checked yet: signing in, an order paid in Razorpay test mode, refunds, webhooks, the worker
and beat (Render logs), email in the log, uploads to Cloudinary. After the redeploy, check that
signing in still works: it now needs `CSRF_TRUSTED_ORIGINS` to contain the storefront URL.

### After the redeploy (2026-12-11)

All checks above re-run: pass. Storefront headers now present (HSTS, nosniff,
`X-Frame-Options: DENY`, referrer policy; no `X-Powered-By`); HTTP redirects to HTTPS. Login
through the storefront: without a CSRF token 403; with token and the storefront `Origin`, the
request reaches the password check (400 for an unknown account); with a foreign `Origin`, 403
"does not match any trusted origins". So `CSRF_TRUSTED_ORIGINS` is set correctly.

## Walkthrough: test-mode order and refund (done by the owner)

Claude does not sign in or pay on staging; the owner does these steps and reports what they see.
Use Razorpay **test mode** only (test cards and UPI from Razorpay's docs, "Test Card Details").

**Before:** in Razorpay test mode → Webhooks, add
`https://avn-nexora-backend.onrender.com/api/v1/payments/webhook/` with events
`payment.captured`, `payment.failed`, `refund.processed` and `refund.failed`, and the same secret as `RAZORPAY_WEBHOOK_SECRET` on Render.

1. **Order ([PROD-001](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-001), test mode):** add a product to the cart, check out, pay with a test card or
   test UPI. Expect: success page; the order shows **Paid** in the account and in the admin
   (`/admin/` on the backend, Orders); an invoice exists; in Razorpay (test) the payment is
   *Captured* and Webhooks shows the delivery with response 200.
2. **Failed payment:** another order, choose the test "failure" option. Expect: order stays
   *Pending payment*, the payment is *Failed*; after 30 minutes the order is cancelled and stock
   released (beat job `expire-unpaid-orders`, worker log).
3. **Refund ([PROD-002](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-002)).** Refunds go through returns: the order must be *Delivered*, and the return
   policy allows only printer, scanner, accessory and spare part. Staging has only filament
   products (16), so first either add an accessory product, or, for staging only, add
   `filament` in Admin → Return policy settings. Then:
   - mark the order shipped and delivered (staff tools, or the courier webhook with
     `SHIPROCKET_WEBHOOK_TOKEN`);
   - customer: request a return; staff: approve; finance: inspect with *full refund*.
   Expect: a refund in Razorpay (test) for the full amount, a credit note, order *Refunded*.
4. **Mail:** the order and refund mails appear in the API/worker logs on Render (console email).

Report for each step: what you saw, the order number, and any error text. Do not paste keys,
passwords or card numbers.

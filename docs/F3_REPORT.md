# F3 report: end-to-end, accessibility and performance (2026-12-10)

Base commit `80896ae` (F2, pushed by the owner). Nothing from F3 is committed.
Machine: Windows 11, Python 3.14, Node 22, PostgreSQL 17.4, Redis 5.0.14 (Windows port),
Playwright 1.65 with Chromium, Firefox 159 and WebKit 27.2, Lighthouse 12.8.2, Locust 2.48.

**Database and providers used for every F3 run:** PostgreSQL 17.4 (`avn_nexora_e2e`, recreated
and seeded by `scripts/e2e_stack.py`), the fake payment provider through the new e2e-only test
checkout, the fake courier, local private file storage (no Cloudinary), locmem e-mail. No live
provider was called. Celery tasks ran **eagerly** locally because Redis 5 cannot run the kombu
5.7 worker; the CI job runs the real worker on Redis 7 (not yet run, see section 7).

## 1. One-command stack

```
python scripts/e2e_stack.py [--reuse] [--skip-build] [--eager-tasks]
```

Starts PostgreSQL-backed Django (`config.settings.e2e`), the Celery worker, and the Next.js
production build on http://localhost:3000, which proxies `/api/v1` to Django so the browser sees
one origin. It refuses a database name without "e2e", recreates it, migrates, seeds clearly
marked demo data (`seed_e2e`: `[DEMO]` products, 1000 units of stock, demo printer and spool, a
demo print-pricing version, the published demo storefront and 13 demo users on the reserved
`.invalid` domain), and stops every child process on Ctrl+C or SIGTERM. Playwright starts it
itself (`webServer` in `playwright.config.ts`) unless `PLAYWRIGHT_BASE_URL` points at a running
one. Object storage is the local private store; S3/Cloudinary is not part of the stack.

Fake providers: payments use `FakePaymentProvider`; under `config.settings.e2e` only, the
checkout offers "Simulate successful payment" and "Simulate failed payment". Success returns a
signature that goes through the **real** `/payments/verify/`; failure records a `payment.failed`
event through the real webhook path. The endpoint is not routed outside the e2e settings and
refuses if reached anyway (6 backend tests). Production is unaffected: `REQUIRE_RAZORPAY` makes
the verify and webhook views answer 503 for any non-Razorpay provider. The courier is the fake
provider; specs play Shiprocket by calling the shipping webhook with the e2e token.

## 2. Baseline (before any fix)

Existing specs, unchanged, Chromium, three runs each: **23 tests, 12 passed 3/3, 11 failed 0/3,
0 flaky.** Raw output: `docs/f3_baseline/playwright_list.txt`, `summary.json`.

| Failing spec | Kind | Cause | Fixed by |
|---|---|---|---|
| shop, checkout, phase3c upload, storefront cart | Application bug | Next.js proxy: trailing-slash 308 loop, then Django 301 (defect 1) | `next.config.ts` |
| accessibility /b2b, /support | Application bug | Nested `<main>` (defect 3) | Inner `<main>` → `<div>` |
| accessibility /login | Application bug | No `<h1>` (defect 7) | `CardTitle as="h1"` |
| storefront ×3 | Environment (my seed) | Demo homepage seeded as a draft (defect 15) | `seed_e2e` publishes it |
| phase2 (a) | Test bug | Expected a "Catalog" heading; `/shop` has said "Shop" since the redesign | Expectation corrected, reason in the spec |

Axe baseline (30 of 36 scans finished; 6 timed out in the first version of the new axe spec):
2 critical, 9 serious, 12 moderate. Raw JSON: `docs/f3_baseline/axe/`.

## 3. Final state

RESULTS_PLACEHOLDER

## 4. Defects found

| # | Severity | Defect | Kind | Fix and proof |
|---|---|---|---|---|
| 1 | **High** | Every `/api/v1` call through the frontend origin looped: Next stripped the trailing slash (308) and Django added it back (301). Shop, cart, checkout and upload failed in the browser | App (config) | `skipTrailingSlashRedirect` and a `(.*)` rewrite that keeps the slash. `stack.spec.ts` failed first (2 tests), passes |
| 2 | **High** | Signed-in customers could not upload a 3D model: the signed-URL PUT carried the session cookie, so DRF demanded a CSRF token and answered 403. Earlier tests used `force_authenticate`, which skips CSRF | App (backend) | `DirectModelUploadView` authenticates only by its signed token. New test with a real session and CSRF enforcement failed first ("CSRF Failed"), passes; a forged token is still 403 |
| 3 | **High** | The operator console never listed completed, QC-passed, packed or failed jobs, so QC, packing, courier handoff and reprint could not be done from the screen | App (backend) | `get_operator_console_jobs`: the queue plus jobs awaiting an operator; shipped packed jobs and reprinted failures drop off. New test failed first, all 9 manufacturing tests pass |
| 4 | Medium | Support replies were never shown to the customer: the API returned the conversation but the page rendered only the status | App (frontend) | Conversation shown under each ticket; internal notes stay out (API already excludes them). The support journey failed first on the old build, passes |
| 5 | Medium | An upload refusal showed "Upload failed with status 403" instead of the server's reason | App (frontend) | The server's `detail` is shown when present. New unit test failed without the fix, passes |
| 6 | Serious (a11y) | Colour contrast below 4.5:1: `text-red-400`, `text-red-600`, `bg-cyan-600`, `text-neutral-500` on light backgrounds (b2b, support, wishlist, quotes and others) | App | Darker tokens with dark-theme variants across storefront, account, staff and shared components |
| 7 | Serious/critical (a11y) | `/support` category `<select>` had no label (critical); search filter chips' names did not contain their visible text; register-page link not distinguishable from text; `/login` and other auth pages had no `<h1>`; nested `<main>` on 7 pages | App | Label, names, underline, `CardTitle as="h1"`, `<main>` → `<div>` |
| 8 | Critical (a11y, staff) | Staff quote form labels were not tied to their inputs | App | `htmlFor`/`id` on the quotation cockpit |
| 9 | Minor (a11y) | Category page jumped from `<h1>` to product `<h3>` (Lighthouse heading-order) | App | Visually hidden `<h2>` "Product results" |
| 10 | Medium (perf) | Mobile home page: performance 70, TBT 757 ms, LCP 3.8 s; the stylesheet was the main render-blocking request | App (config) | `experimental.inlineCss` (Next 16). Median of three runs: 93, TBT 125 ms, LCP 3.1 s. **Experimental flag: owner to confirm**, see section 6 |
| 11 | Medium (security) | TOTP codes can be replayed: `pyotp.verify(valid_window=1)` with no record of the last used step, so one code works for about 90 s | App | **Not fixed** (needs a migration). Recommended for F4 or a follow-up |
| 12 | Low | Operator console pre-fills actual grams/hours with the estimate; when the estimate is 0 (no pricing version) the backend rejects it with "Ensure this value is greater than or equal to 0.0001" | App (UX) | Not fixed; the e2e seed now has a pricing version and the spec types actuals, as an operator does |
| 13 | Low | Adding a B2B member needs the colleague's internal numeric user id; an organisation admin has no way to find it | App (UX) | Not fixed; no member screen exists yet |
| 14 | Info | Demo products were hidden whenever `DEBUG` was off, so a production-like stack had an empty catalogue | Environment | `SHOW_DEMO_PRODUCTS` setting (on only in e2e). 3 tests, the e2e one failed first |
| 15 | Info | `seed_storefront` creates a draft unless `--publish`; my first seed did not publish | My seed bug | `seed_e2e` publishes |
| 16 | Info | The local venv had redis-py 5.2.1 although `pyproject.toml` pins `>=6.1,<7`; the Celery worker crashed on start | Environment | Venv upgraded to 6.4.0 (local only; CI installs from the pin) |
| 17 | Info | Redis 5.0 cannot run the kombu 5.7 worker (Lua script failure) | Environment | `e2e_stack.py` checks the version and stops with a clear message; `--eager-tasks` for old Redis |
| 18 | Info | `CELERY_BROKER_URL` in `.env` (Docker host `redis`) overrode the e2e settings | Environment | `config.settings.e2e` overrides the variable |

## 5. Features with no screen (journeys proved through the API)

These journeys pass, but part of each runs as the signed-in staff member or customer calling the
same API a screen would call, because the screen does not exist. They are **implemented in the
backend, untested as UI**:

- Returns: staff approval and inspection/refund (`/admin/returns/{id}/approve|inspect/`).
- Personalised orders: staff preview upload and start of production.
- B2B: RFQ, quote, PO, PO approval, conversion and invoice (only registration has a screen).
- Support: the agent's reply and internal notes (the customer side now shows replies).

## 6. Decisions for the owner

1. `experimental.inlineCss` in `next.config.ts`: keep (mobile home 70 → 93) or remove.
2. The old shallow specs `phase2`, `phase4d`, `phase5d` and `accessibility.spec.ts` only check that
   a page renders; the journeys and `a11y.spec.ts` now cover them. Remove them? (Not deleted:
   deletion needs your approval.)
3. `frontend/test-results/` and `frontend/tsconfig.tsbuildinfo` are tracked in git and rewritten
   by every run. Untrack them and add them to `.gitignore`?
4. TOTP replay (defect 11): fix now or schedule.

## 7. Not verified

- **The CI `e2e` job has not run yet.** It is written (PostgreSQL 16, Redis 7, real Celery worker,
  every Chromium spec three times, the key journeys in nine browser/width projects, Lighthouse,
  artifacts on failure) but only GitHub can run it. The acceptance criterion "all journeys pass
  three times in a row in CI" is **open until that run is green**.
- The real Celery worker: never ran locally (Redis 5). Only CI on Redis 7 will exercise it.
- `docker compose` stack: Docker Desktop is not running on this machine.
- Live Razorpay, Shiprocket/Delhivery and Cloudinary: **externally blocked** (no credentials;
  not simulated as success).
- Load figures come from Django's development server and `next start` on one Windows machine.
  They show relative cost only; real targets need a staging environment.
- Object storage in the stack is the local private store, not S3/Cloudinary.

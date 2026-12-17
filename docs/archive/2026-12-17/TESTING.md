> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Testing Guide — AVN Nexora

## Running Automated Checks

- **Lint & Typecheck (Backend + Frontend):**
  ```powershell
  .\scripts\lint.ps1
  ```
  Runs `ruff check`, `mypy`, `eslint --max-warnings=0`, and `tsc --noEmit`.

- **Backend & Frontend Unit/Integration Tests:**
  ```powershell
  .\scripts\test.ps1
  ```
  Runs `pytest` with coverage enforcement (`--cov-fail-under=80` in `pyproject.toml`) and `vitest run`.

- **Playwright end-to-end, accessibility and Lighthouse:** see "End-to-end, accessibility and performance (F3)" below. Playwright starts its own stack (`scripts/e2e_stack.py`: fresh database, seed, Django, Celery, Next); there is no need to run one by hand. The journeys are in `frontend/e2e/journeys/` (purchase, orders, B2B, custom print, personalised, support); also `security.spec.ts`, `a11y.spec.ts`, `hydration.spec.ts` and the older page-level specs.

- **Load tests:** `k6 run scripts/loadtest_k6.js`, `locust -f scripts/locustfile.py`, and `scripts/load/` (F3). The F3 figures come from a Windows development machine; a staging run is launch gate L-13.

### Test settings and transaction modes

| Settings | Database | Use |
| --- | --- | --- |
| `config.settings.test` (default) | PostgreSQL from `POSTGRES_*` | The reference |
| `config.settings.test_postgres` | PostgreSQL from `DATABASE_URL` | When only a URL is at hand. Never a hosted server |
| `config.settings.ci` | PostgreSQL from `POSTGRES_*` | CI job `backend (PostgreSQL)` |
| `config.settings.test_sqlite` | SQLite in memory | CI job `backend-sqlite`: a fast second opinion. `conftest.py` skips the tests that commit for real (locks, concurrency) |

All run without a transaction per request, like production (see `ARCHITECTURE.md`, "Transactions").
`TEST_ATOMIC_REQUESTS=1` switches to the other mode. CI runs the money tests that way too:

```powershell
$env:TEST_ATOMIC_REQUESTS = "1"; pytest payments orders checkout inventory returns invoices shipping promotions
```

`payments/tests/test_webhook_idempotency.py` runs each webhook case in both modes by itself.

Install the versions pinned in `backend/pyproject.toml` before trusting a local run:
`pip install -e "./backend[dev]"`.

## Database integrity checks (F1)

Run these on PostgreSQL. SQLite skips the trigger and deferred-FK tests.

```powershell
cd backend
python manage.py makemigrations --check --dry-run
python manage.py schema_precheck --fail          # constraint violations + FK orphans; --soft adds soft-link orphans
python manage.py spectacular --file openapi.yml --validate --fail-on-warn
python scripts/generate_erd.py --check            # docs/DATABASE_ERD.md is current
```

CI runs all four, plus `check --deploy --fail-level WARNING` with production settings.

| Test module | Covers |
|---|---|
| `common/tests/test_f1_schema_integrity.py` | Money check constraints (negative price, negative refund, refund > paid, credit note > invoice), orphan payment / invoice rejected by FKs, duplicate invoice per order, partial unique constraints, concurrent refund race (PostgreSQL only) |
| `inventory/tests/test_stock_single_source.py` | A cart hold made through the storefront API is visible to WMS available-to-sell, and the reverse |
| `common/tests/test_lock_pattern_guard.py` | The lock-pattern rule below |
| `common/tests/test_f1_scope_flags.py` | Endpoints hidden behind `media_master_api` and `fx_exchange_rates_api` answer 404 while off |

### Lock-pattern rule

Never combine `select_for_update()` with `select_related()` over a **nullable** relation unless
the lock is limited to the base table:

```python
# Wrong on PostgreSQL: "FOR UPDATE cannot be applied to the nullable side of an outer join"
Order.objects.select_for_update().select_related("user").get(pk=pk)

# Right
Order.objects.select_for_update(of=("self",)).select_related("user").get(pk=pk)
```

`common/lockguard.py` scans every app for the pattern and
`common/tests/test_lock_pattern_guard.py` fails if it comes back. The test also shows that the
guard catches a re-introduced copy of the original bug. SQLite ignores `FOR UPDATE`, so only
this static check or a PostgreSQL run catches it.

### Writing tests against the hardened schema

Payments, invoices, refunds, shipments, returns, warranty registrations, coupon redemptions and
order lines reference their parents through real foreign keys. Create real parent rows with
`common.testing.make_order()` and `make_variant()` rather than inventing ids. Orders must satisfy
`total = subtotal - discount + tax + shipping`.

## Frontend baseline (F2, 2026-12-10)

Recorded before any F2 change, on commit `3c2c5f1`, Windows 11, Node 22.15.1, npm 11.4.0.
Raw output is in `docs/f2_baseline/`.

| Step | Command | Exit | Result |
|---|---|---|---|
| Install | `npm ci` | 0 | 661 packages added, 0 vulnerabilities; 1 deprecation notice (`eslint@9.39.5` out of support) |
| Type-check | `npm run typecheck` (`tsc --noEmit`) | 0 | No errors |
| Lint | `npm run lint` (`eslint . --max-warnings=0`) | 0 | No errors or warnings |
| Unit tests | `npm test` (`vitest run`) | 0 | 3 files, 38 tests passed, 0 failed, 0 skipped |
| Build | `npm run build` (Next.js 16.5.0, Turbopack) | 0 | Compiled; 33 static pages generated; no warnings. Used the local `.env.local` |

All four steps were already green at the baseline, so F2 step 2 ("fix in order") had nothing
to fix. The gaps are coverage (3 test files for 36 page routes) and the absence of a typed API contract.

(Correction: an earlier draft of this table said "37 pages"; `docs/f2_baseline/build.txt` shows
33 static pages generated. The app has 36 `page.tsx` routes.)

## Frontend after F2 (2026-12-10)

| Step | Command | Exit | Result |
|---|---|---|---|
| Type-check | `npm run typecheck` | 0 | No errors, including the API contract checks |
| Lint | `npm run lint` | 0 | No errors or warnings (`coverage/` is now ignored) |
| Unit tests + coverage | `npm run test:coverage` | 0 | 11 files, 98 tests passed, 0 failed, 0 skipped |
| Build | `npm run build` | 0 | 33 static pages; also passes with the API pointed at a closed port, as in CI |

Coverage (v8, `src/**` excluding tests and generated code): statements 26.66%, branches 25.82%,
functions 20.69%, lines 27.24%. `vitest.config.ts` fails the run below 26 / 25 / 20 / 27. Raise
the floor as coverage grows; do not lower it to make CI pass.

## Typed API contract

The frontend's types for API paths and payloads come from the backend's OpenAPI schema.

1. `frontend/openapi/schema.yml` is the committed schema. Regenerate it after any serializer or
   URL change, using PostgreSQL settings (SQLite produces different integer ranges):
   `cd backend && DJANGO_SETTINGS_MODULE=config.settings.ci python manage.py spectacular --file ../frontend/openapi/schema.yml --validate --fail-on-warn`
2. `cd frontend && npm run api:types` regenerates `src/services/generated/schema.d.ts`.
3. `npm run typecheck` then fails if the client disagrees with the server:
   - `apiRequest`, `apiUrl` and `withQuery` accept only paths that exist in the schema.
   - `src/services/contract/checks.ts` compares each client type with the schema. A client field
     missing on the server, or of a type the server does not send, is a compile error. Prefer
     `ResponseOf<path, method>` or `RowOf<path>` over a schema name: they also fail when the endpoint
     answers with something else, or publishes no shape at all.
   - `src/services/contract/negative.ts` proves the checks bite (`@ts-expect-error` cases).
4. CI rebuilds both files and fails if either differs from the committed copy.
5. `backend/common/tests/test_response_contract.py` calls the cart, checkout, order, tracking, return,
   invoice, finance and organisation endpoints and validates the real answers against the schema, so
   the schema itself cannot drift from what the server sends.

Not covered by the contract:
- JSON fields the server types as free-form (`unknown`): `key_features`, `option_schema`,
  `option_values`, `analysis_result`, `scaled_dimensions_mm`. The client's shape for these is
  unchecked.
- The editorial endpoints under `/api/v2/cms/` (Wagtail), which are plain Django views and are
  excluded from the schema.
- Endpoints that still publish a free-form object: catalogue facets, suggestions, comparison and
  compatibility, the inventory, media and manufacturing summaries, and some B2B statements. Give the
  view a response serializer and add a check when touching one.

## Frontend test inventory (F2, 2026-12-10)

"Covered" means a component or unit test exercises the feature in this repo. Every test below
runs in jsdom with `fetch` mocked by `src/test/mockApi.ts`; no backend, browser or payment
provider is involved. End-to-end tests are F3's job.

| Feature | Route(s) | Tests | Status |
|---|---|---|---|
| API client errors | all | `api_client` (9): 401, 403, 404, 422, 500, 204, network failure, timeout, caller abort | Covered |
| Checkout totals and GST split | `/checkout` | `checkout` (8): CGST+SGST, IGST, 400/422/500, network, 409 price change, confirmation | Covered. Not: 401/403, address prefill |
| Payment | `/checkout`, `/quotes/[id]` | `checkout`: "online payment unavailable" with no key | Partial. Razorpay widget and verify flow untested; live provider externally blocked |
| Custom print upload | `/custom-print` | `upload_errors` (5), `custom_print` (2) | Covered: init 400, PUT 413, complete 422, network failure |
| 3D viewer | `/custom-print` | `model_viewer` (2), `upload_errors` (WebGL off) | Covered: no WebGL, failed fetch, unreadable file. The scene itself is not rendered in jsdom |
| Customer quote | `/quotes/[id]` | `quote_page` (11): loading, 401/404/500, 422 on accept, accept, revision, no-action states | Covered. Not: paying an accepted quote |
| Quote list | `/quotes` | none | Uncovered |
| Staff cockpits (7) | `/admin/*` | `staff_access` (21): 401 sign-in, 403 refusal with no controls, empty states | Covered for access and empty states. Not: data rows, actions, 404/422/500 on actions |
| Inventory staff components | `/admin/inventory` | `inventory_contract` (2): GRN dates, supplier columns | Partial |
| Product detail variant switch | `/products/[slug]` | `app`: swatch changes SKU, price, stock | Partial. Page fetch, 404, out of stock untested |
| Storefront home, header, theme | `/` | `app` (2) | Partial |
| Login | `/login` | `app`: API error shown | Partial |
| Catalog listing and categories | `/shop`, `/categories/[slug]` | none | Uncovered |
| Search | `/search` | none | Uncovered |
| Cart | `/cart` | none | Uncovered |
| Wishlist | `/wishlist` | none | Uncovered |
| Comparison | `/compare` | none | Uncovered |
| Order tracking | `/tracking` | none | Uncovered |
| Orders | `/orders` | none | Uncovered |
| Invoices | `/account/invoices` | none | Uncovered |
| Returns | `/account/returns` | none | Uncovered |
| Saved models | `/account/models` | none | Uncovered |
| Account | `/account` | none | Uncovered |
| Personalised orders | `/personalised` | none | Uncovered |
| B2B | `/b2b` | none | Uncovered |
| Support | `/support` | none | Uncovered |
| CMS pages, legal, blog | `/pages/[slug]`, `/legal/[slug]`, `/blog`, `/blog/[slug]` | none | Uncovered (server components) |
| Register, password reset, email verification | `/register`, `/forgot-password`, `/reset-password`, `/verify-email` | none | Uncovered |
| Buttons that do nothing | all `src/**/*.tsx` | `no_dead_buttons` (2): static scan, fails CI on a new one | Covered |

Of the 16 features the F2 plan names, 4 are covered (checkout, upload, quote detail, staff access)
and 3 partly (catalog via product detail, payment, quote via detail only). Cart, wishlist,
comparison, search, tracking, invoices, returns, personalised orders, B2B, support and CMS have
no frontend tests.

## End-to-end, accessibility and performance (F3, 2026-12-11)

Full detail, defects and raw files: `docs/F3_REPORT.md` and `docs/f3_baseline/`.

### Running

```
cd frontend
npx playwright test                      # starts scripts/e2e_stack.py itself (fresh DB, seed, build)
npx playwright test --project=chromium   # one project; add --repeat-each=3 for the CI gate
PLAYWRIGHT_BASE_URL=http://localhost:3000 npx playwright test   # against a stack already running
node scripts/lighthouse.mjs http://localhost:3000 out.json
locust -f ../scripts/load/locustfile.py --host http://localhost:3000 --headless -u 20 -r 5 -t 2m
```

Needs PostgreSQL (`POSTGRES_*`) and Redis 6.2+ (`E2E_REDIS_URL`); with an older Redis set
`E2E_STACK_ARGS=--eager-tasks`. On Windows set `E2E_PYTHON` to the venv's python.exe. Demo users,
including MFA secrets, are in `frontend/e2e/fixtures/demo-users.json` (e2e only).

### In CI

The `e2e` job runs as seven parallel jobs, each with its own PostgreSQL 16, Redis 7, real Celery
worker and stack: the Chromium gate (every spec three times, `--repeat-each=3`) in three shards,
Chromium tablet/phone, Firefox, WebKit, and Lighthouse. On failure each job uploads
`playwright-<suite>` with traces, screenshots, videos and the HTML report.

### Baseline before any F3 fix (existing specs, Chromium, three runs)

23 tests: 12 passed 3/3, 11 failed 0/3, 0 flaky. Failures: proxy redirect loop (4, app),
nested `<main>` (2, app), missing `<h1>` (1, app), unpublished demo homepage (3, environment),
outdated "Catalog" heading expectation (1, test).

### After F3

| Check | Result |
|---|---|
| CI (run 48731266246, commit 0142f35) | All 7 e2e jobs green: every spec three times in Chromium, key journeys in Firefox and WebKit at three widths, Lighthouse |
| Every Chromium spec three times in a row (local) | 229/229 passed, 0 flaky |
| Key journeys, Chromium/Firefox/WebKit × desktop/tablet/phone (local, Windows) | 53/55 (both failures WebKit tablet on Windows; passed on CI) |
| axe, 18 pages × light and dark | 0 violations of any impact (baseline: 2 critical, 9 serious) |
| Lighthouse accessibility, home/category/product/checkout/upload | 100 on all, mobile and desktop (target 90) |
| Lighthouse performance, mobile (median of 3) | home 93, category 95, product 91 (home was 70) |
| Lighthouse performance, desktop | 100 on home, category, product |
| Core Web Vitals (lab, mobile median) | LCP 3.06 s home, 2.02 s category, 2.76 s product; CLS 0; TBT 125–238 ms |
| Locust, 20 users, 2 min | 0 failures, 10.7 req/s, median API ~0.9 s, product page 1.9 s |

Lab figures from one Windows machine and Django's development server. Real performance and
capacity targets need a staging environment sized like production.

## Operations, security and integration checks (F4, 2026-12-11)

All of these ran on 2026-12-11 against local PostgreSQL 17.4 with fake providers; Razorpay,
Shiprocket, Delhivery, Cloudinary, SMTP and ClamAV were never called live (see `INTEGRATIONS.md`).
Redis 7 (Docker) was used for the queue drill; everything else ran with eager Celery tasks.

| Check | Command | Result |
| --- | --- | --- |
| Backup, clean restore, smoke checks | `python scripts/ops/restore_drill.py --source avn_nexora_e2e --target avn_nexora_restore_drill --login-email … --login-password …` | PASS ([evidence](../../f4_evidence/restore_drill_report.json)) |
| Fault drills: database down, payment failure, stuck queue | `python scripts/ops/fault_drill.py --db avn_nexora_e2e --redis redis://localhost:6380/7` | PASS after fixes ([evidence](../../f4_evidence/fault_drill_report.json)) |
| Schema rollback, every app | `migrate <app> <previous>` for each app, then `migrate` and `migrate --check` | 24/24 ([evidence](../../f4_evidence/rollback_rehearsal.md)) |
| Permission matrix, every API route | `pytest common/tests/test_permission_matrix.py` | 581 passed |
| Secrets and card data in logs and the database | `python scripts/ops/secret_scan.py --log … --db avn_nexora_e2e --known-secret-file …` | 0 findings ([evidence](../../f4_evidence/secret_scan_report.json)) |
| Dependency audits | `pip-audit`; `npm audit`; `npm audit --omit=dev` | clean |
| Image scan | Trivy 0.58.1, HIGH/CRITICAL | see `SECURITY.md` ([evidence](../../f4_evidence/image_scan_summary.json)) |
| Alert rules and staging Prometheus config | `promtool check rules` / `promtool check config` | pass |

New tests added in F4 (each written to fail first, except the Razorpay contract tests, which
pin existing behaviour):

| Test | Covers |
| --- | --- |
| `common/tests/test_permission_matrix.py` | Anonymous and customer access to every API route |
| `common/tests/test_observability_phase6d.py` (extended) | `/metrics` token, broker queue depth, broker down, failed payment attempts |
| `common/tests/test_database_settings.py` | Database connect timeout; `/readyz` answers 503 under `ATOMIC_REQUESTS` |
| `common/tests/test_beat_schedule.py` | Every required periodic job is scheduled and every scheduled task exists |
| `payments/tests/test_initiate_access.py` | Starting a payment needs access to the order, for every provider |
| `support/tests/test_inbound_secret_setting.py` | The inbound-email secret is read from the environment |
| `integrations/tests/test_razorpay_contract.py` | Razorpay signature schemes and requests, against a fake HTTP layer |

The suite totals for the end of F4 are in `F4_REPORT.md`.

### After the F4 review (2026-12-11)

- SQLite is no longer used (since 2026-12-13 only by the secondary CI job). `config.settings.test` (the `pytest` default) now uses PostgreSQL like
  CI. Set `POSTGRES_HOST` (and the other `POSTGRES_*` variables) to a reachable server: the `.env`
  value `postgres` is the docker compose host name. Result: 955 tests, 951 passed, 4 skipped (the
  opt-in Razorpay sandbox tests).
- Razorpay sandbox tests run only when asked:
  `RAZORPAY_SANDBOX_KEY_ID=rzp_test_... RAZORPAY_SANDBOX_KEY_SECRET=... pytest integrations/tests/test_razorpay_sandbox.py payments/tests/test_payments.py::test_razorpay_test_mode_order_creation`
  — 4/4 passed on 2026-12-11 with the project's test-mode keys.

## Regression session A2 (2026-12-14)

Local, Windows 11, 4 logical processors, PostgreSQL 17.4, fake payment and courier providers, Celery
tasks in-process, Django's development server. Code under test: `4d6d60e`
(includes the 3D storefront merge) plus the A2 changes.

### Baseline, before any A2 change

| Check | Result |
| --- | --- |
| Every spec, Chromium, once | 82 passed, 0 failed |
| Key journeys, the other browsers and sizes | 56 passed, 1 failed: purchase on WebKit iPad |

An earlier baseline attempt was stopped and discarded: it ran next to other tests and timed out.

### After A2

| Check | Result |
| --- | --- |
| Every spec, Chromium, three times in a row | 289 passed, 0 failed, 0 flaky |
| Key journeys, the other browsers and sizes | 64 passed, 1 failed: purchase on WebKit iPad |
| Purchase on WebKit iPad alone, five times | 5 passed |
| axe, 25 pages in light and dark (5 need sign-in) | 0 violations of any impact |
| Lighthouse accessibility, 5 pages, mobile and desktop | 100 on all (target 90) |
| Shop unit tests (Vitest) | 165 passed, 0 skipped |
| Backend, PostgreSQL | 1209 passed, 4 skipped (need Razorpay test keys), 1 failed: it pinned the old operation name `wishlist_retrieve`. Corrected to `wishlist_list` and rerun on PostgreSQL |
| Backend, SQLite | 1097 passed, 117 skipped (PostgreSQL only) |

Lighthouse performance, median of three runs:

| Page | Mobile score | Mobile LCP | Mobile blocking time | Desktop score |
| --- | --- | --- | --- | --- |
| Home | 90 | 2.54 s | 347 ms | 87 |
| Category | 85 | 3.09 s | 359 ms | 99 |
| Product | 90 | 1.01 s | 411 ms | 100 |

Against F3 the mobile scores are lower (93, 95, 91) and so is desktop home (100): the 3D home page and
viewers add script work. Both were measured on the same kind of machine, not a controlled one.

GitHub CI (run 49248704768, commit `c2b3d53`): all 11 jobs passed, including every Chromium spec three
times in a row, Firefox, WebKit with iPad size, tablet, phone and Lighthouse, with a real Celery worker.

### Failures and their cause

| Failure | Kind | Outcome |
| --- | --- | --- |
| A new support ticket vanished when the customer's ticket list arrived after it (1 of 3 runs) | Application | Fixed; `src/__tests__/support_page.test.tsx` |
| The return form offered custom prints, which the returns API always refuses | Application | Fixed: custom prints are left out, with a link to support |
| The orders page said "No orders found" when loading had failed | Application | Fixed |
| Tracking showed an empty tracking number before the courier had issued one | Application | Fixed |
| The schema gave the wrong answer for removing a cart item (204 instead of 200 with the cart) | Application (schema) | Fixed |
| axe on signed-in pages waited for text inside the closed cart drawer | Test (new in A2) | Fixed |
| GitHub CI on `0d5331a`: 5 of 7 browser jobs failed; all other jobs passed | Test (new in A2), reproduced locally | The duplicate-webhook step expected the repeat to be ignored at once. With a real worker the first copy may still be waiting, so the repeat is accepted too; the order is still paid once (`test_repeat_before_the_worker_ran_pays_once`). The step now waits. The log of one Chromium job shows this as its only failure (96 others passed); the other four logs were not read |
| Purchase on WebKit iPad stops responding, at a different step each time | Environment, probably | Open since F3 (`F3_REPORT.md`, 24). Seen only on Windows; the Linux CI job passed in F3. Cause not established |

The payment journey now also repeats the gateway's webhook until it is ignored, and checks that the order
is marked paid once. The channel filter and finance exports are staff work, so they live in
Django admin and are covered by backend tests, not by shop component tests.

## Session A3: Cloudinary and file handling (2026-12-14)

PostgreSQL 17.4 on Windows, fake payment and courier providers, an in-memory stand-in for Cloudinary.
**No live Cloudinary account was used** (launch gate L-05), and ClamAV was off.

GitHub CI (run 49268321162, commit `f796f99`): all 11 jobs passed, including every Chromium spec three
times in a row, Firefox, WebKit, tablet, phone and Lighthouse.

| Check | Result |
| --- | --- |
| New backend tests on the code before A3 | 26 of 28 failed (most for the gaps below, a few for mistakes in the test setup, since corrected) |
| Backend, PostgreSQL, full | 1274 passed, 4 skipped (need Razorpay test keys) |
| Backend, SQLite, full | 1158 passed, 120 skipped |
| Shop unit tests, types, lint | 181 passed; clean |
| Chromium, every spec once (2 workers) | 97 passed, 1 failed (header cart) |
| Storefront, checkout, orders and security specs, three times, 2 workers | 44 passed, 2 failed |
| Storefront, checkout, orders and security specs, three times, 1 worker | 58 passed |
| Migration `returns/0006` | Empty database; seeded database forwards, back and forwards |
| Invoices rebuilt from the record | 3 of 3 seeded invoices identical to the stored file |
| Secret search, tracked files and all git history | No Cloudinary key. The Razorpay **test** key is in history (L-24). The built shop contains no Cloudinary credential names |

The two kinds of browser failure: one checkout failed while the local PostgreSQL refused connections for
some seconds (also seen in A2's logs). The header cart test clicked "Cart" and no drawer opened, twice;
the likely cause is a click before the page is interactive, which is not confirmed. A3 did not change
that code.

The main test is `backend/common/tests/test_private_files.py`: it uploads every private file type and
fails if one gets a public Cloudinary address.

## Session A4: operations evidence (2026-12-14)

PostgreSQL 17.4 and Redis 5.0 on Windows, fake payment and courier providers, demo data. Nothing was run
on staging except reading `/metrics` (404 on both hosts).

| Check | Result |
| --- | --- |
| New tests in `common/tests/test_outages.py` on the code before A4 | 17 of 18 failed |
| Backend, PostgreSQL, full | 1262 passed, 4 skipped (need Razorpay test keys) |
| Backend, SQLite, full | 1138 passed, 128 skipped |
| Payments, orders, checkout, invoices, returns and outage tests with a transaction per request | 248 passed, 1 skipped |
| Shop unit tests, types, lint | 185 passed; clean |
| Chromium, every spec once | 98 passed |
| Backup and restore, outages, rollback | PASS; results and timings in [`DEPLOYMENT.md`](DEPLOYMENT.md) |
| Alert rules | Every rule uses a metric that exists. The `promtool` checks and tests passed in GitHub CI (run 49304196763, commit `0800177`, all 11 jobs green) |

The backend total is lower than in A3 because the branch that removed the old media tables, merged the
same day, also removed their tests. Two tests now run the background jobs after the commit, as a real
request does (`test_catalog.py`, `test_quotations_workflow.py`).

The drill worker ran with two changes for Redis 5 (`scripts/ops/drill_server.py`). Recovery of tasks
from a crashed worker was therefore not tested.

```sh
python scripts/ops/drill_stack.py up --dir <folder> --dump <demo backup> --build
cd frontend && DRILL_DIR=<folder> node e2e/ops/outage_drill.mjs report.json
python scripts/ops/rollback_rehearsal.py --dir <folder> --report report.json
python scripts/ops/drill_stack.py down --dir <folder>
```

## Session A5: security pass (2026-12-14)

PostgreSQL 17.4, fake payment and courier providers, demo data.

| Check | Result |
| --- | --- |
| `common/tests/test_access_by_role.py` on the code before A5 | Failed for company members, own prices, warranty (2) and four server errors |
| Backend, PostgreSQL, full | 1289 passed, 4 skipped (Razorpay test keys not set). |
| Backend, SQLite, full | 1165 passed, 128 skipped |
| Money and company tests with a transaction per request | 294 passed, 1 skipped |
| Shop unit tests, types, lint | 185 passed; clean |
| Browser, Chromium, every spec once | 97 of 98 passed. The guest purchase failed once: the local database took over 5 s to accept a connection on a busy computer. Repeated five times with the company journey: 5 of 5 each. |
| Secrets and card data in logs and database | No secret or card data in the logs of the A4 and A5 browser runs (7,638 lines, A5 at DEBUG) and 645 database columns. One match was checked by hand: a test search text that ends in a timestamp. [`a5_evidence/secret_scan_report.json`](../../a5_evidence/secret_scan_report.json) |
| Container images | Built and scanned in GitHub CI (run 49326865804): the scan failed on `pip`'s bundled setuptools, since fixed (`SECURITY.md` S-A5-09). The other 10 jobs passed |

Two tests and one browser test were changed, because they relied on the holes fixed in A5. In
`b2b/tests/test_b2b_rfq_po.py` and `e2e/journeys/b2b.spec.ts`, staff now add company members. In the first, staff also turn the
purchase order with typed prices into an order.

## Production setup (2026-12-15)

### Every suite, on the code with the email fixes

PostgreSQL 17.4, fake payment and courier providers, demo data. GitHub CI has not run on this code yet.

| Check | Result |
| --- | --- |
| `common/tests/test_mail_settings.py` (12 tests) on the code before the fix | 9 failed, as expected; the other 3 describe settings that were already fine |
| Backend, PostgreSQL, full | 1392 passed, 4 skipped (Razorpay test keys not set) |
| Backend, SQLite, full | 1268 passed, 128 skipped |
| Money and company tests with a transaction per request | 354 passed, 1 skipped |
| Browser, Chromium, every spec once | 98 passed |
| ruff, mypy, missing migrations, API description | Clean; no migration; unchanged |
| `render.yaml`, `render.production.yaml` against Render's published rules | No errors |

Shop unit tests, Firefox, WebKit, tablet and phone were not run again: the shop's code did not change.

### Rehearsal with the production settings

`config.settings.production` on a new, empty PostgreSQL 17.4 database; Redis 5; a real worker and scheduler; a mail
server on the same computer that requires encryption and a login. Razorpay and courier keys were invented, and every
call to the outside was blocked.

| Step | Result |
| --- | --- |
| `check --deploy` without a mail server, or without the shop address | Stops with `avn.E004` |
| `check --deploy` with every value set | No issues |
| All migrations on the empty database | Pass |
| Sign-up mail: encrypted, link opens the shop address | Pass |
| Sign-in refused before opening the link, allowed after | Pass |
| Password reset mail | Pass |
| Payment webhook with a wrong signature / a right one | Refused / accepted |
| Worker: order paid, invoice, payment mail, invoice mail | Pass, all within 5 seconds of the webhook |
| Scheduler: an order unpaid for an hour is cancelled | Pass |
| `/metrics` without its token | 401 |

Not covered: gunicorn and several worker processes (neither runs on Windows; Django's own server and one worker
process were used), real Razorpay, Delhivery, Cloudinary and ClamAV, an inbox outside this computer, and Render itself.

### Sending the verification email again (L-58, 2026-12-15)

PostgreSQL 17.4, fake providers, demo data; emails kept in memory. GitHub CI passed on the production setup before it
(`364f007`, all 11 jobs), not yet on this.

| Check | Result |
| --- | --- |
| New tests before the code: 6 backend, 4 shop | All failed |
| Backend, PostgreSQL, full | 1399 passed, 4 skipped (Razorpay test keys not set) |
| Backend, SQLite, full | 1275 passed, 128 skipped |
| Money and company tests with a transaction per request | 354 passed, 1 skipped |
| Shop unit tests, types, lint | 189 passed; clean |
| Browser, Chromium, every spec once | 99 passed |
| `e2e/resend_verification.spec.ts` three times at once, as in CI | 3 of 3 passed, axe clean |

**CI failure after the push (`132b926`, Chromium shard 1):** the fourth request for the same address was not refused.
The browser-test settings kept the cache in each process's memory and CI serves Django from three processes, so each
counted its own three. Fixed in `config/settings/e2e.py` (Redis, as on real servers) and `scripts/e2e_stack.py`
(empties those keys at every start). Four separate processes with a limit of three: before, all four allowed; after, the
fourth refused. All Chromium browser tests (desktop, tablet, phone) with the shared cache, one server process on
Windows: 115 passed. Real servers already share Redis. CI passed with the fix (`8431c24`, all 11 jobs).

### Request limits and large 3D files together (L-61, L-62, L-63, 2026-12-15)

Branch `launch-fixes` (`081cce9`): both fixes on top of `8431c24`. PostgreSQL 17.4 on Windows, fake providers, demo
data, one server process. Not yet run in GitHub CI, not on Render, not with Cloudinary.

| Check | Result |
| --- | --- |
| Backend, PostgreSQL, full | 1440 passed, 4 skipped (Razorpay test keys not set) |
| Backend, SQLite, full | 1316 passed, 128 skipped |
| Money and company tests with a transaction per request | 354 passed, 1 skipped |
| Shop unit tests; types, lint, mypy, ruff | 198 passed; clean |
| Browser, Chromium desktop, tablet and phone | 117 passed, 1 failed: PostgreSQL on this computer took no new connection for 5 seconds during the personalised-order journey |
| That journey and the upload journeys, three times each | All passed |
| `e2e/resend_verification.spec.ts` three times | 3 of 3 passed |
| Migration `printing/0006` on an empty database and on a seeded one that held 100 MB | Both 50 MB afterwards; all 13 uploaded files kept |

### Unusable Cloudinary setting (L-74, 2026-12-16)

Branch `cloudinary-setting-check`, on top of `280a1cb`. PostgreSQL 17.4 on Windows, no live Cloudinary. Full suite, browser
tests and GitHub CI not run for this change.

| Check | Result |
| --- | --- |
| New tests before the code: 10 unusable values | All failed |
| `common`, `printing` and `checkout/tests/test_seller.py` with the check | 867 passed |
| `manage.py migrate` with unusable values, also with the three other values set as on staging | Stops with `avn.E002`; the secret is not shown |

**Staging, 2026-12-16 (`fdb9d7e`, as a guest):** 51 MB refused ("maximum allowed size of 50 MB"); the upload link leads to
the API; 1 MB and 19 MB models failed with 503 (L-74). An admin login recorded the visitor's real address (L-61); the shop's
two settings were missing, so the route through the shop is not checked.

### 3D file limit of 10 MB (L-51, 2026-12-16)

Branch `limit-3d-files-10mb`, tested on top of `40b77ec`. PostgreSQL 17.4 on Windows, fake providers, files on local disk. The
changed browser test (10 MB instead of 16 MB) was not run here; it runs in GitHub CI.

| Check | Result |
| --- | --- |
| New tests before the code | 4 failed, as expected |
| Backend, PostgreSQL, full | 1458 passed, 4 skipped (Razorpay test keys not set) |
| `printing` and `common`, SQLite | 823 passed, 23 skipped |
| mypy; missing migrations | Clean; none |
| Migration `printing/0007` on an empty database | 10 MB |
| The same on a seeded one that held 50 MB and 3 uploaded files | 10 MB; all 3 files kept |

**Staging, 2026-12-16 (`40b77ec`, live Cloudinary, as a guest):** with the limit at 50 MB, models of 0.9 and 8.5 MB were
stored, 19 MB was refused by Cloudinary ("Maximum is 10485760") and 49 MB stopped the API (more than 512 MB of memory; it
restarted by itself). With the limit at 10 MB: just under 10 MB stored, 10.4 MB refused, and 12.3 MB announced as 1 MB
refused while uploading. 3D checks stay "pending": staging has no worker.

### Launch fixes (L-21, L-49, L-52, L-57, L-76 to L-78, 2026-12-16)

Branch `launch-fixes-dec16`, on top of `db46d14`. PostgreSQL 17.4 on Windows, fake payment and courier, files on local disk.
Nothing was checked on staging or against Cloudinary.

| Check | Result |
| --- | --- |
| New tests before the code | Failed: three of the six new files could not be loaded, because what they test did not exist |
| Backend, PostgreSQL, full | 1532 passed, 4 skipped |
| mypy, ruff, missing migrations, API schema | Clean; none; unchanged |
| New migrations on a database with data | Existing emails kept and none sent again; an unchanged list of returnable products extended, a changed one kept |
| All browser tests, Chromium, production build of the shop | 100 passed |
| In the browser: PIN code outside the delivery areas, PIN code inside, policy page with changed settings | Refused with a clear message; order placed; page shows the settings |
| Redis really stopped, order email saved; Redis and a real worker started | The email was sent once, to a local mail catcher |

## Real email on your own computer (Gmail)

1. In the Google account: turn on 2-Step Verification, then create an **app password**. The normal password does not work.
2. In `.env` (never in a file that git tracks): `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST=smtp.gmail.com`, `EMAIL_PORT=587`, `EMAIL_USE_TLS=True`, `EMAIL_HOST_USER` and `DEFAULT_FROM_EMAIL` (both the Gmail address), `EMAIL_HOST_PASSWORD` (the app password).
3. Restart the API. In a second terminal, in `backend`: `python ../scripts/ops/local_worker.py`. The plain `celery` command stops on Windows, because its Redis is too old.
4. Sign up in the shop with an address you can open: that mail is sent at once. Invoice and payment mails come from the worker.

Checked 2026-12-16 with these settings, a real worker and a mail catcher on the same computer (encryption and login required): the sign-up and invoice mails arrived. With production settings also the password reset and payment mails. Later that day with the owner's Gmail login: Gmail accepted the sign-up, password reset, payment and invoice mails. Whether they reached the inbox or the spam folder is for the owner to check.

> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# F3 report: end-to-end, accessibility and performance (2026-12-10)

Base commit `80896ae` (F2, pushed by the owner). Nothing from F3 is committed.
Machine: Windows 11, Python 3.14, Node 22, PostgreSQL 17.4, Redis 5.0.14 (Windows port),
Playwright 1.65 with Chromium, Firefox 159 and WebKit 27.2, Lighthouse 12.8.2, Locust 2.48.

**Database and providers used for every F3 run:** PostgreSQL 17.4 (`avn_nexora_e2e`, recreated
and seeded by `scripts/e2e_stack.py`), the fake payment provider through the new e2e-only test
checkout, the fake courier, local private file storage (no Cloudinary), locmem e-mail. No live
provider was called. Celery tasks ran **eagerly** locally because Redis 5 cannot run the kombu
5.7 worker; CI runs the real worker on Redis 7 (green, section 3).

## 1. One-command stack

```
python scripts/e2e_stack.py [--reuse] [--skip-build] [--eager-tasks]
```

Starts PostgreSQL-backed Django (`config.settings.e2e`, gunicorn on Linux, the development server on Windows), the Celery worker, and the Next.js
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

### CI (GitHub Actions, run 48731266246, commit 0142f35, 2026-12-11): all green

Ubuntu, PostgreSQL 16, Redis 7, the real Celery worker, Django under gunicorn, fake providers.

| Job | What it runs | Result |
|---|---|---|
| e2e (chromium-x3-shard-1/2/3) | every spec, three times each (`--repeat-each=3`, 3 shards) | passed |
| e2e (chromium-tablet-phone) | key journeys at tablet and phone width | passed |
| e2e (firefox) | key journeys, desktop, tablet, phone | passed |
| e2e (webkit) | key journeys, desktop, tablet, phone | passed |
| e2e (lighthouse) | `scripts/lighthouse.mjs` on home, category, product, checkout, upload | passed (scores in the `lighthouse` artifact; not read here, see section 7) |
| backend, frontend, docker-build | unit tests, lint, types, schema, audit, image build | passed |

Each e2e job took 3–4 minutes. This meets the acceptance criterion "all journeys pass three
times in a row in CI".

### End-to-end (local, Chromium, Windows; `--workers=2`, Celery eager, Django development server)

**Every spec three times in a row (`--repeat-each=3`): 229 of 229 passed, 0 failed, 0 flaky, 0
skipped** (31.2 min; `docs/f3_baseline/final_chromium_x3.txt` and `.json`). That covers the 10
required journeys, the 3 browser-security specs, the rejected-file spec, 36 axe scans, the stack
checks and the original specs.

| Required journey | Spec |
|---|---|
| Guest browse → cart → checkout → pay → shipped → delivered | `journeys/purchase.spec.ts` |
| Failed payment, then retry | `journeys/orders.spec.ts` |
| Return with partial refund and credit note | `journeys/orders.spec.ts` |
| Coupon use | `journeys/orders.spec.ts` |
| Cancellation before shipment | `journeys/orders.spec.ts` |
| Upload → preview → configure → quote → accept → pay → job → QC → ship | `journeys/custom-print.spec.ts` |
| Personalised order with design approval (and one revision) | `journeys/personalised.spec.ts` |
| B2B RFQ → PO → invoice | `journeys/b2b.spec.ts` |
| Support ticket and reply | `journeys/support.spec.ts` |
| Staff login with MFA | `journeys/orders.spec.ts` |

Security in the browser (`security.spec.ts`): a customer gets the refusal on four staff pages and
403 from the staff API; another customer's order, invoice and model file are refused (403/404) and
guest tracking without the code shows an error; a correctly signed fresh file URL is accepted
while an expired one (403, "expired") and a tampered one (403) are refused. A non-model upload
shows "Invalid STL file: file is too small." (`custom-print.spec.ts`).

### Browsers and widths (key journeys: purchase, custom print, support, security)

Chromium, Firefox and WebKit at desktop (1280), tablet (820 or iPad) and phone (390 or Pixel 7 /
iPhone 14): **53 of 55 passed**. Both failures were in WebKit at tablet size (iPad emulation);
a re-run of that project twice gave 14 of 15 (defect 24, open). In an earlier full run every
tablet and phone project passed (43 of 43).

### Accessibility

axe (WCAG 2.0/2.1 A and AA plus landmark and heading rules) on 18 key pages in light and dark
themes: **36 scans, 0 violations of any impact** (`docs/f3_baseline/axe_after/`).

Lighthouse 12.8.2, before → after (median of three runs after; one run before):

| Mode | Page | Accessibility before → after | Performance before → after | LCP ms | TBT ms | CLS | FCP ms |
|---|---|---|---|---|---|---|---|
| mobile | home | 100 → 100 | 70 → 93 | 3756 → 3064 | 757 → 125 | 0 | 1366 |
| mobile | category | 98 → 100 | 94 → 95 | 2314 → 2018 | 229 → 217 | 0 | 1361 |
| mobile | product | 100 → 100 | 89 → 91 | 2782 → 2757 | 290 → 238 | 0 | 1368 |
| mobile | checkout | 100 → 100 | not measured | – | – | – | – |
| mobile | upload | 100 → 100 | not measured | – | – | – | – |
| desktop | home | 100 → 100 | 100 → 100 | 648 → 660 | 13 → 15 | 0.003 | 373 |
| desktop | category | 98 → 100 | 100 → 100 | 571 → 610 | 19 → 16 | 0.004 | 332 |
| desktop | product | 100 → 100 | 100 → 100 | 607 → 464 | 14 → 18 | 0.004 | 333 |
| desktop | checkout | 100 → 100 | not measured | – | – | – | – |
| desktop | upload | 100 → 100 | not measured | – | – | – | – |

Lighthouse ran before defects 19 and 20 were fixed (loading boundaries, hydration guard); it was not re-run after them.
Accessibility is at least 98 on every page (target 90). Performance was measured for home,
category and product; checkout and upload were measured for accessibility only, as the plan asks.

### Load (Locust 2.48, 20 users, 2 minutes, `scripts/load/locustfile.py`)

1,275 requests, 0 failures, 10.7 requests/s. Medians: home 9 ms (cached), product 1.9 s,
category 1.7 s, search page 0.94 s, add to cart 0.9 s, checkout session 0.94 s, confirm order
0.87 s; 95th percentile overall 2.6 s. Served by the Django development server and `next start`
on one Windows machine, before defect 21 was fixed: relative figures only.
Raw CSV: `docs/f3_baseline/load_*.csv`.

### Other checks

| Check | Result |
|---|---|
| Backend pytest (PostgreSQL 17.4) | 344 tests: 343 passed, 1 skipped (Razorpay test-mode keys not configured: externally blocked) |
| Backend ruff / CI mypy scope | Pass / pass (115 files) |
| `makemigrations --check` | No changes (no migration in F3) |
| `spectacular --validate --fail-on-warn` | Pass. One intended change: the signed upload URL no longer lists cookie auth. Schema regenerated; generated TS types unchanged |
| Frontend lint / typecheck | Pass / pass |
| Vitest with coverage | 11 files, 99 tests passed in 6 consecutive runs. One earlier run had 1 failure I could not reproduce or identify (defect 26). Coverage 26.61 / 25.87 / 20.77 / 27.12 %, above the floor |
| `npm run build` with no backend | Pass (33 static pages) |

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
| 19 | **High** (performance) | Product, category and shop pages are `force-dynamic` with no `loading.js`, so every product link in view prefetched a full server render. One `/shop` visit triggered a render per product; under parallel tests these queued for 10–35 s (trace), and navigations timed out | App | `loading.tsx` for `products/[slug]`, `categories/[slug]` and `shop`: prefetches stop at the shell (Next 16 docs, `Link` `prefetch`) and taps get instant feedback. The tablet journeys that timed out passed afterwards. Caching product pages would cut more but changes price/stock freshness: owner decision |
| 20 | Medium | "Add to Cart" and "Buy Now" were enabled in the server HTML, so a tap before hydration was silently lost (seen once in 3 runs) | App | Disabled until hydrated (`useSyncExternalStore`). Gate then passed 229/229 |
| 21 | Medium | A build made while the backend is unreachable pre-renders the CMS home page with the fallback ("AVN Nexora"); visitors see it until ISR revalidates (30 s). Seen once in 3 runs in the stack, and any deploy that builds without the API has the same effect | Stack / deployment | `e2e_stack.py` builds after Django is up. Deployment (Render/Docker) not changed: recorded for F4 |
| 22 | Medium (environment) | The stack served Django with the single-process development server; under parallel browsers it stopped answering ("socket hang up") | Stack | gunicorn with 3 workers, as in `backend/Dockerfile`, wherever gunicorn runs (Linux, CI). Windows keeps the development server, hence `--workers=2` locally |
| 23 | Low (staff a11y) | Quotation cockpit status filter in dark theme: near-invisible grey text on a light box (seen in a failure screenshot). Staff pages are outside the key-page axe scan | App | Not fixed |
| 24 | Open | WebKit, iPad emulation only: after tapping a product link the product page sometimes never renders, though the product request returns 200 in under 0.5 s (2 of 55, then 1 of 15) | Unknown | Not fixed; cause not established. Not seen on CI: the WebKit job (Linux, including iPad size) passed, so it looks specific to WebKit on Windows |
| 25 | Info | Playwright's `webServer` runs through `cmd.exe` on Windows, which cannot run a relative `../venv/...` path | Test config | Paths resolved to absolute and quoted |
| 26 | Unknown | One Vitest run had 1 failing test; the next six runs passed and the failing name was not captured | Unknown | Not reproduced |
| 27 | High (CI) | Every CI e2e run hung after its last test until the time limit ("Timed out waiting 2700s for the teardown"), so jobs reported failure, the first run (one job, 90 min) never reached the browser or Lighthouse steps, and the later run (7 jobs) finished its tests in 2–4 min and then sat for 45. Playwright's `webServer` default is to SIGKILL the stack's process group; the stack never got to clean up, and Django, the worker and Next.js (in their own process groups) kept Playwright's output pipe open. Windows was unaffected (`taskkill /T`). Reproduced in a Linux container with a stand-in stack: hung until the timeout without the fix, exited in 5 s with it. Confirmed on CI: each shard now stops within seconds of its last test | Test infrastructure | `gracefulShutdown: SIGTERM, 60 s` in `playwright.config.ts`; the stack stops its children within one 25 s deadline and SIGKILLs any process group still running. CI split into 7 parallel jobs (3 shards of the three-run gate, Chromium tablet/phone, Firefox, WebKit, Lighthouse); Playwright stops after 10 failures or 45 min; traces upload on failure or cancellation; gunicorn gets 8 threads per worker |
| 28 | Medium | `/b2b` is pre-rendered, so its registration and enquiry forms accept input before React attaches. A submit in that window became a plain HTML form submission: the page reloaded, every field was lost and nothing was sent. Found while investigating the CI B2B failure, but not its cause (that was defect 30) | App | `e2e/hydration.spec.ts` holds back the page's JavaScript, types and submits as a guest. It failed first (no request sent) and passes after the fix: both forms sit in a `fieldset` disabled until hydrated, through a shared `useHydrated` hook (also used by Add to Cart, defect 20). Other pre-rendered forms may share this pattern: not audited |
| 29 | Test bug | The custom-print journey required a WebGL canvas. Headless Firefox on CI's GPU-less runners has no WebGL, and the app correctly shows its labelled fallback with the model's dimensions instead (all 3 Firefox sizes failed on CI) | Test | The spec checks WebGL in the page with the app's own test and asserts the canvas when it is available, otherwise the fallback and its dimensions. Verified with Chromium launched without WebGL |
| 30 | Medium | After registering in the B2B portal the customer only saw a "Registered …" message; their organisation (name, GSTIN, status, role) did not appear until they came back to the page. The page loads the organisation once, on arrival, and did not load it again after registering. It passed locally only because the slower machine happened to load it after the registration had finished; on CI the B2B journey failed in all three shards | App | `src/__tests__/b2b_portal.test.tsx` registers from a page that started with no organisation and expects it to appear; it failed first and passes after the fix, which loads the organisation again once registration succeeds. B2B journey then passed 3/3 locally on a fresh stack |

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
5. Product pages are rendered on every request (`force-dynamic`, `no-store`). Short ISR caching would cut server load sharply but makes price and stock up to N seconds old (defect 19).
6. Production gunicorn (`backend/Dockerfile`, compose files) runs 3 single-threaded workers: 3 requests at once per instance. Consider `--threads` or more workers before launch (F4).
7. Deployments should build the frontend with the API reachable, or revalidate the home page after deploy (defect 21).

## 7. Not verified

- The Lighthouse figures from the CI run: the job passed, but its `lighthouse` artifact needs
  repository access to download, so the table above still shows the local measurements.
- Lighthouse and the load test after the last fixes (defects 19–22): not re-measured.
- `docker compose` stack: not started (CI only builds the images).
- Live Razorpay, Shiprocket/Delhivery and Cloudinary: **externally blocked** (no credentials;
  not simulated as success).
- Load figures come from Django's development server and `next start` on one Windows machine.
  They show relative cost only; real targets need a staging environment.
- Object storage in the stack is the local private store, not S3/Cloudinary.

## 8. Files changed

Backend: `config/settings/e2e.py` (new), `common/management/commands/seed_e2e.py` (new),
`payments/e2e.py` (new), `payments/services.py`, `payments/urls.py`, `printing/views.py`,
`manufacturing/services.py`, `manufacturing/views.py`, `catalog/services.py`; tests
`payments/tests/test_e2e_checkout.py` (6), `catalog/tests/test_demo_visibility.py` (3),
`manufacturing/tests/test_operator_console_list.py` (1), `printing/tests/test_printing_upload.py` (+1).

Frontend: `next.config.ts`, `playwright.config.ts`, `package.json`/lock (`@axe-core/playwright`,
`lighthouse`), `scripts/lighthouse.mjs`, `src/services/printing.ts`, `PaymentCheckout.tsx`,
`ProductInteractive.tsx`, `CatalogListing.tsx`, `card.tsx`, `loading.tsx` for products,
categories and shop, the support, orders, personalised, quotations and manufacturing pages, and
the contrast/heading fixes across pages and components; `src/__tests__/upload_errors.test.tsx`
(+1). E2E: `auth.setup.ts`, `stack.spec.ts`, `a11y.spec.ts`, `security.spec.ts`, `journeys/` (7
files), `support/` (2), `fixtures/` (4), `phase2.spec.ts` (expectation corrected).

Repository: `scripts/e2e_stack.py`, `scripts/load/locustfile.py`, `.github/workflows/ci.yml`
(`e2e` job), `.gitignore`, `frontend/openapi/schema.yml`, `docs/TESTING.md`, this report and
`docs/f3_baseline/`.

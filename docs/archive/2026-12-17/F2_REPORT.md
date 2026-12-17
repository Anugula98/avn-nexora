> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# F2 report: frontend baseline and repair (2026-12-10)

Base commit `3c2c5f1` (F1, pushed by the owner). Nothing from F2 is committed.
Machine: Windows 11, Node 22.15.1, npm 11.4.0, PostgreSQL 17.4 (backend checks).

## 1. Baseline (before any change)

All four steps passed on the first run: type-check, lint, 38 Vitest tests in 3 files, and the
production build (33 static pages). Raw output is in `docs/f2_baseline/` and the table is in
`docs/TESTING.md`. F2 step 2 therefore had no pre-existing failure to fix.

## 2. Final state

| Check | Result |
|---|---|
| `npm run typecheck` | Pass, including 31 contract checks and the negative cases |
| `npm run lint` (zero warnings) | Pass |
| `npm run test:coverage` | 11 files, 98 tests, 98 passed, 0 failed, 0 skipped |
| Coverage | Statements 26.66%, branches 25.82%, functions 20.69%, lines 27.24%; floor set at 26/25/20/27 |
| `npm run build` | Pass (33 static pages), also with no backend reachable |
| `npm run api:types` | Regenerated file is byte-identical to the committed one |
| Backend pytest (PostgreSQL 17.4) | 330 passed, 1 skipped (Razorpay test-mode keys not configured: externally blocked). Same as F1 |
| Backend ruff / CI mypy scope | Pass / pass (111 files) |
| `makemigrations --check`, ERD check | No changes / up to date |
| Fresh database: `migrate` + `schema_precheck --fail` | 0 problems |
| `spectacular --validate --fail-on-warn` | Pass; output byte-identical to the committed schema |

## 3. Defects found

| # | Severity | Defect | Code or test wrong? | Fix and proof |
|---|---|---|---|---|
| 1 | High (process) | The F1 CI gates (migrations in sync, empty-DB migrate + precheck, schema diff, deploy checks, ERD) never reached GitHub. `ci.yml` history has no F1 commit | — | Re-added in `ci.yml`. **The push may need a token with `workflow` scope**; see section 6 |
| 2 | Medium | Admin supplier list showed "—" for code and "undefined days" for lead time: the serializer omitted `code` and `lead_time_days` | Code (backend) | Fields added to `SupplierSerializer` (and missing ones to `WarehouseSerializer`). `inventory_contract` test failed type-check first, passes now |
| 3 | Medium | Goods receipts showed "Invalid Date": the client read `received_at`, the backend sends `received_date` | Code (frontend) | Client type and table fixed. `inventory_contract` test failed first ("Invalid Date"), passes now |
| 4 | Medium | A failed or unreadable 3D model left an empty grid with no message | Code | Loading moved out of the canvas; an alert is shown. `model_viewer` (2) failed first, pass now |
| 5 | Medium | `apiRequest` had no timeout: a hung request left the page busy forever | Code | 30 s default timeout, `timeoutMs` option, caller's abort still honoured. `api_client` timeout test failed first (hung), passes now |
| 6 | Low/Medium | A network failure showed the browser's raw "Failed to fetch" (upload, checkout and every page) | Code | `apiRequest` and the signed-URL upload now raise "Could not reach the server…". `upload_errors` and `api_client` failed first, pass now |
| 7 | Medium | Staff pages rendered their forms and buttons to users the backend refused (401/403), with only an error line above them | Code | Shared `AccessDenied`; 401 offers a sign-in link, 403 shows the refusal with no controls. `staff_access` 11 of 14 failed first, all pass now |
| 8 | Low | Staff tables showed a bare header when empty, with no loading state | Code | Loading and empty messages on 5 pages; covered by `staff_access` |
| 9 | Low | Four `<Button>`s nested inside `<Link>` (account, cart, orders, wishlist): invalid HTML, two focus stops for one action | Code | Links styled with `buttonVariants`. Found by the new `no_dead_buttons` guard, which failed first |
| 10 | Low | OpenAPI marked every response field optional, and method fields were untyped, so a typed client could not be checked | Code (backend schema) | `COMPONENT_SPLIT_REQUEST`, a hook marking readable response fields required, and `extend_schema_field` on 4 method fields |
| 11 | Low | Client `StockPolicy` and `Warehouse` types declared fields the model does not have | Code | Types corrected; caught by the contract checks |
| 12 | Low (pre-existing) | `mypy .` over the whole backend reports 22 errors in 11 files (scripts, printing, b2b, support, quotations, returns, tests). They exist on `3c2c5f1` and sit outside CI's mypy scope (`accounts audit common catalog inventory cart config`), so CI never saw them | — | Not fixed (backend, outside F2). F2 itself added one error in `catalog/serializers.py`; fixed before finishing |

One test of mine was changed after the fact: `checkout` "shows a fallback message when the
network fails" asserted the old generic text. Fix 6 deliberately replaced that text with the
connection message, so the expectation was updated. It still asserts the exact message and
that the button is re-enabled.

## 4. What was added

- **Typed API contract** (`frontend/openapi/schema.yml`, `src/services/generated/`,
  `src/services/contract/`). Unknown paths and client/server field mismatches fail `tsc`; CI fails
  if either generated file is stale. Workflow and exclusions are in `docs/TESTING.md`.
- **Tests**: 60 new tests in 8 files (`api_client`, `checkout`, `upload_errors`, `quote_page`,
  `staff_access`, `inventory_contract`, `model_viewer`, `no_dead_buttons`) and a shared fetch
  mock, `src/test/mockApi.ts`.
- **Coverage**: `npm run test:coverage` (v8) with a floor at the measured figure.
- **CI frontend job**: `npm ci`, generated-types check, lint, type-check, tests with coverage
  (report uploaded as an artifact), production build with no backend.

## 5. Files changed

Backend: `config/settings/base.py`, `common/openapi.py` (new), `catalog/serializers.py`,
`inventory/serializers.py`, `manufacturing/serializers.py`. No model or migration changes.

Frontend: `package.json`, `package-lock.json` (`openapi-typescript` 7.13.0,
`@vitest/coverage-v8` 5.1.2), `vitest.config.ts`, `eslint.config.mjs`, `openapi/schema.yml`,
`src/services/{api,catalog,inventory,media,printing,quotations}.ts`, `src/services/generated/`,
`src/services/contract/`, `src/test/mockApi.ts`, `src/components/layout/AccessDenied.tsx`,
`src/components/ui/button.tsx`, `src/components/printing/ModelViewer3D.tsx`,
`src/components/inventory/GoodsReceiptManagement.tsx`,
`src/components/storefront/AccountCollection.tsx`, the 7 `src/app/admin/*` pages,
`src/app/{account,cart,checkout,orders,wishlist}/page.tsx`, `src/app/legal/[slug]/page.tsx`,
`src/app/pages/[slug]/page.tsx`, `src/app/sitemap.ts`, 8 new test files.

Other: `.github/workflows/ci.yml`, `docs/TESTING.md`, `docs/f2_baseline/` (new), this report.

## 6. Not verified

- **CI on GitHub.** Nothing here ran on GitHub's Linux runners. In particular, the schema diff
  step assumes `spectacular` output is identical on Linux and Windows (two local runs were
  identical). The first CI run is the real test.
- **Workflow push permission.** The F1 `ci.yml` changes never landed, probably because the push
  token lacked `workflow` scope. If F2's push also skips `ci.yml`, none of the new gates run.
- **Uncovered features.** 11 features named in the plan have no frontend tests (inventory table
  in `docs/TESTING.md`). Staff pages are tested for access and empty states only.
- **Payments.** Razorpay checkout and verification are not exercised. Live test-mode keys are
  externally blocked; no success was simulated.
- **Real browser.** WebGL rendering, layout and the 3D scene are untested in a browser; jsdom
  only checks the fallbacks. E2E (Playwright) belongs to F3. Docker builds were not run.

## 7. First CI run on GitHub (after push of `5aa7b47`)

Two jobs failed; both were environment differences that local runs could not show.

| # | Severity | Defect | Fix and proof |
|---|---|---|---|
| 13 | High | The root `.gitignore` rule `media/` (meant for uploads) also matched `frontend/src/components/media/`. The 18 Phase 13 media components and `OptimizedImage.test.tsx` (32 tests) were never in the repository. CI ran 66 tests instead of 98, and branch coverage fell to 23.82%, below the 25% floor | Rule anchored to `/media/` and `backend/media/`. **The 18 files must now be committed.** None is imported by committed code, which is why CI still built |
| 14 | Medium | `schema.yml` differed between Windows and Linux. drf-spectacular guesses the path prefix with `os.path.commonpath`, which returns `\\api\\v1` on Windows, so no prefix was stripped: operation ids were `api_v1_*` locally and `v1_*` on CI | `SCHEMA_PATH_PREFIX` set explicitly. `common/tests/test_openapi_schema_portable.py` generates the schema with Windows and Linux path functions and requires identical output; it failed first (347 operations differed) and passes now. Operation ids are now `wishlist_retrieve` style, tagged by app |

The F2 coverage floor was measured with the media test present, so it stays at 26/25/20/27; CI
will meet it once the media files are committed.

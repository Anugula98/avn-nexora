# Testing strategy

What is tested, with which tool, and how to run it. Results of earlier runs are in the [test run history](TEST_RUN_HISTORY.md).

## Levels

| Level | Tool | Checks | Size on 2026-12-20 |
| --- | --- | --- | --- |
| Backend: unit, service, API | pytest on PostgreSQL | Business rules, permissions, database rules, outside systems with stand-ins | 1,724 tests |
| Backend, second opinion | pytest on SQLite | The same without locks and triggers | CI only |
| Shop: unit and component | Vitest | Components, helpers, API contract | 321 tests in 40 files |
| Journeys in a browser | Playwright | Purchase, orders, companies, custom print, personalised, support, security headers | 7 CI suites |
| Accessibility | axe, Lighthouse | WCAG rules that a tool can check | In the browser suites |
| Label printing | pytest (`labels`, `labelprint`), Vitest (`label_*`, `variant_picker`) | Layouts, barcodes, PDF and ZPL, print queue, signing, replay, retention, staff screens. Implemented and tested on Linux; not yet proven on Windows or real printers | 82 backend tests; 38 shop tests in 4 files (2026-12-20) |
| Print agent | `go test -race ./...` in `print-agent/` | The Windows agent's protocol, signatures, ZPL allow list, shared test vectors | CI job `print-agent`; Linux only |
| Agent end to end | `print-agent/e2e/run_e2e.py` | The compiled agent against a real Django server: enrolment, one print, replay refused, tampering refused, revoke. Dry-run file, no printer | By hand; needs Go and PostgreSQL; not in CI |
| Static | ruff, mypy, ESLint, TypeScript | Style, types | Whole code |
| Supply chain | pip-audit, npm audit, Trivy | Known holes | CI |
| Operations | `scripts/ops/` | Restore, outages, rollback | By hand |
| Outside systems, live | Opt-in tests and controlled orders | Razorpay test mode; the rest at launch | By hand |

## Run it

| What | Command |
| --- | --- |
| Lint and types | `.\scripts\lint.ps1` or `make lint` |
| Backend and shop tests | `.\scripts\test.ps1` or `make test` |
| One backend module | `cd backend`, then `pytest orders` |
| Browser journeys | `cd frontend`, then `npx playwright test --project=chromium` |
| Documentation | `cd backend`, then `python scripts/validate_docs.py` |
| Label printing | `cd backend`, then `pytest labels labelprint`; `cd frontend`, then `npx vitest run src/__tests__/label_ src/__tests__/variant_picker` |
| Print agent | `cd print-agent`, then `go test -race -count=1 ./...` |
| Agent end to end | `cd print-agent`, then `python e2e/run_e2e.py` with `PGHOST`, `PGUSER`, `PGPASSWORD` set (creates and drops its own database) |

Playwright starts its own database, API and shop through `scripts/e2e_stack.py`. It needs PostgreSQL and Redis 6.2 or later; with an older Redis set `E2E_STACK_ARGS=--eager-tasks`. On Windows set `E2E_PYTHON` to the `python.exe` of the virtual environment.

## Settings for tests

| Settings | Database | Use |
| --- | --- | --- |
| `config.settings.test` (default) | PostgreSQL from `POSTGRES_*` | The reference |
| `config.settings.test_postgres` | PostgreSQL from `DATABASE_URL` | When only a URL is at hand. Never a hosted server |
| `config.settings.ci` | PostgreSQL from `POSTGRES_*` | CI |
| `config.settings.test_sqlite` | SQLite in memory | Second opinion in CI |

All run without a transaction per request, like production. `TEST_ATOMIC_REQUESTS=1` switches to the other mode; CI runs the money tests that way too.

Install the versions from `backend/pyproject.toml` before you trust a local run: `pip install -e "./backend[dev]"`.

## Rules

1. A fix comes with a test that failed before it.
2. Use PostgreSQL. SQLite ignores row locks.
3. Build real parent records with `make_order()` and `make_variant()` from `common.testing`. An order must satisfy total = subtotal − discount + tax + shipping.
4. Never call an outside company in a normal run. Test settings remove the real keys.
5. Do not lower the coverage floor to make CI pass: 80% for the backend, the values in `frontend/vitest.config.ts` for the shop.
6. A new route must be in the permission tests, see [API standards](../07-api/API_STANDARDS.md#rules-for-a-new-route).
7. Never combine `select_for_update()` with `select_related()` over an optional relation. `common/lockguard.py` fails the test run:

```python
# Wrong on PostgreSQL
Order.objects.select_for_update().select_related("user").get(pk=pk)

# Right
Order.objects.select_for_update(of=("self",)).select_related("user").get(pk=pk)
```

## API types

`frontend/openapi/schema.yml` is the contract. `npm run typecheck` fails when the shop calls a path that does not exist or expects another answer; `src/services/contract/checks.ts` compares the types. How to regenerate: [build and release](../11-devops/BUILD_AND_RELEASE.md#generated-files).

## What tests cannot show

- That a courier, mail provider, scanner or Cloudinary account really works with our settings
- Speed and capacity on the real host
- Use with a screen reader or only a keyboard

These are open points in the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md).

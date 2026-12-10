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

- **Playwright End-to-End & Accessibility Suites:**
  Requires running backend + frontend stack:
  ```powershell
  cd frontend
  npx playwright test
  ```
  Covers `shop.spec.ts`, `checkout.spec.ts`, `phase2.spec.ts`, `phase3c.spec.ts`, `phase3e.spec.ts`, `phase4d.spec.ts`, `phase5d.spec.ts`, and `accessibility.spec.ts`.

- **Load Tests:**
  - k6: `k6 run scripts/loadtest_k6.js`
  - Locust: `locust -f scripts/locustfile.py`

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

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

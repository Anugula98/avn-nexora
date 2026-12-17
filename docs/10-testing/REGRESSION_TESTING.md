# Regression testing

How we make sure that a change does not break something else.

| When | What runs |
| --- | --- |
| While working | Tests of the changed module; lint and types |
| Before a push | Full backend and shop tests, when the change touches money, stock, rights or the database |
| Every push to `main` and every pull request | All CI jobs. Each Chromium journey runs three times |
| Before production | CI green, then the walk through staging from [build and release](../11-devops/BUILD_AND_RELEASE.md) |
| After an incident | A test that shows the fault, then the fix |

## Guards that run with every test run

| Guard | Stops |
| --- | --- |
| `common/tests/test_permission_matrix.py` | A route without a decision who may use it |
| `common/tests/test_access_by_role.py` | Access to another person's records |
| `common/tests/test_lock_pattern_guard.py` | Locks that fail on PostgreSQL |
| `common/tests/test_transaction_guard.py` | Unsafe error handling in transactions |
| `common/tests/test_private_files.py` | Private files with a public address |
| `inventory/tests/test_stock_paths.py` | Stock changes without a ledger entry |
| `common/tests/test_beat_schedule.py` | A scheduled job that does not exist |
| `frontend/src/services/contract/checks.ts` | API answers that the shop does not expect |

## Unreliable tests

- **Purchase on WebKit iPad** stops now and then on Windows and passes on Linux in CI. The cause is not known ([PROD-101](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-101)).
- **Tests with 50 or 100 connections** can time out on a busy computer. Set `DB_CONNECT_TIMEOUT=120` and run them alone.

Do not mark a test as skipped to get a green run. Find out whether the code or the test is wrong, and write down the result.

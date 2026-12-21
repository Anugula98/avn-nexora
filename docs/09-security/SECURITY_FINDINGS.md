# Security findings

What the security passes found, with the state of each finding, and the written exceptions. Open points also have a number in the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md). No penetration test has been done.

## Security pass A5 (2026-12-14)

### What was run

PostgreSQL 17.4, fake payment and courier providers.

| Check | Result |
| --- | --- |
| `pip-audit`, backend packages | No known vulnerabilities, apart from `pip` itself in the local test environment (CI and the image upgrade it) |
| `npm audit`, all packages and `--omit=dev` | 0 vulnerabilities |
| Container images | Trivy in GitHub CI, run 49326865804 (commit `2254256`), HIGH and CRITICAL. Shop: 0. Both backend images: 47 HIGH, 0 CRITICAL, all in Debian packages **without a fix** (F4: 89 and 1). One finding had a fix, in `pip`: S-A5-09. CI fails on any finding that has a fix |
| All 273 API routes: visitor, and customer on staff routes | `common/tests/test_permission_matrix.py`: passed |
| All staff routes for each of the 11 staff roles | `common/tests/test_access_by_role.py`: passed after fixes |
| Every route with an id, as four strangers | Same file: passed after fixes |
| `check --deploy` with production settings | No issues, nothing silenced. CI fails on any warning |
| API schema | Builds with no warnings. CI fails on a warning or a stale copy |
| Logs and stored data, `scripts/ops/secret_scan.py` | No secret or card data in the logs of the A4 and A5 browser runs (7,638 lines, A5 at DEBUG) and 645 database columns. One match was checked by hand: a test search text that ends in a timestamp. [`a5_evidence/secret_scan_report.json`](../a5_evidence/secret_scan_report.json) |
| Tracked files, for keys and tokens | One Razorpay test key with its secret in an archived document: S-A5-05 |

### Findings

Each "Fixed" has a test in `test_access_by_role.py` that failed before the fix, unless stated.

| ID | Finding | Severity | Status |
| --- | --- | --- | --- |
| S-A5-01 | **Any customer could read another customer's orders and email address.** Registering a company made them its admin, even before verification. They could then attach any customer by number, without that person being asked; the answer showed the email address, and the company pages listed that person's orders. | **High** | **Fixed.** Only staff add members. An invitation the person accepts would let companies do it again: [PROD-053](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-053) |
| S-A5-02 | **A company could set its own prices.** A purchase order takes prices typed by the buyer, and the company's own approver could turn it into an order to pay at those prices (tested: a ₹1,500 item at ₹1). Needed a company verified by staff. | **High** | **Fixed.** Without staff, only prices from an accepted quote, or not below the catalogue or agreed price, become an order |
| S-A5-03 | A customer could register a warranty on anyone's order, for a product never bought, with any length. | Medium | **Fixed.** Own paid order, product in that order, length from the catalogue |
| S-A5-04 | Anyone signed in could file a warranty claim with another customer's serial number. | Low | **Fixed** |
| S-A5-05 | The Razorpay test key and its secret were still in `docs/archive/2026-12-11/docs/PROVIDER_CONFIGURATION_SUMMARY.md`. F4 reported them removed from the files. | Medium | **Removed**; no automated test. Still in git history: [PROD-024](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-024) |
| S-A5-06 | Four routes answered 500 instead of 404 for an unknown number (approve and inspect a return, ship an order, production status). | Low | **Fixed** |
| S-A5-07 | Both backend images contained a compiler and its packages, which caused most of the open HIGH findings. One of them opens files from strangers. | Low | **Fixed** in the Dockerfiles: every package has a ready-made Linux version. Confirmed by the CI scan. |
| S-A5-08 | A company member can request a tax invoice for an order that is not paid yet. Needed for credit terms, but prepaid orders are not excluded. | Low | **Open**: [PROD-054](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-054), a question for the accountant |
| S-A5-09 | The CI scan reported `setuptools` 70.3.0 (CVE-2025-47273) in both backend images. It is a part of setuptools bundled inside `pip`; the vulnerable code (`PackageIndex`) is not in it. This also explains the old copy in S-F4-06. | Not exploitable | **Fixed** and confirmed by CI run 49330394013: `pip` is removed from both images, the servers do not use it |
| S-L61 | A visitor could avoid the limits on sign-in, sign-up and password reset, and put a false address in the audit log, by sending a different `X-Forwarded-For` each time. Found 2026-12-15. | Medium | **Fixed in code**, test `common/tests/test_client_ip.py`. Not yet checked on Render: see step 7 of [PRODUCTION_RENDER.md](../11-devops/PRODUCTION_RENDER.md) |
| S-1215-01 | With the mail server down, a password reset failed with an error for real accounts only, which showed a stranger who has an account. Found 2026-12-15. | Low | **Fixed**, test in `common/tests/test_mail_settings.py` |

### Written exceptions

| What | Why it stays | Owner | Until |
| --- | --- | --- | --- |
| 47 HIGH findings in each backend image, in Debian packages that have **no fix** from Debian: util-linux (36), ncurses (4), sqlite (3), systemd (2), acl (1), perl (1) | There is nothing to install. They need a local user who mounts disks or opens crafted files with these tools. The app runs as an ordinary user, does not call them, and uses PostgreSQL, not SQLite. CI fails as soon as a fix exists | Project owner (**approval pending**) | Review before launch, then monthly |

No other critical or high finding is open. Open medium finding: the test key in git history ([PROD-024](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-024)).

## Security pass F4 (2026-12-11)

### What was run

| Check | How | Result |
| --- | --- | --- |
| Python dependencies | `pip-audit` on the backend environment | **No known vulnerabilities.** The project package itself is not on PyPI, so it was not audited |
| npm dependencies | `npm audit`, all packages and `--omit=dev` | **0 vulnerabilities** in both |
| Container images | Trivy 0.58.1 (`--scanners vuln --severity HIGH,CRITICAL`) on locally built `backend/Dockerfile` and `frontend/Dockerfile` images, before and after fixes | Frontend: 35 → **0**. Backend: 91 → 90, of which 89 have **no fix available** in Debian 13. Summary: [`f4_evidence/image_scan_summary.json`](../f4_evidence/image_scan_summary.json) |
| Permission matrix | `backend/common/tests/test_permission_matrix.py`. Routes are enumerated from the URL resolver, so new routes are covered automatically. Covers all 277 `api/` routes, with every method each one serves | **581 cases pass** (PostgreSQL 17.4): 362 anonymous cases and 217 customer-on-staff-route cases, plus 2 checks of the matrix itself. On its first run it caught 4 public routes missing from the allow-list (published CMS content; reviewed and added) |
| Logs and stored data | `scripts/ops/secret_scan.py` over the backend, Celery and Next.js logs of two e2e runs at `LOG_LEVEL=DEBUG` (13,830 lines; 16 sign-ins, payments and refunds), and over all 651 text/JSON columns of the e2e database | **0 findings.** The scanner was first checked against a planted sample and found all 7 kinds: the known password, a card number, a CVV, a Razorpay key, a bearer token, a password hash and a password field. Report: [`f4_evidence/secret_scan_report.json`](../f4_evidence/secret_scan_report.json) |

The scan searched for: the demo password actually used by the e2e run; card numbers that pass a Luhn check; CVV values; Razorpay keys; bearer tokens; JWTs; private keys; AWS keys; Django password hashes outside `accounts_user.password`; and `password` fields with values.

### Findings of F4

Severity is for production unless stated. "Fixed" means a test failed before the fix and passes after it, unless the entry says otherwise.

| ID | Finding | Severity | Status |
| --- | --- | --- | --- |
| S-F4-01 | `/metrics` answered anyone, and Nginx proxies it publicly. It exposed order counts, payment failures and support figures. | Medium | **Fixed.** Bearer token `METRICS_TOKEN`; 404 when unset (`common/tests/test_observability_phase6d.py`) |
| S-F4-02 | Starting a payment checked ownership only when `REQUIRE_RAZORPAY` was set. With the fake provider (staging, development) anyone with an order number could start a payment and read back the amount. Production sets `REQUIRE_RAZORPAY = True`, so production was not exposed. | Low (prod) / Medium (staging) | **Fixed.** `payments/tests/test_initiate_access.py`. The existing timeout test now sends the order token, because it tests the timeout path, not access |
| S-F4-03 | The frontend container ran as root. | Medium | **Fixed.** `USER node` (checked with `docker run … id`); no automated test |
| S-F4-04 | The frontend image had 35 HIGH/CRITICAL vulnerabilities, all in the npm bundled with `node:22-alpine`, which the server never uses. | Medium | **Fixed.** npm removed from the runtime image; rescan shows 0 |
| S-F4-05 | No `.dockerignore`. Local builds copied `.venv`, `db_manual_test.sqlite3`, `media/`, `private_storage/` (customer uploads), caches and `.env.local` into the build context and the backend image. | Medium | **Fixed.** `.dockerignore` for backend and frontend; rebuilt image checked |
| S-F4-06 | The backend image had `setuptools` 70.3.0 (CVE-2025-47273) from the base image. | Low | **Fixed** at runtime: 84.2.1 is installed. Trivy still sees the old copy in the base image layer, hidden by the upgrade |
| S-F4-07 | The backend image has 89 HIGH and 1 CRITICAL OS-package vulnerabilities with no Debian fix yet. Most come from `linux-libc-dev` (kernel headers, not the running kernel), pulled in by `build-essential`; the rest are in util-linux, ncurses, perl, sqlite and systemd libraries. | Low (not reachable from the app as far as reviewed) | **Compiler removed in A5** (S-A5-07). The rest has a written exception above |
| S-F4-08 | `backend/db_manual_test.sqlite3` was tracked in git: test data, 1 `example.com` user (not a superuser) with a password hash, and 3 orders. | Low | **Fixed.** Removed from git and disk on the owner's instruction; `*.sqlite3` is git-ignored |
| S-F4-09 | Backend dependencies are installed from version ranges with no lock file, so an image can resolve different versions from the audited environment. | Low | **Built 2026-12-21:** `backend/requirements.lock`, used by the images and CI. Open until CI has built with it ([PROD-090](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-090)) |
| S-F4-10 | `SUPPORT_INBOUND_WEBHOOK_SECRET` was never read from the environment, so inbound email was always refused. It failed closed, so this was a functional problem, not an exposure. | Medium (functional) | **Fixed.** `support/tests/test_inbound_secret_setting.py` |
| S-F4-11 | The earlier permission tests (test_api_permissions.py and test_permissions.py in `backend/config/tests`) were deleted on 2026-12-07 in commit fb24472, before F1. They imported `django.contrib.auth.models.User` and a non-existent `accounts.models.UserProfile`, so they could never have run. | Info | **Replaced** by the permission matrix |
| S-F4-12 | The OpenAPI schema and Swagger UI were public. They list routes, not data. | Info | **Fixed** 2026-12-16: hidden in production ([PROD-021](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-021)) |
| S-F4-13 | The order lookup token is compared with `==`, not in constant time. The token has 192 random bits, so a remote timing attack is impractical. | Low | **Fixed 2026-12-21:** `secrets.compare_digest`; tested in `orders/tests/test_guest_token.py` |
| S-F4-14 | If `RAZORPAY_WEBHOOK_SECRET` is empty, webhook checks fall back to the key secret. Razorpay signs webhooks with the webhook secret, so the effect is rejected webhooks, not accepted forgeries. | Low | **Fixed 2026-12-21:** no fallback; without the secret every webhook is refused and the start-up check names it |
| S-F4-15 | Razorpay **test-mode** key ID and secret were committed as defaults in `backend/config/settings/manual_test.py` and in the old guide LOCAL_DEPLOYMENT.md. Test mode moves no real money, but anyone with the repository could use the sandbox account. The F4 secret scan searched logs and the database, not the repository, so it missed them. | Medium | **Removed from the files** (the last copy in A5, S-A5-05); still in git history. **Regenerate the key secret** ([PROD-024](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-024)) |
| S-F4-16 | Login accepted a POST without a CSRF token (login CSRF). Found on Render staging. | Medium | **Fixed** in code, test `accounts/tests/test_login_csrf.py`; needs redeploy |
| S-F4-17 | Storefront pages on Render had no HSTS / `X-Frame-Options` / `nosniff` (nginx set them in compose only). | Medium | **Fixed** in `next.config.ts`; needs redeploy |
| F3-11 | TOTP codes can be replayed for about 90 s. | Medium | **Fixed** ([PROD-015](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-015)). `accounts/tests/test_totp_single_use.py` |
| S-L55 | The Django admin and Wagtail login pages accepted a password alone, also for accounts with two-step login on, and that session worked for the staff API. An open session could also replace the two-step secret. | High | **Fixed** ([PROD-055](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-055)). `accounts/tests/test_two_step_staff.py` |

### Phase 6B findings (before F1; not re-verified in F4 unless stated)

| ID | Summary | Status in F4 |
| --- | --- | --- |
| SEC-01 | MFA forced for staff roles handling money or customer data | Not re-verified (code present: `accounts/rbac.py`) |
| SEC-02 | JSON-LD `</script>` escaping in CMS and legal pages | Not re-verified |
| SEC-03 | Open redirects and dangerous URL schemes blocked in CMS serializers | Not re-verified |
| SEC-04 | RBAC default-deny and object isolation | Default-deny re-verified for every route by the permission matrix; object isolation is covered by per-feature tests |
| SEC-05 | `pip-audit` and `npm audit` clean | Re-run in F4: clean |

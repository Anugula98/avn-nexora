> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Roadmap

Status of the phased plan (PF, Phase A to C). **Launch status: NO-GO**; the project owner decides.
Open launch blockers are in [`LAUNCH_GATE.md`](LAUNCH_GATE.md).

Status words: *implemented* (code exists), *tested* (a test for it ran; database and providers
named), *pending*, *externally blocked*.

## Priority fixes (PF)

| Item | Status | Evidence |
| --- | --- | --- |
| PF1 Webhook idempotency | Tested | 2026-12-13, commit `499a363`. PostgreSQL 17.4, fake provider, both transaction modes: `payments/tests/test_webhook_idempotency.py`, `common/tests/test_transaction_guard.py` |
| PF2 One transaction policy | Tested | Same commit. [`ARCHITECTURE.md`](ARCHITECTURE.md), "Transactions" |
| PF3 Lint and CI | Tested | ruff and mypy clean; all 11 GitHub CI jobs passed on `9c6a77f` (2026-12-13) |
| PF4 Skipped tests | Tested | 4 Razorpay sandbox tests passed in test mode on 2026-12-13; skipped without keys |
| PF5 Seller review | Done | Input to P1.1 |

## Phase A, session A1

| Item | Status | Evidence |
| --- | --- | --- |
| P1.1 Seller | Tested | 2026-12-13. PostgreSQL 17.4, fake provider: full suite 1102 passed, 4 skipped. `checkout/tests/test_seller.py`; migrations run on an empty database and on one seeded with the previous code, including rollback. Live on staging as `9c6a77f`: seller record and an existing order checked by reading pages; no invoice has been issued there |
| P1.2 Sales channel | Tested | 2026-12-14. PostgreSQL 17.4, fake provider: full suite 1114 passed, 4 skipped. `orders/tests/test_sales_channel.py`; migrations run on an empty database and on one seeded with the previous code, including rollback. Not yet on staging |
| P1.3 Single stock ledger check | Tested | 2026-12-14. PostgreSQL 17.4, fake provider: full suite 1153 passed, 4 skipped. `inventory/tests/test_stock_paths.py`, `inventory/tests/test_stock_reconciliation.py`. No migrations. The daily check needs the background worker (L-30), so it does not run on staging yet. Open: L-48, L-49, L-50 |
| P1.4 Domain events | Tested | 2026-12-14. PostgreSQL 17.4, fake provider: full suite 1173 passed, 4 skipped. `events/tests/test_events.py`. Migration `events/0001` tested on an empty and a seeded database, with rollback. The publisher needs the background worker (L-30): until it runs, events are saved but stay unprocessed. Old events are not cleaned up yet |
| P1.5 Accounting export | Tested | 2026-12-14. PostgreSQL 17.4, fake provider: full suite 1193 passed, 4 skipped. `accounting/tests/test_accounting_export.py`, `ACCOUNTING_EXPORT.md`. Migrations `accounting/0001`, `payments/0007`, `payments/0008` tested on an empty and a seeded database, with rollback. Needs the background worker (L-30) and an accountant's review of the formats |

## Phase A, session A2

| Item | Status | Evidence |
| --- | --- | --- |
| A2 Regression: API contract, shop and browser tests | Tested | 2026-12-14, commit `c2b3d53`: all 11 GitHub CI jobs passed, with every Chromium spec three times in a row. PostgreSQL 17.4, fake providers: every Chromium spec passed three times in a row (289), axe clean, Lighthouse accessibility 100. One open failure: purchase on WebKit iPad, seen only on Windows (WebKit passes on CI). [`TESTING.md`](TESTING.md), "Regression session A2". |

## Phase A, session A3

| Item | Status | Evidence |
| --- | --- | --- |
| A3 Cloudinary and file handling | Tested; live account externally blocked (L-05) | 2026-12-14, commit `f796f99`: all 11 GitHub CI jobs passed. PostgreSQL 17.4, stand-in for Cloudinary: full suite 1274 passed, 4 skipped. `common/tests/test_private_files.py`, [`DEPLOYMENT.md`](DEPLOYMENT.md) "Uploaded files and Cloudinary", [`TESTING.md`](TESTING.md). Migration `returns/0006`. Open: L-24, L-51 |

## Phase A, session A4

| Item | Status | Evidence |
| --- | --- | --- |
| A4 Operations evidence | Tested; staging parts externally blocked (L-08 to L-11, L-30) | 2026-12-14, commit `0800177`: all 11 GitHub CI jobs passed. Restore, four outages and a rollback PASS on a local stack: [`DEPLOYMENT.md`](DEPLOYMENT.md), `a4_evidence/`. PostgreSQL 17.4, fake providers: full suite 1262 passed, 4 skipped. No migrations. Open: L-52 |

## Phase A, session A5

| Item | Status | Evidence |
| --- | --- | --- |
| A5 Security pass and documentation | Tested, also in CI (run 49330394013 on `3708e71`, all jobs) | 2026-12-14, commit `2254256`: 10 of 11 GitHub CI jobs passed, including every browser; the image scan stopped on S-A5-09, since fixed. PostgreSQL 17.4, fake providers: 1289 passed, 4 skipped (Razorpay test keys not set). Two high findings fixed (company accounts). [`SECURITY.md`](SECURITY.md) section 2, `common/tests/test_access_by_role.py`. No migrations. Open: L-24, L-53, L-54, and the owner's approval of the exception for Debian packages without a fix |
| A6 Owner handoff checklist | Checklist written; **every step externally blocked** (owner) | 2026-12-14. [`OWNER_CHECKLIST.md`](OWNER_CHECKLIST.md), final report [`PHASE_A_REPORT.md`](PHASE_A_REPORT.md). New: L-56 (High, courier requests; repaired for Delhivery and Shiprocket 2026-12-15, chosen by admin flags, live check pending), L-57 (PIN codes). Accountant: name and date pending. Lawyer: name and date pending |

## Production setup (2026-12-15)

| Item | Status | Evidence |
| --- | --- | --- |
| Courier connections, chosen by flag (L-56) | Tested with stand-ins; live check externally blocked (L-03) | Commits `00ef079`, `7f41d01`, `679280e`; GitHub CI green on the last two |
| Email start-up checks and mail outages (L-59) | Tested | PostgreSQL 17.4, fake providers: full suite 1392 passed, 4 skipped. `common/tests/test_mail_settings.py`. No migrations |
| Verification email can be sent again (L-58) | Tested | PostgreSQL 17.4, fake providers: full suite 1399 passed, 4 skipped. `accounts/tests/test_resend_verification.py`. No migrations |
| Production on Render (L-60) | File and steps written; creating it is externally blocked (owner) | `render.production.yaml`, [`PRODUCTION_RENDER.md`](PRODUCTION_RENDER.md); local rehearsal in [`TESTING.md`](TESTING.md) |

## Later

Gate G-A (not met: see `PHASE_A_REPORT.md`), Phase B, gate G-B and Phase C (C1 to C6), all pending. POS, offline
sync, cycle counts, marketplaces and multi-vendor are backlog items and stay behind feature flags.

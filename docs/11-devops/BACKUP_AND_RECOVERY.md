# Backup and recovery

How data is saved and brought back. For large losses see [disaster recovery](DISASTER_RECOVERY.md).

**There is no scheduled backup yet** ([PROD-008](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)).

## What must be saved

| Data | How | Can it be built again? |
| --- | --- | --- |
| PostgreSQL | Point-in-time restore of the Neon plan; a branch before each release | No |
| Files at Cloudinary | Cloudinary's own backup, to be switched on | No |
| Invoice PDFs | — | Yes, from the database |
| Credit note PDFs | With the files | The record stays; the PDF is not built again |
| Settings and keys | Password manager | No |
| Redis | — | Not needed |

## Tools and targets

- **`scripts/ops/restore_drill.py` (F4):**
  - `pg_dump -Fc` the source database.
  - Restore it into a **new, empty** database.
  - Compare exact row counts per table.
  - Run `migrate --check` and `check` on the copy.
  - With `--files`: back up and restore the private files too, and compare checksums (A4).
  - Run smoke checks: `/healthz`, `/readyz`, product listing, every order and invoice readable, and with a customer login: a past order and its invoice download, from the restored file (A4).
  - Writes a JSON report.
- **`scripts/backup.ps1` and `scripts/restore.ps1` (older):**
  - They dump plain SQL through `docker compose exec`.
  - `restore.ps1` refuses a database that already has tables. The check was tested with a stand-in for `docker`, not with a real backup.
  - Prefer the drill script's method for real restores. The `.ps1` scripts were **not run** in F4.
- **Targets (set 2026-12-14, the project owner confirms them under [PROD-008](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)):**

  | | Target | Needs |
  | --- | --- | --- |
  | Most data that may be lost (RPO) | 4 hours (owner, 2026-12-30; before: 15 minutes) | A dump every 4 hours, copied off the server. 15 minutes would need continuous backup of the database |
  | Time until the shop works again (RTO) | 1 hour | Someone who is reached by the alert, and access to the database host |

  The older 30-minute RTO assumed a person already at the keyboard. The Oracle server
  meets the RPO since 2026-12-30 ([runbook, section 9](ORACLE_SERVER_RUNBOOK.md#9-backups)).
- **Files:** invoices can be rebuilt from the database. Customer models, photos and attachments
  cannot: with Cloudinary, turn on its backup; with a disk, back up `PRIVATE_STORAGE_ROOT`.

## Restore drill, 2026-12-14 (A4)

Local PostgreSQL 17.4, demo data (215 tables, 2,431 rows, 338 private files in a local folder).
**PASS.** Report: [`a4_evidence/restore_drill_report.json`](../a4_evidence/restore_drill_report.json).

| Step | Seconds |
| --- | --- |
| Back up the database and files | 0.8 |
| Restore the database into a new one | 38.1 |
| Restore the files | 1.0 |
| Compare every row count, `migrate --check`, `check` | 15.6 |
| Login, catalogue, a past order, its invoice | 5.7 |
| **Recovery in total** | **60.5** |

A stranger got 404 for the same order. The drill showed that an invoice looked for its file only in
the old server's folder; it now looks in this server's folder first. Real data will take longer.

```sh
export PG_BIN="C:/Program Files/PostgreSQL/17/bin" DRILL_LOGIN_PASSWORD=...
python scripts/ops/restore_drill.py --source avn_nexora_e2e --target avn_nexora_restore_drill \
  --replace --files backend/private_storage --login-email e2e-customer@demo.avnnexora.invalid
```

## Rollback rehearsal, 2026-12-14 (A4)

`scripts/ops/rollback_rehearsal.py` on the drill stack: a copy of the backend with one new nullable
column was deployed, an order was taken on it, then it was rolled back. **PASS.** Report:
[`a4_evidence/rollback_rehearsal.json`](../a4_evidence/rollback_rehearsal.json).

| Step | Seconds | Without an answer |
| --- | --- | --- |
| Backup | 0.5 | |
| Migrate forwards | 6.0 | |
| Switch to the new version | 5.4 | 2.9 |
| Switch back to the old code (works on the new database) | 5.5 | 2.2 |
| Reverse the migration and check | 10.8 | none |
| **Rollback in total** | **16.7** | |

The order taken on the new version was still there. Not covered: container images, the shop's build
and Render's traffic switch ([PROD-010](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-010)).

## First drills, 2026-12-11 (F4)

| Drill | Result | Evidence |
| --- | --- | --- |
| Backup → restore into a clean database → smoke checks | **PASS** | [`f4_evidence/restore_drill_report.json`](../f4_evidence/restore_drill_report.json) |
| Fault: database down | **PASS** (after two fixes) | [`f4_evidence/fault_drill_report.json`](../f4_evidence/fault_drill_report.json) |
| Fault: payment failure visible in metrics | **PASS** (after adding `avn_payment_failed_attempts_total`) | same file |
| Fault: stuck queue (no worker; broker down) | **PASS** (after adding queue-depth and broker metrics) | same file |
| Schema rollback (each app's latest migration down and up) | **PASS** | [`f4_evidence/rollback_rehearsal.md`](../f4_evidence/rollback_rehearsal.md) |

Restore drill details:

- Source: `avn_nexora_e2e` after the e2e journeys ran. 210 tables, 2,000 rows.
- The dump was 994,652 bytes.
- Row counts matched in every table.
- `migrate --check` and `check` passed on the copy.
- Smoke checks: `/healthz` 200, `/readyz` 200, 7 products listed, customer sign-in 200, 8 orders and 8 invoices readable, ₹8,970.82 in captured payments.

## Not done yet

- Restore of a **production-sized** backup on the production database server version.
- Staging fault drills with real alert delivery. Needs a staging worker ([PROD-030](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-030)), a Prometheus and a person who receives the alerts ([PROD-011](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-011)).
- Restore of the staging database at its host (Neon), and of files kept in Cloudinary.
- A **deployment** rollback rehearsal on staging: previous images, previous frontend build and traffic switch.

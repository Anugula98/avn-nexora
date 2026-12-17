# Accounting export

`accounting` · Implemented; not reviewed by an accountant

## Business purpose

Gives finance the files an accountant needs.

## Design

A request row and a background job that builds a ZIP of CSV files. The content is cleared after its expiry date.

## Features

- Sales, credit notes, payments, refunds and stock files for a seller and period

## Rules

- The columns are described in the [accounting export guide](../../ACCOUNTING_EXPORT.md), and a test compares them.

## Screens

Django admin: *Accounting exports*.

## Permissions

`accounts.manage_finance`.

## Processes

[PROC-026](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None.

## Testing

File contents, columns, access and expiry.

## Known limitations

- Needs the background worker.
- No accountant has reviewed the formats ([PROD-006](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-006)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-042 | [`accounting.AccountingExport`](../../06-database/tables/accounting.md#db-042--accountingaccountingexport) | A finance request for the accounting files of a seller and period |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `load` | `accounting/files.py` | Everything that happened in the range, by Indian date. |
| `build_rows` | `accounting/files.py` | — |
| `totals` | `accounting/files.py` | — |
| `build_zip` | `accounting/files.py` | — |
| `request_export` | `accounting/services.py` | Save a new export and have it built in the background. |
| `build_export` | `accounting/services.py` | — |
| `mark_failed` | `accounting/services.py` | — |
| `is_available` | `accounting/services.py` | — |
| `make_link_token` | `accounting/services.py` | — |
| `open_link` | `accounting/services.py` | The export behind a download link, or PermissionDenied. Works only for who asked for it. |
| `build_export_task` | `accounting/tasks.py` | — |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| accounting exports | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [common](common.md), [invoices](invoices.md), [payments](payments.md), [tax](tax.md)
- **Used by:** no other module
- **Tests** in `backend/accounting/tests/`: `test_accounting_export.py`

<!-- generated:end -->

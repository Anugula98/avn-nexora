# Audit log

`audit` · Implemented

## Business purpose

Keeps a permanent record of who changed what.

## Design

One append-only table. Its model refuses updates and deletes. Services call `record_audit_event` in the same transaction as the change.

## Features

- Who, what, when, old and new values, IP address and browser

## Rules

- An audit entry can never be changed or deleted in the application ([BR-R03](../../01-business/BUSINESS_RULES.md)).

## Screens

Django admin: *Audit logs* (view only).

## Permissions

`accounts.view_auditlog`.

## Processes

Used by most processes.

## Integrations

None.

## Testing

Append-only behaviour. `common/transactionguard.py` checks that entries are written inside the transaction of their change.

## Known limitations

- No retention period is set. It is part of the data protection review ([PROD-007](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-007)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-005 | [`audit.AuditLog`](../../06-database/tables/audit.md#db-005--auditauditlog) | Who changed what, when and from where |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `forget_old_internet_addresses` | `audit/services.py` | Empty the internet address and browser of old entries; who did what stays. |
| `record_audit_event` | `audit/services.py` | Create an append-only audit log entry. |
| `list_audit_logs` | `audit/services.py` | Return recent audit log entries as serializable dicts. |
| `forget_old_internet_addresses_task` | `audit/tasks.py` | — |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `forget-old-internet-addresses` | `audit.tasks.forget_old_internet_addresses_task` | daily at 04:45 (Indian time) |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| audit logs | — |

### Dependencies and tests

- **Uses:** [common](common.md)
- **Used by:** [accounting](accounting.md), [accounts](accounts.md), [b2b](b2b.md), [catalog](catalog.md), [checkout](checkout.md), [cms](cms.md), [common](common.md), [editorial](editorial.md), [inventory](inventory.md), [invoices](invoices.md), [labelprint](labelprint.md), [labels](labels.md), [manufacturing](manufacturing.md), [media_master](media_master.md), [notifications](notifications.md), [orders](orders.md), [payments](payments.md), [pricing](pricing.md), [printing](printing.md), [promotions](promotions.md), [quotations](quotations.md), [returns](returns.md), [reviews](reviews.md), [shipping](shipping.md), [support](support.md), [tax](tax.md)
- **Tests** in `backend/audit/tests/`: `test_audit.py`

<!-- generated:end -->

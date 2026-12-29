# Data lifecycle

How long data stays, and what removes it. The lifecycle of each table is on its page in the [schema](DATABASE_SCHEMA.md). What the law requires is open; see the [retention policy](../14-compliance/RETENTION_POLICY.md).

## Four kinds of table

| Kind | Examples | What happens |
| --- | --- | --- |
| Setup data | Products, tax rates, settings | Kept. Switched off instead of deleted |
| Business record | Orders, payments, tickets | Kept. Nothing deletes it by itself |
| Ledger | Stock movements, audit log, invoices, events | Only added to; the model refuses changes and deletion |
| Temporary | Cart holds, accounting files, open uploads | Ends by itself, see below |

## What removes data

| Data | When | By |
| --- | --- | --- |
| Cart hold | 15 minutes | Job every 5 minutes; the row stays with status *expired* |
| Uploaded 3D file | 30 days, unless still needed | Hourly job; the row stays, the file goes |
| Unfinished upload | When its address has expired | Hourly job |
| Accounting export file | Its expiry date | Cleared; the request stays |
| Return photo, ticket file, personalised picture | 180 days after the case ended | Daily jobs; the return, ticket or order stays |
| Guest cart, checkout session | 30 days without change | Daily job |
| Handled payment webhook | 90 days | Daily job |
| Saved address | Any time | Customer |

## What nothing removes today

- Accounts of customers who want to leave ([PROD-091](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-091))
- Business events, the email log and the audit log ([retention policy](../14-compliance/RETENTION_POLICY.md))

## Path of an order

```mermaid
flowchart LR
    A[Cart] --> B[Checkout session]
    B --> C[Order with copies of names, prices and tax]
    C --> D[Payment and provider messages]
    D --> E[Invoice, frozen]
    C --> F[Shipment and scans]
    C --> G[Return and refund]
    G --> H[Credit note, frozen]
    E --> I[Accounting export]
    H --> I
```

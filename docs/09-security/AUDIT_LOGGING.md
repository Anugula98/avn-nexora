# Audit logging

Who did what. `audit.AuditLog` is the general log; some modules keep their own history as well.

## The audit log

Each entry holds the time, the person, the action, the record, old and new values, the internet address and the browser. The application can add entries but not change or delete them. Somebody with direct access to the database could.

| Area | Recorded |
| --- | --- |
| Django admin | Every record that staff add, change or delete |
| Accounts | Sign-in, failed sign-in, sign-out, changes of accounts and roles |
| Settings | Feature flags |
| Companies | Verification, members, credit terms, quotes, purchase orders, conversion |
| Support | Tickets, replies, service requests, reading of reports |
| Custom print | Uploads, checks, downloads, quotes, previews, approvals |
| Workshop | Every step of a print job, printer maintenance |
| Content | Published pages and blog posts |

Read it in Django admin under *Audit Logs* or at `/api/v1/admin/audit-logs/` with `view_auditlog`.

## Histories in modules

| History | Table |
| --- | --- |
| Order status | `orders.OrderStatusHistory` |
| Quote status | `quotations.QuoteStatusHistory` |
| Print job steps | `manufacturing.PrintJobEvent` |
| Service request steps | `support.ServiceRequestStatusHistory` |
| Stock | `inventory.InventoryMovement` |
| Prices | `pricing.PriceHistory` |
| Payment messages | `payments.PaymentEvent` |
| Business events | `events.DomainEvent` |
| Edits in Django admin | Django's own log, *History* on each record |

## Rules

- Write the entry in the same transaction as the change, so that neither exists alone.
- A refused sign-in must stay on record although the request fails. Such exceptions carry `# transaction-ok:` in the code.
- No passwords, tokens or card data in the values.

## Gaps

- Nothing removes or archives old entries, and no retention time is decided ([PROD-095](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-095)).
- 3D uploads through the shop server's address are recorded with that address, not the visitor's.

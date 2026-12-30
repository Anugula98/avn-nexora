# Retention policy

**Draft. The periods are not decided.** The column "Today" is what the software does; the owner, the accountant and a lawyer must fill in "Decided".

| Data | Today | Decided |
| --- | --- | --- |
| Orders, payments, invoices, credit notes | Kept for ever; nothing deletes them yet | 8 years after the financial year (for the rules of 2027, 2026-12-30). First due 1 April 2035 |
| Accounts | Kept; can be switched off | Open |
| Saved addresses | Until the customer deletes them | Open |
| 3D files | 30 days, setting in Django admin; longer while needed for an order | Open |
| Personalised pictures and previews | Deleted 180 days after the order ended, or after the last change of a design nobody approved (`RETENTION_CUSTOMER_FILE_DAYS`) | Open (180 days for now, owner 2026-12-29) |
| Return photos, ticket files | Deleted 180 days after the return or ticket ended (`RETENTION_CUSTOMER_FILE_DAYS`); the return and the ticket stay. A copy can stay longer in the backups | Open (180 days for now, owner 2026-12-29) |
| Guest carts, checkout sessions | Deleted after 30 days without change (`RETENTION_GUEST_CART_DAYS`, `RETENTION_CHECKOUT_SESSION_DAYS`) | Open (30 days for now, owner 2026-12-21) |
| "Notify me" email addresses | Kept; deleted with the account of that address | Open |
| Unsubscribed email addresses | Kept, so that they stay unsubscribed | Open |
| Support tickets | Deleted 730 days after they ended (`RETENTION_SUPPORT_TICKET_DAYS`) | 2 years (for the rules of 2027, 2026-12-30) |
| Audit log with internet addresses | The entries are kept; address and browser are emptied after 365 days (`RETENTION_SECURITY_LOG_DAYS`) | 1 year (for the rules of 2027, 2026-12-30) |
| Business events | Kept | Open |
| Handled payment webhooks | Deleted after 90 days (`RETENTION_PAYMENT_EVENT_DAYS`); waiting ones stay | Open (90 days for now, owner 2026-12-21) |
| Email log | Kept | Open |
| Accounting export files | Emptied after their expiry date | — |
| Server logs | As long as Render keeps them | Open |
| Backups | Depends on the Neon plan | Open |

After the decision, engineering builds the cleanup ([PROD-095](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-095)), and the privacy page names the periods. Technical details: [data lifecycle](../06-database/DATA_LIFECYCLE.md).

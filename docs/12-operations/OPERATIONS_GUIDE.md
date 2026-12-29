# Operations guide

Running the shop day by day. It applies from the first live day; staging has no worker, so many of these points cannot be seen there.

## Every day

| Look at | Where | Good | Otherwise |
| --- | --- | --- | --- |
| Paid orders that are not shipped | Django admin, *Orders* | None older than your promise | Ship, or write to the customer |
| Company orders not paid | *Orders*, filter *company payment* | None past the agreed days | Write to the company |
| Orders with *refund due* | *Orders*, filter | None | *Refund cancelled order in full (retry)* |
| Payment differences | *Reconciliation mismatches* | None open | [Solve them](TROUBLESHOOTING.md#money) |
| Returns that wait | *Returns* | None older than 2 days | Approve or inspect |
| Quotes that wait | `/admin/quotations` | None older than 24 hours | Answer |
| Failed emails | *Notification logs* | None | Check the mail provider |
| Stock differences | Mail to Inventory Managers | None | Tell engineering |
| Failed jobs | *Dead letter tasks* | None | Tell engineering |
| Errors | Sentry | No new one | Tell engineering |

## Every week

- Low stock and open supplier orders
- Coupons that end soon, pages with old dates
- Printer maintenance
- Tickets without an answer

## Every month

- Accounting export for the accountant
- Written security exceptions and staff accounts: [security checklist](../09-security/SECURITY_CHECKLIST.md#monthly)
- Cost and limits at Render, Neon and Cloudinary

## Invoices and refunds

| Case | Document | Who makes it |
| --- | --- | --- |
| Paid order | Invoice | The shop, after the payment |
| Company, prepaid | Invoice after the payment; before that send a quotation | The shop |
| Company, on credit | Invoice when the order ships, at the latest | The shop |
| Refund of an order with an invoice | Credit note | The shop |
| Order cancelled before it got an invoice, seller without GST | Refund receipt by email | The shop |
| Order cancelled before it got an invoice, seller with GST | GST refund voucher | Finance; the case is in *Reconciliation mismatches* as `credit_note_missing` |
| Returned goods without an invoice | Find out why the invoice is missing, then a credit note | Finance; same list |

## Useful commands

Render → service → *Shell*, or `docker compose exec backend …`.

| What | Command |
| --- | --- |
| Compare payments now | `python manage.py shell -c "from payments.services import reconcile_payments; print(reconcile_payments())"` |
| Compare stock now | `python manage.py shell -c "from inventory.tasks import reconcile_stock_task; print(reconcile_stock_task())"` |
| Check the settings | `python manage.py check --deploy` |
| Find broken data links | `python manage.py schema_precheck --soft` |
| Remove someone's two-step login | `python manage.py reset_two_step <email>` |
| Repair picture addresses, first only look | `python manage.py repair_cloudinary_urls --dry-run` |

## Who to call

Write names and phone numbers into a private document, not here: the repository is public. Needed: engineering, owner, accountant, and the support lines of Render, Neon, Razorpay, Delhivery and the mail provider.

When something is down, follow [support procedures](SUPPORT_PROCEDURES.md#incidents).

# Error handling

What happens when a part fails, and who has to act. Behaviour was measured locally on 2026-12-14 ([report](../a4_evidence/outage_drill_report.json)), not on staging.

## When a service fails

| Fails | Customers see | The system does | Staff do |
| --- | --- | --- | --- |
| PostgreSQL | "The shop is temporarily unavailable." Home page still opens | `/readyz` answers 503 | Follow the alert `BackendReadinessDown` |
| Redis | Everything works, but slowly | Sends saved emails and missing invoices when Redis is back | Follow `CeleryBrokerUnreachable` |
| Background worker | Nothing; invoices and emails are late | Catches up when it runs again | Follow `WorkerStopped` |
| Razorpay | "The order was saved. Retry to reopen payment." | Keeps the order for 30 minutes | Watch `PaymentProviderErrors` |
| Courier at checkout | Flat delivery charge of INR 149 | Logs the error | — |
| Courier at booking | — | Keeps the shipment as *failed* | Run *Create shipment* again |
| Mail server | Sign-up: "We could not send the confirmation email" | Tries order emails again for two days. Quote, ticket and workshop emails are lost | Check *Notification logs* |
| Cloudinary | Placeholder pictures; uploads fail with "try again in a few minutes" | Tries the file check again 5 times | — |
| Virus scanner | File stays *pending* or becomes *failed* | Never treats an unchecked file as clean in production | Check the scanner |

## When data does not match

| Difference | Found by | Where it shows | Who solves it |
| --- | --- | --- | --- |
| Payment or refund differs from Razorpay | Daily job | *Reconciliation mismatches* | Finance |
| Refund not sent after a cancellation | At once | Orders, filter *refund due* | Finance retries |
| Refund without credit note | At once | *Reconciliation mismatches* | Finance and accountant |
| Paid order without invoice | Job every 5 minutes issues it | Alert `PaidOrderWithoutInvoice` | Engineering, if it stays |
| Stock differs from the ledger | Daily job | Log, email to Inventory Managers, alert `StockMismatch` | Engineering |
| A record points to something that is gone | Daily job | Log | Engineering |

## Failed background jobs

A job that fails for good is saved in *Dead letter tasks* with its error, and the alert `CeleryDeadLetterQueueGrowing` fires. Nothing starts such a job again by itself, except work that a periodic job also looks for: payments, invoices, order emails and events. How often each job tries again is in [background processes](BACKGROUND_PROCESSES.md).

## Errors shown by the API

See [error codes](../07-api/ERROR_CODES.md).

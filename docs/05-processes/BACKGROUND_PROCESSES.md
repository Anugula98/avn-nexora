# Background processes

Work that runs without a person waiting for it. Celery does it, with Redis as the queue. On Render one worker handles both queues and also runs the scheduler (`-B`), so there must be **exactly one** instance.

## Scheduled jobs

Defined in `CELERY_BEAT_SCHEDULE` in `backend/config/settings/base.py`. `common/tests/test_beat_schedule.py` checks that each one exists. These are the normal times; an admin can change them in Django admin, *Scheduled jobs* ([how it works](../11-devops/MONITORING_AND_LOGGING.md#scheduled-jobs-in-the-admin)).

| Job | Every | Task | What it does |
| --- | --- | --- | --- |
| `publish-domain-events` | 1 min | `events.tasks.publish_events_task` | Gives new events to the handlers |
| `release-expired-stock-reservations` | 5 min | `inventory.tasks.release_expired_reservations_task` | Frees expired cart holds; then emails about low stock |
| `expire-unpaid-orders` | 5 min | `payments.tasks.expire_unpaid_orders_task` | Cancels orders unpaid for 30 minutes, prepaid company orders after 7 days; never company orders on credit |
| `catch-up-payments` | 5 min | `payments.tasks.catch_up_payments_task` | Processes saved payment messages and issues missing invoices, up to 7 days back |
| `send-unsent-emails` | 5 min | `notifications.tasks.send_unsent_emails_task` | Sends saved emails that are still waiting, for two days |
| `send-reminder-emails` | 1 hour | `notifications.tasks.send_reminder_emails_task` | Between 10 am and 7 pm: review requests, forgotten carts, late deliveries, quotes that end soon |
| `publish-scheduled-pages` | 5 min | `editorial.tasks.publish_scheduled_pages_task` | Publishes and ends Wagtail pages whose date has come |
| `check-support-deadlines` | 15 min | `support.tasks.check_support_sla_breaches` | Marks tickets past their deadline and emails support |
| `poll-shipment-tracking` | 15 min | `shipping.tasks.poll_shipment_tracking_task` | Reads the status of open parcels from their courier |
| `cleanup-abandoned-model-files` | 1 h | `printing.tasks.cleanup_abandoned_model_files` | Deletes unfinished uploads and files past their period |
| `expire-stale-quotes` | 1 h | `quotations.tasks.expire_stale_quotes_task` | Ends quotes after their expiry date |
| `reconcile-payments` | 1 day | `payments.tasks.reconcile_payments_task` | Compares payments and refunds with Razorpay |
| `reconcile-stock-ledger` | 1 day | `inventory.tasks.reconcile_stock_task` | Compares stock with the ledger; corrects nothing |
| `check-printer-maintenance-reminders` | 1 day | `manufacturing.tasks.check_printer_maintenance_reminders_task` | Reminds staff of printer maintenance |
| `check-soft-link-orphans` | 1 day | `common.tasks.check_soft_link_orphans_task` | Finds numbers that point to a deleted record |
| `check-social-links` | 1 week | `editorial.tasks.check_social_links_task` | Opens each active social media link and notes whether its page is still there; switches nothing off |

`support.tasks.check_support_sla_breaches` can also be started through the API.

## Jobs started by an action

| Task | Started by | Queue | If it fails |
| --- | --- | --- | --- |
| `payments.tasks.process_payment_event_task` | Payment message from Razorpay | `celery` | Tries again; the 5-minute job also finds it |
| `invoices.tasks.issue_invoice_for_order_task` | Order paid | `celery` | The 5-minute job issues it |
| `notifications.tasks.send_queued_email_task` | Order, quote, print job or ticket change | `celery` | The 5-minute job sends it |
| `printing.tasks.analyze_model_file` | Upload finished | `analysis` | 5 tries when the storage fails; stopped after 60 seconds |
| `accounting.tasks.build_export_task` | Finance requests an export | `celery` | 3 tries, then marked as failed |
| `catalog.tasks.generate_responsive_media` | Picture saved on the server's own disk | `celery` | Original picture is used |

## If the worker or Redis stops

- The shop keeps taking orders and payments.
- Invoices, emails, tracking and file checks wait.
- When Redis stops, queued jobs can be lost. The periodic jobs make up for payments, invoices, order emails and events. A file check that was lost must be started by a new upload.

Alerts: `WorkerStopped`, `CeleryQueueBacklog`, `CeleryBrokerUnreachable`, `StockCheckNotRunning`. See [monitoring](../11-devops/MONITORING_AND_LOGGING.md).

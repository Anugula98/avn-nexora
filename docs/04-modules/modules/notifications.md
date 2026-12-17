# Notifications

`notifications` · Implemented for email; no SMS

## Business purpose

Sends order emails and keeps track of them.

## Design

Order emails are saved with the order change and sent by a job. A second job every 5 minutes sends what is still waiting, with growing pauses, for two days.

## Features

- Emails for paid, shipped, delivered, return approved, refund and invoice
- Editable templates
- A log of every email

## Rules

- A placed but unpaid order sends no email, because unpaid orders are cancelled after 30 minutes.

## Screens

Django admin: *Email templates*, *Notification logs*.

## Permissions

`accounts.manage_content` for templates and `accounts.manage_order` for the log, in the API; superusers in the admin.

## Processes

[PROC-008](../../05-processes/PROCESS_CATALOG.md)

## Integrations

SMTP.

## Testing

Templates, sending once, lost jobs and mail outages.

## Known limitations

- No SMS ([PROD-018](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-018)).
- Emails of other modules, such as quotes and low stock, do not use this queue.

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-113 | [`notifications.EmailTemplate`](../../06-database/tables/notifications.md#db-113--notificationsemailtemplate) | Editable text of order emails |
| DB-114 | [`notifications.NotificationLog`](../../06-database/tables/notifications.md#db-114--notificationsnotificationlog) | Order emails waiting, sent, failed or skipped |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `notify_order` | `notifications/events.py` | Queue `event_key` for the order's customer once the current transaction commits. |
| `notify_order_status` | `notifications/events.py` | — |
| `get_or_create_template` | `notifications/services.py` | — |
| `dispatch_notification` | `notifications/services.py` | Render admin-editable template, send email (and optional SMS), and log. |
| `send_queued_email` | `notifications/services.py` | Send a saved order email once; returns its new status. Failures are saved, not raised. |
| `unsent_email_ids` | `notifications/services.py` | Order emails that should have been sent by now. |
| `send_notification_task` | `notifications/tasks.py` | — |
| `send_queued_email_task` | `notifications/tasks.py` | — |
| `send_unsent_emails_task` | `notifications/tasks.py` | Send order emails whose job was lost with Redis, or which the mail server refused. |

### Scheduled jobs

| Job | Task | Schedule |
| --- | --- | --- |
| `send-unsent-emails` | `notifications.tasks.send_unsent_emails_task` | every 300 s |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-214](../../07-api/api-modules/notifications.md#api-214--get-apiv1adminnotificationslogs) | GET `/api/v1/admin/notifications/logs/` | Staff: `accounts.manage_order` |
| [API-215](../../07-api/api-modules/notifications.md#api-215--get-apiv1adminnotificationstemplates) | GET `/api/v1/admin/notifications/templates/` | Staff: `accounts.manage_content` |
| [API-216](../../07-api/api-modules/notifications.md#api-216--patch-apiv1adminnotificationstemplatesstrevent_key) | PATCH `/api/v1/admin/notifications/templates/<str:event_key>/` | Staff: `accounts.manage_content` |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| email templates | — |
| notification logs | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [common](common.md), [integrations](integrations.md), [shipping](shipping.md)
- **Used by:** [invoices](invoices.md), [orders](orders.md), [payments](payments.md), [returns](returns.md)
- **Tests** in `backend/notifications/tests/`: `test_email_outbox.py`, `test_notifications_and_2h.py`, `test_order_emails.py`

<!-- generated:end -->

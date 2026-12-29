# Notifications

`notifications` · Implemented for email; no SMS

## Business purpose

Sends order emails and keeps track of them.

## Design

Order emails are saved with the order change and sent by a job. A second job every 5 minutes sends what is still waiting, with growing pauses, for two days.

Quote, workshop and support emails use the same queue with their own text (`queue_email` in `notifications/events.py`), one row per recipient.

## Features

- Emails for paid, being prepared, shipped, out for delivery, delivered, cancelled, payment not completed, return requested, approved and not accepted, refund, and invoice with its PDF
- Reminders: review request, forgotten cart, late delivery, quote that ends soon (`notifications/reminders.py`)
- Failed delivery attempt: an email to the customer and one to the shop
- Welcome email, and an alert to the shop for every new order
- Unsubscribe link in review requests and cart reminders
- One design for all customer emails (`notifications/design.py`); staff edit the words and see a preview
- A log of every email

## Rules

- A placed but unpaid order sends no email, because unpaid orders are cancelled after 30 minutes. That cancellation is told.
- *Out for delivery* is told once a day at most, and only on the day itself.
- A failed delivery attempt is told once per attempt, and not when the news is older than 24 hours.
- Reminders go out once, between 10 am and 7 pm, and never for old cases.
- Only review requests and cart reminders can be unsubscribed; the others are about an order, a quote or the account.
- Reasons and notes of staff are never in an email.

## Screens

Django admin: *Email templates*, *Notification logs*, *Unsubscribed addresses*.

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
- The low-stock and stock-difference emails do not use this queue; their jobs send them again while the problem lasts. The sign-in emails can be requested again.

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-113 | [`notifications.EmailTemplate`](../../06-database/tables/notifications.md#db-113--notificationsemailtemplate) | Editable text of order emails |
| DB-114 | [`notifications.NotificationLog`](../../06-database/tables/notifications.md#db-114--notificationsnotificationlog) | Order emails waiting, sent, failed or skipped |
| DB-177 | [`notifications.EmailOptOut`](../../06-database/tables/notifications.md#db-177--notificationsemailoptout) | Addresses that want no review requests or cart reminders |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `rupees` | `notifications/design.py` | An amount as people write it in India: ₹1,23,456.00. |
| `order_facts` | `notifications/design.py` | What the email shows of the order; None when there is no such order any more. |
| `sample_order` | `notifications/design.py` | A made-up order for the preview in Django admin. |
| `html_email` | `notifications/design.py` | — |
| `order_link` | `notifications/events.py` | Where the email's link opens the order. |
| `notify_order` | `notifications/events.py` | Queue `event_key` for the order's customer once the current transaction commits. |
| `notify_customer` | `notifications/events.py` | Queue `event_key` with these names filled in once the current transaction commits. |
| `alert_shop` | `notifications/events.py` | Tell the shop about an order it has to do something for, by default a new one. |
| `notify_order_status` | `notifications/events.py` | — |
| `notify_out_for_delivery` | `notifications/events.py` | Once a day at most, and only for news of today: couriers repeat and send updates late. |
| `notify_failed_delivery` | `notifications/events.py` | Tell the customer and the shop, once per attempt and only while it is still news. |
| `queue_email` | `notifications/events.py` | Queue an email with its own text, one per recipient, once the transaction commits. |
| `send_review_requests` | `notifications/reminders.py` | Customers with an account: only they can write a review. |
| `send_cart_reminders` | `notifications/reminders.py` | Not while ordering is paused: nobody could buy what is in the cart. |
| `send_delay_notices` | `notifications/reminders.py` | — |
| `send_quote_reminders` | `notifications/reminders.py` | Not for a quote of the last day: that one was only just emailed. |
| `send_reminders` | `notifications/reminders.py` | Everything that is due now. One kind that fails does not hold up the others. |
| `get_or_create_template` | `notifications/services.py` | — |
| `template_problem` | `notifications/services.py` | Why an email with these words could not be sent; "" when they are fine. |
| `sender` | `notifications/services.py` | The shop's name with its address, so that inboxes show "AVN Nexora" and not "info". |
| `send_email` | `notifications/services.py` | Send one email as plain text and, when given, as a designed page. Raises when it fails. |
| `dispatch_notification` | `notifications/services.py` | Render admin-editable template, send email (and optional SMS), and log. |
| `send_queued_email` | `notifications/services.py` | Send a saved email once; returns its new status. Failures are saved, not raised. |
| `unsent_email_ids` | `notifications/services.py` | Saved emails that should have been sent by now. |
| `send_notification_task` | `notifications/tasks.py` | — |
| `send_queued_email_task` | `notifications/tasks.py` | — |
| `send_unsent_emails_task` | `notifications/tasks.py` | Send saved emails whose job was lost with Redis, or which the mail server refused. |
| `send_reminder_emails_task` | `notifications/tasks.py` | Review requests, cart and quote reminders, and news of late deliveries. |
| `has_opted_out` | `notifications/unsubscribe.py` | — |
| `unsubscribe_url` | `notifications/unsubscribe.py` | The link stays valid: people unsubscribe from old emails too. |
| `unsubscribe_view` | `notifications/unsubscribe.py` | GET only asks: mail scanners open every link. POST unsubscribes. |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `send-unsent-emails` | `notifications.tasks.send_unsent_emails_task` | every 300 s |
| `send-reminder-emails` | `notifications.tasks.send_reminder_emails_task` | every 3600 s |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-402](../../07-api/api-modules/email.md#api-402--get-apiemailunsubscribestrtoken) | GET `/api/email/unsubscribe/<str:token>/` | Public (published content) |
| [API-214](../../07-api/api-modules/notifications.md#api-214--get-apiv1adminnotificationslogs) | GET `/api/v1/admin/notifications/logs/` | Staff: `accounts.manage_order` |
| [API-215](../../07-api/api-modules/notifications.md#api-215--get-apiv1adminnotificationstemplates) | GET `/api/v1/admin/notifications/templates/` | Staff: `accounts.manage_content` |
| [API-216](../../07-api/api-modules/notifications.md#api-216--patch-apiv1adminnotificationstemplatesstrevent_key) | PATCH `/api/v1/admin/notifications/templates/<str:event_key>/` | Staff: `accounts.manage_content` |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| email templates | — |
| notification logs | — |
| unsubscribed addresses | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [cart](cart.md), [catalog](catalog.md), [checkout](checkout.md), [common](common.md), [integrations](integrations.md), [inventory](inventory.md), [invoices](invoices.md), [orders](orders.md), [payments](payments.md), [quotations](quotations.md), [reviews](reviews.md), [shipping](shipping.md)
- **Used by:** [accounts](accounts.md), [catalog](catalog.md), [invoices](invoices.md), [manufacturing](manufacturing.md), [orders](orders.md), [payments](payments.md), [quotations](quotations.md), [returns](returns.md), [shipping](shipping.md), [support](support.md)
- **Tests** in `backend/notifications/tests/`: `test_designed_emails.py`, `test_direct_emails.py`, `test_email_outbox.py`, `test_notifications_and_2h.py`, `test_order_email_link.py`, `test_order_emails.py`, `test_reminders.py`

<!-- generated:end -->

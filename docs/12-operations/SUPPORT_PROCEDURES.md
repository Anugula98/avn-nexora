# Support procedures

How customers are helped, and what to do when something breaks.

## Tickets

| Priority | First answer within | Solved within |
| --- | --- | --- |
| Urgent | 1 hour | 8 hours |
| High | 4 hours | 24 hours |
| Medium | 12 hours | 48 hours |
| Low | 24 hours | 72 hours |

1. Take the ticket; the rules may have given it to somebody already.
2. Check who writes. For an order, compare the email address. Never tell order details to somebody else.
3. Look at the order, payment and parcel in Django admin.
4. Answer in plain words: what happened, what we do, by when.
5. Use an internal note for anything the customer must not read.
6. Mark it as solved. If the customer answers, it opens again.

There is no screen for agents yet. Answers go through the API `POST /api/v1/admin/support/…` or by email outside the system ([PROD-081](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-081)). Nothing warns you about a missed deadline ([PROD-084](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-084)).

## Common cases

| Customer says | Check | Do |
| --- | --- | --- |
| "I paid, but the order says not paid" | Payment ID in *Payments* and at Razorpay | [Money problems](TROUBLESHOOTING.md#money) |
| "Where is my parcel?" | Tracking number at the courier | Send the link; open a case at the courier |
| "I want my money back" | Shipped? | Not shipped: cancel. Delivered: return |
| "Wrong or broken" | Photos, return window | Return, or agree on a replacement |
| "No email arrived" | *Notification logs* | Spam folder, correct address, send again |
| "Delete my data" | Open orders, legal retention | [Data privacy](../14-compliance/DATA_PRIVACY.md#requests-of-customers) |

## When to pass it on

| To | For |
| --- | --- |
| Finance | Refund that failed, invoice questions |
| Order Manager | Courier cases, address changes before shipping |
| Engineering | Errors, wrong amounts, anything that looks like somebody else's data |
| Owner | Legal questions, press, refunds outside the rules |

## Incidents

| Level | Example | Act |
| --- | --- | --- |
| 1 | Shop down, payments fail, customer data visible to others | At once, at any hour; tell the owner |
| 2 | Emails or tracking stopped, one feature broken | Same day |
| 3 | Small fault with a way around | Plan it |

1. One person leads and writes down times.
2. Check the alerts, `/readyz`, Render, Sentry and the last deploy.
3. Was there a deploy just before? [Roll back](../11-devops/DEPLOYMENT_GUIDE.md#rollback) first, search later.
4. Tell affected customers.
5. Afterwards, check payments, invoices and stock for that time.
6. Write down cause and prevention. Add a test, and a line in [known issues](../13-project-management/KNOWN_ISSUES.md) if it stays open.

Larger losses: [disaster recovery](../11-devops/DISASTER_RECOVERY.md).

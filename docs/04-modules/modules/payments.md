# Payments and refunds

`payments` · Implemented; never used with live keys

## Business purpose

Takes payments, refunds them and compares both with the provider.

## Design

Every provider event is stored once and then processed in the background. Capture, webhook and the catch-up job all lead to the same idempotent function. A database trigger keeps refunds within the paid amount.

## Features

- Razorpay checkout
- Signature check
- Webhooks
- Refunds with a retry key
- Expiry of unpaid orders
- Daily comparison with the provider

## Rules

- An order is paid only after the provider confirms the amount ([BR-R14](../../01-business/BUSINESS_RULES.md)).
- An unpaid order is cancelled after 30 minutes; a prepaid company order after 7 days; one on credit never ([BR-R15](../../01-business/BUSINESS_RULES.md)).
- Finance records the bank payment of a company order: action *Record bank payment of a company order* on *Orders*.
- Bank payments are paid back by bank. Finance then records the refund with its bank reference (UTR): *Record bank refund of a cancelled company order* on *Orders*, or the bank reference on a return. The credit note follows and the *refund due* difference closes.
- A payment that arrives after cancellation is refunded ([BR-R16](../../01-business/BUSINESS_RULES.md)).
- Refunds never exceed what was paid ([BR-R17](../../01-business/BUSINESS_RULES.md)).

## Screens

Shop: the payment step of `/checkout` and a retry on the order. Django admin: *Payments*, *Payment events*, *Refunds*, *Reconciliation mismatches* (all locked). A staff page exists at `/admin/finance`.

## Permissions

Order owner or guest with email or token. `accounts.manage_finance` for staff. The webhook needs a valid signature.

## Processes

[PROC-006](../../05-processes/PROCESS_CATALOG.md), [PROC-007](../../05-processes/PROCESS_CATALOG.md), [PROC-010](../../05-processes/PROCESS_CATALOG.md), [PROC-011](../../05-processes/PROCESS_CATALOG.md), [PROC-023](../../05-processes/PROCESS_CATALOG.md)

## Integrations

Razorpay.

## Testing

Capture, repeated and lost webhooks, refund retries, refund status, races and access.

## Known limitations

- Never used with live keys ([PROD-001](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-001), [PROD-002](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-002)).
- A bank payment is not refunded through the system ([PROD-114](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-114)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-096 | [`payments.Payment`](../../06-database/tables/payments.md#db-096--paymentspayment) | A payment of an order at the provider |
| DB-099 | [`payments.PaymentEvent`](../../06-database/tables/payments.md#db-099--paymentspaymentevent) | Provider webhooks, stored once each before processing |
| DB-097 | [`payments.Refund`](../../06-database/tables/payments.md#db-097--paymentsrefund) | A refund of a payment |
| DB-098 | [`payments.ReconciliationMismatch`](../../06-database/tables/payments.md#db-098--paymentsreconciliationmismatch) | Differences finance must look at |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `checkout_payment_payload` | `payments/services.py` | — |
| `initiate_payment` | `payments/services.py` | Create or reuse a server-side Payment order for a pending_payment Order. |
| `mark_payment_captured` | `payments/services.py` | Idempotently mark payment captured and transition order to paid exactly once. |
| `record_bank_payment` | `payments/services.py` | Finance saw the full amount of a company order in the bank account. |
| `verify_and_capture_payment` | `payments/services.py` | — |
| `record_webhook_event` | `payments/services.py` | Store webhook event idempotently. Returns (event, created). |
| `get_unprocessed_event` | `payments/services.py` | A stored event whose processing never finished, e.g. the broker was down. |
| `process_payment_event` | `payments/services.py` | Process a recorded PaymentEvent idempotently. |
| `process_waiting_events` | `payments/services.py` | Process webhooks that were stored but whose job was lost. Returns how many were finished. |
| `payments_without_invoice` | `payments/services.py` | Captured payments whose order still has no invoice. |
| `issue_missing_invoices` | `payments/services.py` | Issue invoices whose job was lost. Orders cancelled in the meantime get none. |
| `expire_unpaid_orders` | `payments/services.py` | Cancel expired pending_payment orders and release stock & coupon redemptions. |
| `reconcile_payments` | `payments/services.py` | Compare captured local payments against provider records and flag new mismatches. |
| `apply_refund_status` | `payments/services.py` | Record the provider's final refund status. False if the refund is not known (yet). |
| `issue_refund` | `payments/services.py` | Idempotently issue a full or partial refund; never exceed captured payment amount. |
| `paid_by_bank` | `payments/services.py` | True when the order's money came by bank transfer (so it goes back the same way). |
| `amount_left_to_refund` | `payments/services.py` | What is still paid and not yet given back on the order. |
| `paid_order_ids` | `payments/services.py` | Ids of orders with a payment, as a subquery for lists. |
| `credit_refund` | `payments/services.py` | Credit note for a refund. Never raises: without one, finance gets an open mismatch. |
| `refund_cancelled_order` | `payments/services.py` | Refund whatever is still captured on a cancelled order. None if nothing is left. |
| `auto_refund_cancelled_order` | `payments/services.py` | Refund right after a cancellation. Never raises: a failure is flagged for finance. |
| `purge_processed_payment_events` | `payments/services.py` | Delete webhook records that were handled before ``older_than``; waiting ones stay. |
| `process_payment_event_task` | `payments/tasks.py` | — |
| `expire_unpaid_orders_task` | `payments/tasks.py` | — |
| `catch_up_payments_task` | `payments/tasks.py` | Every 5 minutes: finish payments and invoices whose job was lost in an outage. |
| `reconcile_payments_task` | `payments/tasks.py` | — |
| `purge_processed_payment_events_task` | `payments/tasks.py` | Nightly (PROD-095). |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `purge-processed-payment-events` | `payments.tasks.purge_processed_payment_events_task` | daily at 04:20 (Indian time) |
| `expire-unpaid-orders` | `payments.tasks.expire_unpaid_orders_task` | every 300 s |
| `catch-up-payments` | `payments.tasks.catch_up_payments_task` | every 300 s |
| `reconcile-payments` | `payments.tasks.reconcile_payments_task` | daily at 04:00 (Indian time) |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-224](../../07-api/api-modules/payments.md#api-224--get-apiv1adminpaymentsreconciliation) | GET `/api/v1/admin/payments/reconciliation/` | Staff: `accounts.manage_finance` |
| [API-225](../../07-api/api-modules/payments.md#api-225--post-apiv1paymentsordersstrorder_numberinitiate) | POST `/api/v1/payments/orders/<str:order_number>/initiate/` | Public |
| [API-226](../../07-api/api-modules/payments.md#api-226--post-apiv1paymentsverify) | POST `/api/v1/payments/verify/` | Public |
| [API-227](../../07-api/api-modules/payments.md#api-227--post-apiv1paymentswebhook) | POST `/api/v1/payments/webhook/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| payments | — |
| payment events | — |
| refunds | — |
| reconciliation mismatchs | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [b2b](b2b.md), [common](common.md), [events](events.md), [integrations](integrations.md), [invoices](invoices.md), [manufacturing](manufacturing.md), [notifications](notifications.md), [orders](orders.md), [promotions](promotions.md), [quotations](quotations.md)
- **Used by:** [accounting](accounting.md), [b2b](b2b.md), [checkout](checkout.md), [common](common.md), [notifications](notifications.md), [orders](orders.md), [quotations](quotations.md), [returns](returns.md)
- **Tests** in `backend/payments/tests/`: `test_cancel_refund.py`, `test_e2e_checkout.py`, `test_initiate_access.py`, `test_payment_alarms.py`, `test_payments.py`, `test_refund_idempotency.py`, `test_refund_status.py`, `test_webhook_idempotency.py`

<!-- generated:end -->

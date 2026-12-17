> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# AVN Nexora Architecture (v1)

## Pattern: Modular Monolith

AVN Nexora is structured as a **modular monolith** in Django:

- Each Django app owns its own database models, migrations, serializers, views, and business logic.
- **Cross-app boundary rule:** An app must never import another app's `models.py` directly. All cross-app interactions must go through the owning app's `services.py` module.

## Phase 0 Apps

| App | Responsibility |
| --- | --- |
| `common` | Shared utilities, structured JSON logging, health/readiness probes, rate limiting, and DB/Redis-backed feature flags (`common.flags`). |
| `accounts` | Custom email-based `User` model, registration, email verification, session auth, password reset, optional TOTP MFA, saved addresses (with Indian PIN code), and RBAC groups/permissions. |
| `audit` | Append-only `AuditLog` model and `audit.services` recording actor, action, model, object ID, old/new JSON values, and request metadata. |

## Infrastructure Topology

```
Client -> Nginx (:80)
             ├── /api/*, /healthz, /readyz -> Django + Gunicorn (:8000)
             └── /*                        -> Next.js (:3000)

Django <-> PostgreSQL (:5432)
Django <-> Redis (:6379) <-> Celery Worker
```

On Render there is no Nginx: the Next.js service takes every request and passes `/api/v1` and `/media` to Django.
One worker runs both queues and the scheduler. See [`PRODUCTION_RENDER.md`](PRODUCTION_RENDER.md).

## Transactions

**Policy (2026-12-13): `ATOMIC_REQUESTS` is off in every environment.** Each service that changes more
than one row opens its own `transaction.atomic()`. Before this, test, CI and e2e ran with one
transaction per request while production did not, so tests could not see production's behaviour.

Why off, rather than on everywhere:

- Some requests must commit in steps. A cancellation commits before the refund is attempted, a failed
  shipment or a rejected login must stay on record, and a webhook event is stored before it is processed.
- Checkout, refunds and shipping call other companies' servers. A transaction per request would hold
  database locks and connections while waiting for them.
- Celery tasks never run inside a request transaction, so services need their own in any case.

Rules, enforced by `common/transactionguard.py` (test: `common/tests/test_transaction_guard.py`):

- Catch `IntegrityError` or `DatabaseError` only around a `with transaction.atomic():` block.
  Otherwise PostgreSQL aborts the caller's whole transaction.
- Write the audit row in the same transaction as the change it records.
- A deliberate exception carries `# transaction-ok: <reason>` on the line.
- Clear caches after the block, not inside it: another request could cache the old value again.

## Feature Flags

Controlled via `common.flags` (PostgreSQL + Redis cache). The couriers are flags too: `courier_delhivery` (seeded on) and `courier_shiprocket` (seeded off), read by `integrations/shipping.py`. Seeded disabled by default:
- `slicer_auto_quote`
- `image_to_3d`
- `digital_marketplace`
- `multi_vendor`
- `mfa_required`

## Stock ledger

`InventoryLevel` holds the quantities, `InventoryReservation` the cart holds and `InventoryMovement`
the immutable ledger. Only `inventory/services.py` and `inventory/wms_services.py` change on-hand or
reserved quantities, and each change writes one movement (`inventory/tests/test_stock_paths.py`).
Moving stock to another warehouse writes two: one out, one in. Django admin can edit only the damaged
and quarantined quantities, which block units from sale without changing on-hand.

`inventory.tasks.reconcile_stock_task` runs daily. It compares on-hand with the ledger and reserved
with the active holds, logs `stock_mismatch` errors and emails the Inventory Managers. It never
corrects anything.

`StockLevel`, `StockMovement` and `StockReservation` are frozen. The models refuse every write, and a
test fails if any file outside `LEGACY_STOCK_FILES`
(`inventory/tests/test_stock_reconciliation.py`) names them.

## Domain events

`events.DomainEvent` is an outbox: a service calls `emit()` inside the transaction that makes the
change, so both are saved or neither is. `emit()` refuses to run outside a transaction.

| Event | Written by |
| --- | --- |
| `order.placed` | Cart checkout, quote order, B2B purchase order conversion |
| `order.paid`, `order.cancelled` | `orders.services.transition` |
| `shipment.created`, `shipment.delivered` | `shipping/services.py` (and "Mark delivered" in admin) |
| `refund.issued` | `payments.services.issue_refund`; the provider can still report a failure later |
| `invoice.issued` | `invoices.services.issue_invoice_for_order` |
| `stock.moved` | `InventoryMovement.save`, except cart holds |
| `return.requested` | `returns.services.create_return_request` |
| `quote.accepted` | Print quotes and B2B quotes |
| `print_job.completed` | `manufacturing.services.complete_print_job` |

Payloads hold ids, numbers, amounts and statuses. `emit()` refuses keys that look like secrets, card
data or personal data. Events cannot be edited or deleted; only the publisher's own fields change.
Nothing removes old events yet.

`events.tasks.publish_events_task` runs every minute and gives each event to the handlers in
`events/handlers.py` (only logging for now). A failed handler is retried after 1, 2, 4 … up to 60
minutes, without end; `attempts` and `last_error` show in Django admin under Domain Events. Handlers
that already finished are not run again. A later event can be handled before an earlier one that
failed, so handlers must not rely on order. A handler that calls another system must send `event_id`
with it, because a crash right after the call means it is repeated.

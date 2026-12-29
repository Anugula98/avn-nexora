# Domain events

`events` · Partially implemented: events are saved and processed, but the only handler writes a log line

## Business purpose

Records business events reliably, so that other parts can react.

## Design

A transactional outbox. `emit()` saves a `DomainEvent` with the change itself; a job every minute hands new events to handlers and tries failed ones again.

## Features

- 11 named event types, for example order placed, invoice issued, shipment created and print job completed

## Rules

- An event exists only if its change was saved.

## Screens

Django admin: *Domain events* (view only).

## Permissions

Superusers.

## Processes

[PROC-005](../../05-processes/PROCESS_CATALOG.md), [PROC-009](../../05-processes/PROCESS_CATALOG.md), [PROC-011](../../05-processes/PROCESS_CATALOG.md), [PROC-014](../../05-processes/PROCESS_CATALOG.md), [PROC-016](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None. The table is meant as the starting point for future integrations.

## Testing

Saving, publishing, retry and append-only behaviour.

## Known limitations

- The only handler writes a log line.
- Old events are never cleaned up.

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-041 | [`events.DomainEvent`](../../06-database/tables/events.md#db-041--eventsdomainevent) | Business events saved in the same transaction as the change (outbox) |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `log_event` | `events/handlers.py` | — |
| `emit` | `events/services.py` | Save an event about ``aggregate``. Call it in the transaction that makes the change. |
| `publish_pending_events` | `events/services.py` | Run the handlers of events that are due, oldest first. Returns how many were finished. |
| `publish_events_task` | `events/tasks.py` | Every minute: hand new events to their handlers, and retry the failed ones that are due. |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `publish-domain-events` | `events.tasks.publish_events_task` | every 60 s |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| domain events | — |

### Dependencies and tests

- **Uses:** no other module
- **Used by:** [b2b](b2b.md), [common](common.md), [inventory](inventory.md), [invoices](invoices.md), [manufacturing](manufacturing.md), [orders](orders.md), [payments](payments.md), [quotations](quotations.md), [returns](returns.md), [shipping](shipping.md)
- **Tests** in `backend/events/tests/`: `test_events.py`

<!-- generated:end -->

# Architecture decisions

Decisions that shape the code, with the reason. Add a new one at the end; mark an old one as replaced instead of deleting it.

| ID | Decision | Date | Status |
| --- | --- | --- | --- |
| ADR-001 | Modular monolith in Django, not services | Before F1 | In force |
| ADR-002 | Separate Next.js shop over a REST API | Before F1 | In force |
| ADR-003 | Sessions instead of tokens | Before F1 | In force |
| ADR-004 | One stock system with a ledger | 2026-12-10 (F1) | In force |
| ADR-005 | Real foreign keys for money and orders; soft links only for history | 2026-12-10 (F1) | In force |
| ADR-006 | API types come from the schema | 2026-12-10 (F2) | In force |
| ADR-007 | No transaction per request | 2026-12-13 | In force |
| ADR-008 | Events through an outbox table | 2026-12-13 | In force |
| ADR-009 | Staff work in Django admin, not in the shop | 2026-12-12 (owner) | In force |
| ADR-010 | Delhivery first, Shiprocket later by a flag | 2026-12-15 (owner) | In force |
| ADR-011 | 3D files up to 10 MB, sent straight to the API | 2026-12-16 | In force |
| ADR-012 | Prices exclude GST; an empty GSTIN switches GST off | 2026-12-16 (owner) | In force |
| ADR-013 | The `media_master` API stays hidden | 2026-12-14 (owner) | In force |
| ADR-014 | Asking again instead of pushing updates | 2026-12 | In force until an asynchronous server exists |
| ADR-015 | Reference documents are generated from the code | 2026-12-17 | In force |

## ADR-001: Modular monolith

Orders, stock and money change together, so one database transaction is worth more than independent services. Each module owns its tables. Others call its services. Price: all modules are deployed together.

## ADR-003: Sessions instead of tokens

Only our own shop uses the API. Session cookies cannot be read by scripts and can be ended on the server. Price: the shop must pass API calls through its own address, because browsers block cookies from another site.

## ADR-004: One stock system

Two systems counted stock before F1. Now `InventoryLevel` holds the quantity, `InventoryReservation` the holds and `InventoryMovement` every change. The old tables are frozen for history.

## ADR-007: No transaction per request

Some requests must save in steps, and some call other companies while waiting. Details and rules: [technical architecture](TECHNICAL_ARCHITECTURE.md#transactions).

## ADR-008: Outbox for events

An event is saved with its change, so neither can be lost alone. Today the handler only writes a log line; the table is ready for a data feed or webhooks.

## ADR-009: Staff work in Django admin

One place for staff work, with rights and history already there. The seven staff pages in the shop stay, but get no new features. Each role opens its own screens ([PROD-080](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-080)).

## ADR-011: 3D files up to 10 MB, straight to the API

The shop's server cuts bodies above 11 MB, and the check needs about 1.4 GB of memory for large files. So the browser sends the file to the API with a signed address, and the limit is 10 MB.

## ADR-012: GST follows the seller's GSTIN

The business is not registered for GST yet. With an empty GSTIN the shop charges no GST and writes *INVOICE*; with a GSTIN it adds GST on top and writes *TAX INVOICE*. No release is needed to switch.

Finance switches with a choice on the seller form in Django admin: *Registered for GST* needs the GSTIN; *Not registered* needs the PAN and clears the GSTIN, so a forgotten GSTIN cannot keep GST on. A seller always has one of the two (owner, 2026-12-21).

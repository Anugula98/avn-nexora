> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Stock Reservation & Checkout

## One source of truth (since F1)

All stock lives in the WMS tables:

| Table | Model | Role |
|---|---|---|
| `inventory_levels` | `InventoryLevel` | On hand, reserved and allocated per variant / warehouse / location |
| `inventory_movements` | `InventoryMovement` | Append-only ledger (`sale`, `sale_cancel`, `customer_return`, `manufacturing_consumption`, adjustments, transfers, receipts, `legacy_merge`) |
| `inventory_reservations` | `InventoryReservation` | Cart, order, quote and manual holds; status `active` / `released` / `consumed` / `expired` |

Available to sell = `quantity_on_hand - quantity_reserved - quantity_allocated`, summed over
sellable levels. A database constraint (`invlevel_reserved_alloc_lte_on_hand`) keeps
reserved + allocated at or below on hand.

Checkout and the cart use the same public functions as before (`reserve_stock`,
`release_reservation`, `release_expired_reservations`, `commit_reservation`,
`restore_committed_stock`, `adjust_stock`, `get_available_to_sell`), now implemented on the WMS
tables in `inventory/services.py`. A cart hold is therefore visible to WMS adjustments, transfers
and reports. `inventory/tests/test_stock_single_source.py` checks this across the API.

Lines without a catalogue variant (quote orders, B2B custom lines) have `variant_id = NULL`;
cancelling or returning them never touches stock.

## Legacy tables (frozen)

`StockLevel`, `StockMovement` and `StockReservation` (`stock_levels`, `stock_movements`,
`stock_reservations`) were merged into the WMS tables by migration
`inventory/0005_f1_merge_legacy_stock`:

- every legacy movement was copied with idempotency key `legacy-stockmovement-<id>`;
- where on-hand differed, the legacy figure won (it was what checkout sold against) and the
  difference was recorded as a `legacy_merge` movement;
- active legacy reservations were copied as active WMS reservations.

The legacy models now raise `PermissionError` on save or delete and are read-only in the admin.
The tables are kept for audit until a later session drops them (not done in F1: nothing is
deleted without approval).

## Expiry

`release_expired_reservations` runs every 5 minutes from Celery beat
(`release-expired-stock-reservations`). Before F1 this task existed but was never scheduled.

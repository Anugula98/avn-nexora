> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Inventory Ledger (`InventoryMovement`)

`InventoryMovement` (`inventory_movements`) is the immutable audit trail for all stock changes.

## Immutability & Idempotency

- Attempting to update an existing `InventoryMovement` record raises `ValidationError`.
- Attempting to delete an `InventoryMovement` record raises `ValidationError`.
- `idempotency_key` (unique) prevents duplicate postings when opening stock imports, adjustments, transfers, or GRNs are retried.

## Supported Service Operations

- `record_opening_stock(...)`: Idempotently initializes opening balances (`movement_type="opening_stock"`).
- `approve_adjustment(...)`: Moves a pending `InventoryAdjustment` to `approved`, adjusts `InventoryLevel.quantity_on_hand`, writes `adjustment_in` / `adjustment_out` movement, and records an audit event.
- `dispatch_transfer(...)` / `receive_transfer(...)`: Records `transfer_out` at source and `transfer_in` at destination.
- `receive_goods_against_po(...)`: Records `purchase_receipt` on GRN acceptance.

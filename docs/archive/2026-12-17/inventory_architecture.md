> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Inventory & Procurement Architecture

AVN Nexora implements an enterprise Warehouse Management System (WMS) and Procurement module inside the `inventory` Django app while preserving modular-monolith boundaries and backward compatibility with `checkout`, `cart`, and legacy `StockLevel` / `StockReservation` workflows.

## Key Architectural Principles

1. **Modular Monolith Isolation**: `inventory` never imports `catalog` ORM models directly. Variants are referenced via `variant_id` integers and resolved via `catalog.services` (`get_variant_info`, `get_variant_id_by_sku`, `get_variant_sku_map`).
2. **Authoritative Ledger (`InventoryMovement`)**: Every stock-changing operation (`opening_stock`, `adjustment_in`, `adjustment_out`, `transfer_out`, `transfer_in`, `purchase_receipt`) appends an immutable `InventoryMovement` row with an `idempotency_key`. Updates and deletes on `InventoryMovement` are blocked in `save()` and `delete()`.
3. **Legacy Sync (`_sync_legacy_stock_level`)**: Whenever `InventoryLevel` changes through `wms_services`, `_sync_legacy_stock_level` keeps the legacy `StockLevel` summary synchronized so existing checkout reservation flows remain intact.
4. **Concurrency & Integrity**: Mutating service functions run inside `@transaction.atomic` with `select_for_update()` row locking and database `CheckConstraint` guards against negative quantities.
5. **Public vs. Admin Separation**: Public storefront endpoints expose only boolean stock availability (`in_stock`, `status`) without leaking warehouse counts, batch costs, or supplier pricing. Admin endpoints require `RBACPermission` (`accounts.manage_inventory`).

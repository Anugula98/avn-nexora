# Stock Reservation & Checkout Compatibility

## Preserved Checkout Flows

Existing checkout and cart reservation logic (`StockLevel`, `StockMovement`, `StockReservation`, `inventory.services.reserve_stock`, `release_expired_reservations`) is fully preserved.

## Dual Synchronization

All WMS service mutations (`record_opening_stock`, `approve_adjustment`, `dispatch_transfer`, `receive_transfer`, `receive_goods_against_po`) invoke `_sync_legacy_stock_level(variant_id, warehouse)` to keep `StockLevel` totals aligned with `InventoryLevel`.

## WMS Reservations (`inventory_reservations`)

`InventoryReservation` supports reference-based holds (`cart`, `order`, `quote`, `manual`) with status tracking (`active`, `released`, `consumed`, `expired`) and expiration timestamps.

> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Warehouse Management

## Seeded Default Warehouse & Bins

Migration `0003_seed_default_warehouse_and_policies` seeds:

- **Default Warehouse**: `AVN-WH-001` ("AVN Nexora Main Warehouse")
- **13 Storage Locations**: `RECV`, `FIL`, `RES`, `PRN`, `SCN`, `ACC`, `SPR`, `FG`, `RAW`, `PACK`, `RET`, `QC`, `DMG`
- **5 Stock Policies**: `ready-stock`, `batch-tracked`, `serial-tracked`, `made-to-order`, `service-capacity`

## Inter-Warehouse Transfers

1. Create an `InventoryTransfer` in `draft` status with `InventoryTransferItem` lines.
2. Call `wms_services.dispatch_transfer(transfer, actor=user)`:
   - Verifies `available_to_sell >= requested_quantity` at `source_warehouse`.
   - Decrements source `quantity_on_hand`, increments destination `quantity_in_transit`, and posts `transfer_out`.
3. Call `wms_services.receive_transfer(transfer, actor=user)`:
   - Decrements destination `quantity_in_transit`, increments destination `quantity_on_hand`, and posts `transfer_in`.

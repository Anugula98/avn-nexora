> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Inventory Data Model

The `inventory` app defines 18 core WMS & procurement tables (plus preserved legacy tables `inventory_stocklevel`, `inventory_stockmovement`, and `inventory_stockreservation`).

| # | Django Model | Database Table | Purpose |
| --- | --- | --- | --- |
| 1 | `Warehouse` | `warehouses` | Physical/virtual fulfillment hubs (`AVN-WH-001` seeded) |
| 2 | `WarehouseLocation` | `warehouse_locations` | Zones, aisles, racks, bins (`RECV`, `FIL`, `RES`, `PRN`, `SCN`, `ACC`, `SPR`, `FG`, `RAW`, `PACK`, `RET`, `QC`, `DMG`) |
| 3 | `StockPolicy` | `stock_policies` | Fulfillment mode (`ready_stock`, `made_to_order`, `service_capacity`), batch/serial tracking flags |
| 4 | `InventoryLevel` | `inventory_levels` | Authoritative on-hand, reserved, allocated, damaged, quarantine, and in-transit stock |
| 5 | `InventoryBatch` | `inventory_batches` | Lot/batch tracking with expiry dates and optional `unit_cost` |
| 6 | `SerialNumber` | `serial_numbers` | Globally unique unit serial numbers for printers/scanners |
| 7 | `InventoryMovement` | `inventory_movements` | Immutable, idempotent stock ledger |
| 8 | `InventoryReservation` | `inventory_reservations` | Order/cart/quote stock holds |
| 9 | `InventoryAdjustment` | `inventory_adjustments` | Approval-gated cycle count, damage, and shrinkage adjustments |
| 10 | `InventoryTransfer` | `inventory_transfers` | Inter-warehouse stock transfer headers |
| 11 | `InventoryTransferItem` | `inventory_transfer_items` | Inter-warehouse transfer line items |
| 12 | `ReorderRule` | `reorder_rules` | Min stock, reorder point, reorder quantity, and preferred supplier |
| 13 | `Supplier` | `suppliers` | Vendor directory with GSTIN, lead times, and contact details |
| 14 | `SupplierProduct` | `supplier_products` | Supplier-SKU mapping, MOQ, unit cost, and lead time |
| 15 | `PurchaseOrder` | `purchase_orders` | Procurement order headers (`draft`, `issued`, `partially_received`, `received`, `cancelled`) |
| 16 | `PurchaseOrderItem` | `purchase_order_items` | Ordered/received/rejected quantities and unit costs |
| 17 | `GoodsReceipt` | `goods_receipts` | Goods Receipt Note (GRN) headers linked to POs |
| 18 | `GoodsReceiptItem` | `goods_receipt_items` | Accepted/rejected GRN line items |

## Available-to-Sell Formula

`InventoryLevel.available_to_sell` is computed as:

```
max(0, quantity_on_hand - quantity_reserved - quantity_allocated - quantity_damaged - quantity_quarantine)
```

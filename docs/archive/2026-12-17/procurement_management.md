> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Procurement Management

AVN Nexora supports end-to-end supplier and inbound receiving workflows:

1. **Suppliers (`suppliers`) & Supplier Products (`supplier_products`)**: Maintain vendor GSTIN, lead times, MOQ, and supplier SKUs.
2. **Reorder Rules (`reorder_rules`)**: Configure `min_stock_level`, `reorder_point`, `reorder_quantity`, and `max_stock_level` per `(variant_id, warehouse)`.
3. **Purchase Orders (`purchase_orders` & `purchase_order_items`)**: Track `ordered_quantity`, `received_quantity`, `rejected_quantity`, and `unit_cost`.
4. **Goods Receipts (`goods_receipts` & `goods_receipt_items`)**:
   - `wms_services.receive_goods_against_po(...)` enforces that `accepted_quantity + rejected_quantity <= ordered_quantity - received_quantity`.
   - Over-receipt raises `ValidationError`.
   - Accepted units increment `InventoryLevel.quantity_on_hand`, post a `purchase_receipt` movement, and transition the PO to `partially_received` or `received`.

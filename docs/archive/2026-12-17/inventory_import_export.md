> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Inventory CSV Import & Export Guide

The management command `import_inventory_csv` (and Django Unfold Admin CSV upload hooks) supports 9 dataset types:

1. `warehouses` (`data/templates/inventory/warehouses.csv`)
2. `warehouse_locations` (`data/templates/inventory/warehouse_locations.csv`)
3. `stock_policies` (`data/templates/inventory/stock_policies.csv`)
4. `suppliers` (`data/templates/inventory/suppliers.csv`)
5. `supplier_products` (`data/templates/inventory/supplier_products.csv`)
6. `inventory_levels` (`data/templates/inventory/inventory_levels.csv`)
7. `inventory_batches` (`data/templates/inventory/inventory_batches.csv`)
8. `serial_numbers` (`data/templates/inventory/serial_numbers.csv`)
9. `reorder_rules` (`data/templates/inventory/reorder_rules.csv`)

## CLI Usage

```powershell
# Dry run validation
python backend/manage.py import_inventory_csv --type inventory_levels --file data/templates/inventory/inventory_levels.csv --dry-run

# Import
python backend/manage.py import_inventory_csv --type inventory_levels --file data/templates/inventory/inventory_levels.csv

# Export
python backend/manage.py import_inventory_csv --type inventory_levels --export out_inventory_levels.csv
```

Opening stock imports via `inventory_levels` use `wms_services.record_opening_stock` with `idempotency_key` so re-running the same import does not double-count stock.

## Recounting stock

To correct stock after the opening import, fill in `data/avn_nexora_stock_recount.csv` and upload it at `/admin/inventory/inventoryadjustment/` (Stock Adjustments, Import CSV / Excel).

- `counted_quantity` is the real total for that SKU in the whole warehouse, across every bin. The difference is saved as approved adjustments in the ledger.
- Blank means not counted, and the row is skipped. `0` means none are left.
- Do not count units already sold but not shipped: stock drops when an order is placed. Do count units held in carts.
- Each `count_ref` applies once per SKU and warehouse. Use a new one for every new count.

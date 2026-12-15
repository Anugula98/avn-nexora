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

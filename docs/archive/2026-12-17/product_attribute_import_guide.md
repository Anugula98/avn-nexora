> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Dynamic Product Attribute CSV Import & Export Guide

For the complete end-to-end import sequence (Phase 1 Core Catalog Master Data + Phase 2 Dynamic Attributes), see [csv_import_order.md](csv_import_order.md).

## Templates (`data/templates/`)
1. `attribute_groups.csv` (`--type groups`)
2. `attribute_definitions.csv` (`--type definitions`)
3. `attribute_options.csv` (`--type options`)
4. `product_type_attributes.csv` (`--type mappings`)
5. `product_attribute_values.csv` (`--type product_values`)
6. `variant_attribute_values.csv` (`--type variant_values`)

## Management Command: `import_attributes_csv`
```bash
# Dry-run validation (rolls back all changes; exits non-zero on validation errors)
python backend/manage.py import_attributes_csv --type definitions --file data/templates/attributes/attribute_definitions.csv --dry-run

# Transactional import
python backend/manage.py import_attributes_csv --type product_values --file data/templates/attributes/product_attribute_values.csv

# Export current records
python backend/manage.py import_attributes_csv --type definitions --export --file exported_definitions.csv
```
Missing optional values are skipped by default; pass `--overwrite-empty` to delete existing values when a cell is blank.

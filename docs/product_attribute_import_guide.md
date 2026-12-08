# Dynamic Product Attribute CSV Import & Export Guide

## Templates (`data/templates/`)
- `attribute_groups.csv`
- `attribute_definitions.csv`
- `attribute_options.csv`
- `product_type_attributes.csv`
- `product_attribute_values.csv`
- `variant_attribute_values.csv`

## Management Command: `import_attributes_csv`
```bash
# Dry-run validation (rolls back all changes; exits non-zero on validation errors)
python backend/manage.py import_attributes_csv --type definitions --file data/templates/attribute_definitions.csv --dry-run

# Transactional import
python backend/manage.py import_attributes_csv --type product_values --file data/templates/product_attribute_values.csv

# Export current records
python backend/manage.py import_attributes_csv --type definitions --export --file exported_definitions.csv
```
Missing optional values are skipped by default; pass `--overwrite-empty` to delete existing values when a cell is blank.

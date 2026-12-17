> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Product Compatibility CSV Import & Export Guide

## Templates (`data/templates/`)
1. `compatibility_types.csv` (`--type types`)
2. `product_compatibilities.csv` (`--type product_compatibilities`)
3. `variant_compatibilities.csv` (`--type variant_compatibilities`)
4. `compatibility_rules.csv` (`--type rules`)

## Management Command: `import_compatibility_csv`
```powershell
python backend/manage.py import_compatibility_csv --type types --file data/templates/compatibility/compatibility_types.csv --dry-run
python backend/manage.py import_compatibility_csv --type product_compatibilities --file data/templates/compatibility/product_compatibilities.csv --dry-run
python backend/manage.py import_compatibility_csv --type variant_compatibilities --file data/templates/compatibility/variant_compatibilities.csv --dry-run
python backend/manage.py import_compatibility_csv --type rules --file data/templates/compatibility/compatibility_rules.csv --dry-run
```
- Unverified compatibility rows (`verification_status != verified`) are never automatically activated (`is_active=False`).
- Supports `--export` to dump current records to CSV.

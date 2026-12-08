# GST Import & Export Guide

Use `python backend/manage.py import_tax_csv` in the following order:
1. `categories` (`data/templates/tax_categories.csv`)
2. `rates` (`data/templates/tax_rates.csv`)
3. `hsn` (`data/templates/hsn_codes.csv`)
4. `sac` (`data/templates/sac_codes.csv`)
5. `jurisdictions` (`data/templates/tax_jurisdictions.csv`)
6. `rules` (`data/templates/tax_rules.csv`)
7. `product_mappings` (`data/templates/product_tax_mappings.csv`)
8. `variant_mappings` (`data/templates/variant_tax_mappings.csv`)

Supports `--dry-run` (rolled-back validation) and `--export`. Verified active mappings are never silently overwritten.

> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# GST Import & Export Guide

Use `python backend/manage.py import_tax_csv` in the following order:
1. `categories` (`data/templates/tax/tax_categories.csv`)
2. `rates` (`data/templates/tax/tax_rates.csv`)
3. `hsn` (`data/templates/tax/hsn_codes.csv`)
4. `sac` (`data/templates/tax/sac_codes.csv`)
5. `jurisdictions` (`data/templates/tax/tax_jurisdictions.csv`)
6. `rules` (`data/templates/tax/tax_rules.csv`)
7. `product_mappings` (`data/templates/tax/product_tax_mappings.csv`)
8. `variant_mappings` (`data/templates/tax/variant_tax_mappings.csv`)

Supports `--dry-run` (rolled-back validation) and `--export`. Verified active mappings are never silently overwritten.

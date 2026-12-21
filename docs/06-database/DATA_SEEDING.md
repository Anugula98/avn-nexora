# Data seeding

Where the first data of a new database comes from.

## Always: by migrations

`python manage.py migrate` creates this, also in production.

| Data | Migration |
| --- | --- |
| Roles and permissions | `accounts` 0002, 0003 |
| Feature flags | `common` 0002, 0004, 0005 |
| Main warehouse with 13 bins and 5 stock policies | `inventory` 0003 |
| Headings for specifications; kinds of compatibility | `catalog` 0009, 0011 |
| Indian states and tax groups | `tax` 0002 |
| INR and the price list `retail-inr` | `pricing` 0003 |
| Sales channel *website* | `orders` 0010 |
| Printer entry "Bambu Lab H2D" without measurements | `manufacturing` 0002 |
| A seller with **placeholder** details and a sample GSTIN | `checkout` |

**Before the first order,** empty the GSTIN and enter the real seller ([PROD-075](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-075)). With any GSTIN the shop charges GST.

## The shop's own data

Files in `data/avn_nexora_*`, loaded by staff in the order of the [catalogue import guide](../12-operations/CATALOGUE_IMPORT_GUIDE.md). Nothing is loaded by itself. Templates with the right columns are in `data/templates/`.

| Command | Loads |
| --- | --- |
| `import_attributes_csv` | Specifications |
| `import_compatibility_csv` | Compatibility |
| `import_tax_csv` | HSN, SAC, rates and mappings |
| `import_pricing_csv` | Price lists, tiers, costs, rules |
| `import_inventory_csv` | Warehouses, suppliers, stock |
| `import_media_csv` | Pictures |
| `generate_inventory_review_csvs` | Writes files for a check by hand |

Products, variants, brands and categories are imported on their Django admin pages.

## Starting content

Import the files of `backend/data/import/` in Django admin (*Import CSV* on each screen; order and screens in its `README.md`): printing options, label templates and an example godown. Importing a file again updates the same rows. The commands below do the same from a shell.

| Command | Use |
| --- | --- |
| `seed_storefront` | A first home page in Wagtail, as a draft. `--publish` only for reviewed content |
| `seed_printing_options` | Materials, colours, qualities and finishes for custom printing |

## Never in production

| Command | Why |
| --- | --- |
| `seed_demo_catalog` | Demo products. Needs `ALLOW_DEMO_SEED` outside development |
| `seed_e2e` | Test users with known passwords, for browser tests |

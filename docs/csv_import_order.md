# AVN Nexora — Ordered CSV Import Guide

> **Note:** No CSV files are imported automatically. Follow the exact sequence below so foreign-key dependencies (brands, categories, products, variants, attribute groups, definitions, options, and mappings) resolve cleanly without errors.

---

## Phase 1: Core Catalog Master Data

| Order | Dataset | CSV File | Django Admin Import URL | Depends On |
|---|---|---|---|---|
| **1** | **Brands** | `data/avn_nexora_brand_master.csv` (or `data/brands.csv`) | `/admin/catalog/brand/` -> **Import CSV / XLSX** | None |
| **2** | **Categories** | `data/avn_nexora_categories_master.csv` (or `data/categories.csv`) | `/admin/catalog/category/` -> **Import CSV / XLSX** | Parent categories (handled in file order / re-import if needed) |
| **3** | **Products & SKU Variants** | `data/avn_nexora_product_master.csv` (or `data/products.csv`) | `/admin/catalog/product/` -> **Import CSV / XLSX** | Brands (Step 1), Categories (Step 2) |

---

## Phase 2: Dynamic Product Attribute Schema & Values

Always run `--dry-run` first to validate headers, data types, and foreign keys without writing to the database.

| Order | Dataset | CSV File | CLI `--type` | Django Admin Import URL | Depends On |
|---|---|---|---|---|---|
| **4** | **Attribute Groups** | `data/templates/attribute_groups.csv` | `groups` | `/admin/catalog/attributegroup/` | None *(15 base groups are also seeded by migration `0009`)* |
| **5** | **Attribute Definitions** | `data/templates/attribute_definitions.csv` | `definitions` | `/admin/catalog/attributedefinition/` | Attribute Groups (Step 4) |
| **6** | **Attribute Options** | `data/templates/attribute_options.csv` | `options` | `/admin/catalog/attributeoption/` | Attribute Definitions (Step 5) |
| **7** | **Product Type Attribute Mappings** | `data/templates/product_type_attributes.csv` | `mappings` | `/admin/catalog/producttypeattribute/` | Attribute Definitions (Step 5) |
| **8** | **Product Attribute Values** | `data/templates/product_attribute_values.csv` | `product_values` | `/admin/catalog/attributevalue/` | Products (Step 3), Definitions (Step 5), Options (Step 6) |
| **9** | **Variant (SKU) Attribute Values** | `data/templates/variant_attribute_values.csv` | `variant_values` | `/admin/catalog/variantattributevalue/` | SKU Variants (Step 3), Definitions (Step 5), Options (Step 6) |

---

## CLI Commands (Run in Order 4 -> 9)

Run from the repository root (`e:\Django\AVN_NEXORA_final`):

### Step 4: Attribute Groups
```powershell
python backend/manage.py import_attributes_csv --type groups --file data/templates/attribute_groups.csv --dry-run
python backend/manage.py import_attributes_csv --type groups --file data/templates/attribute_groups.csv
```

### Step 5: Attribute Definitions
```powershell
python backend/manage.py import_attributes_csv --type definitions --file data/templates/attribute_definitions.csv --dry-run
python backend/manage.py import_attributes_csv --type definitions --file data/templates/attribute_definitions.csv
```

### Step 6: Attribute Options
```powershell
python backend/manage.py import_attributes_csv --type options --file data/templates/attribute_options.csv --dry-run
python backend/manage.py import_attributes_csv --type options --file data/templates/attribute_options.csv
```

### Step 7: Product Type Attribute Mappings
```powershell
python backend/manage.py import_attributes_csv --type mappings --file data/templates/product_type_attributes.csv --dry-run
python backend/manage.py import_attributes_csv --type mappings --file data/templates/product_type_attributes.csv
```

### Step 8: Product-Level Attribute Values
```powershell
python backend/manage.py import_attributes_csv --type product_values --file data/templates/product_attribute_values.csv --dry-run
python backend/manage.py import_attributes_csv --type product_values --file data/templates/product_attribute_values.csv
```

### Step 9: Variant-Level (SKU) Attribute Overrides
```powershell
python backend/manage.py import_attributes_csv --type variant_values --file data/templates/variant_attribute_values.csv --dry-run
python backend/manage.py import_attributes_csv --type variant_values --file data/templates/variant_attribute_values.csv
```

---

## Phase 3: Product Compatibility Schema & Relationships

| Order | Dataset | CSV File | CLI `--type` | Django Admin Import URL | Depends On |
|---|---|---|---|---|---|
| **10** | **Compatibility Types** | `data/templates/compatibility_types.csv` | `types` | `/admin/catalog/compatibilitytype/` | None *(8 base types are also seeded by migration `0011`)* |
| **11** | **Compatibility Rules** | `data/templates/compatibility_rules.csv` | `rules` | `/admin/catalog/compatibilityrule/` | Compatibility Types (Step 10), Attribute Definitions (Step 5) |
| **12** | **Product Compatibilities** | `data/templates/product_compatibilities.csv` | `product_compatibilities` | `/admin/catalog/productcompatibility/` | Products (Step 3), Compatibility Types (Step 10) |
| **13** | **Variant Compatibilities** | `data/templates/variant_compatibilities.csv` | `variant_compatibilities` | `/admin/catalog/variantcompatibility/` | SKU Variants (Step 3), Compatibility Types (Step 10) |

```powershell
python backend/manage.py import_compatibility_csv --type types --file data/templates/compatibility_types.csv --dry-run
python backend/manage.py import_compatibility_csv --type types --file data/templates/compatibility_types.csv

python backend/manage.py import_compatibility_csv --type rules --file data/templates/compatibility_rules.csv --dry-run
python backend/manage.py import_compatibility_csv --type rules --file data/templates/compatibility_rules.csv

python backend/manage.py import_compatibility_csv --type product_compatibilities --file data/templates/product_compatibilities.csv --dry-run
python backend/manage.py import_compatibility_csv --type product_compatibilities --file data/templates/product_compatibilities.csv

python backend/manage.py import_compatibility_csv --type variant_compatibilities --file data/templates/variant_compatibilities.csv --dry-run
python backend/manage.py import_compatibility_csv --type variant_compatibilities --file data/templates/variant_compatibilities.csv
```

---

## Useful Flags & Rules
- `--dry-run`: Validates all rows inside a rolled-back transaction and exits non-zero if any row fails.
- `--overwrite-empty`: By default, blank `value` cells in `product_values` / `variant_values` are skipped so optional missing specs do not overwrite existing data. Pass `--overwrite-empty` only when you want blank cells to delete existing values.
- `--export`: Export current database rows to CSV:
  ```powershell
  python backend/manage.py import_attributes_csv --type definitions --export --file exported_definitions.csv
  ```

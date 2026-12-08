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

## Phase 4: GST, HSN, SAC & Tax Master

| Order | Dataset | CSV File | CLI `--type` | Django Admin Import URL | Depends On |
|---|---|---|---|---|---|
| **14** | **Tax Categories** | `data/templates/tax_categories.csv` | `categories` | `/admin/tax/taxcategory/` | None *(5 base categories seeded by `tax/0002`)* |
| **15** | **Tax Rates** | `data/templates/tax_rates.csv` | `rates` | `/admin/tax/taxrate/` | Tax Categories (Step 14) |
| **16** | **HSN Codes** | `data/templates/hsn_codes.csv` | `hsn` | `/admin/tax/hsncode/` | Tax Categories (Step 14) |
| **17** | **SAC Codes** | `data/templates/sac_codes.csv` | `sac` | `/admin/tax/saccode/` | Tax Categories (Step 14) |
| **18** | **Tax Jurisdictions** | `data/templates/tax_jurisdictions.csv` | `jurisdictions` | `/admin/tax/taxjurisdiction/` | None *(36 Indian states/UTs seeded by `tax/0002`)* |
| **19** | **Tax Rules** | `data/templates/tax_rules.csv` | `rules` | `/admin/tax/taxrule/` | None |
| **20** | **Product Tax Mappings** | `data/templates/product_tax_mappings.csv` | `product_mappings` | `/admin/tax/producttaxmapping/` | Products (Step 3), Categories (14), HSN/SAC (16-17) |
| **21** | **Variant Tax Mappings** | `data/templates/variant_tax_mappings.csv` | `variant_mappings` | `/admin/tax/varianttaxmapping/` | SKU Variants (Step 3), Categories (14), HSN/SAC (16-17) |

```powershell
python backend/manage.py import_tax_csv --type categories --file data/templates/tax_categories.csv --dry-run
python backend/manage.py import_tax_csv --type rates --file data/templates/tax_rates.csv --dry-run
python backend/manage.py import_tax_csv --type hsn --file data/templates/hsn_codes.csv --dry-run
python backend/manage.py import_tax_csv --type sac --file data/templates/sac_codes.csv --dry-run
python backend/manage.py import_tax_csv --type jurisdictions --file data/templates/tax_jurisdictions.csv --dry-run
python backend/manage.py import_tax_csv --type rules --file data/templates/tax_rules.csv --dry-run
python backend/manage.py import_tax_csv --type product_mappings --file data/templates/product_tax_mappings.csv --dry-run
python backend/manage.py import_tax_csv --type variant_mappings --file data/templates/variant_tax_mappings.csv --dry-run
```

---

## Phase 5: Pricing Master

| Order | Dataset | CSV File | CLI `--type` | Django Admin Import URL | Depends On |
|---|---|---|---|---|---|
| **22** | **Currencies** | `data/templates/currencies.csv` | `currencies` | `/admin/pricing/currency/` | None *(INR seeded by `pricing/0003`)* |
| **23** | **Customer Price Groups** | `data/templates/customer_price_groups.csv` | `customer_price_groups` | `/admin/pricing/customerpricegroup/` | None *(7 groups seeded by `pricing/0003`)* |
| **24** | **Price Lists** | `data/templates/price_lists.csv` | `price_lists` | `/admin/pricing/pricelist/` | Currencies (22), Customer Groups (23) |
| **25** | **Price List Items** | `data/templates/price_list_items.csv` | `price_list_items` | `/admin/pricing/pricelistitem/` | Price Lists (24), SKU Variants (3) |
| **26** | **Quantity Price Tiers** | `data/templates/quantity_price_tiers.csv` | `quantity_price_tiers` | `/admin/pricing/quantitypricetier/` | Price List Items (25) |
| **27** | **Cost Prices** | `data/templates/cost_prices.csv` | `cost_prices` | `/admin/pricing/costprice/` | SKU Variants (3), Currencies (22) |
| **28** | **Pricing Rules** | `data/templates/pricing_rules.csv` | `pricing_rules` | `/admin/pricing/pricingrule/` | None |
| **29** | **Currency Exchange Rates** | `data/templates/currency_exchange_rates.csv` | `currency_exchange_rates` | `/admin/pricing/currencyexchangerate/` | Currencies (22) |

```powershell
python backend/manage.py import_pricing_csv --type currencies --file data/templates/currencies.csv --dry-run
python backend/manage.py import_pricing_csv --type customer_price_groups --file data/templates/customer_price_groups.csv --dry-run
python backend/manage.py import_pricing_csv --type price_lists --file data/templates/price_lists.csv --dry-run
python backend/manage.py import_pricing_csv --type price_list_items --file data/templates/price_list_items.csv --dry-run
python backend/manage.py import_pricing_csv --type quantity_price_tiers --file data/templates/quantity_price_tiers.csv --dry-run
python backend/manage.py import_pricing_csv --type cost_prices --file data/templates/cost_prices.csv --dry-run
python backend/manage.py import_pricing_csv --type pricing_rules --file data/templates/pricing_rules.csv --dry-run
python backend/manage.py import_pricing_csv --type currency_exchange_rates --file data/templates/currency_exchange_rates.csv --dry-run
```

---

## Phase 6: Inventory, Warehouse & Procurement Master

| Order | Entity | Template File | CLI `--type` | Django Admin Upload URL | Depends On |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **30** | **Warehouses** | `data/templates/warehouses.csv` | `warehouses` | `/admin/inventory/warehouse/` | None |
| **31** | **Warehouse Locations** | `data/templates/warehouse_locations.csv` | `warehouse_locations` | `/admin/inventory/warehouselocation/` | Warehouses (30) |
| **32** | **Stock Policies** | `data/templates/stock_policies.csv` | `stock_policies` | `/admin/inventory/stockpolicy/` | None |
| **33** | **Suppliers** | `data/templates/suppliers.csv` | `suppliers` | `/admin/inventory/supplier/` | None |
| **34** | **Supplier Products** | `data/templates/supplier_products.csv` | `supplier_products` | `/admin/inventory/supplierproduct/` | Suppliers (33), SKUs |
| **35** | **Inventory Levels (Opening Stock)** | `data/templates/inventory_levels.csv` | `inventory_levels` | `/admin/inventory/inventorylevel/` | Warehouses (30), Locations (31), Policies (32), SKUs |
| **36** | **Inventory Batches** | `data/templates/inventory_batches.csv` | `inventory_batches` | `/admin/inventory/inventorybatch/` | Warehouses (30), Locations (31), SKUs |
| **37** | **Serial Numbers** | `data/templates/serial_numbers.csv` | `serial_numbers` | `/admin/inventory/serialnumber/` | Warehouses (30), Locations (31), SKUs |
| **38** | **Reorder Rules** | `data/templates/reorder_rules.csv` | `reorder_rules` | `/admin/inventory/reorderrule/` | Warehouses (30), Suppliers (33), SKUs |

```powershell
python backend/manage.py import_inventory_csv --type warehouses --file data/templates/warehouses.csv --dry-run
python backend/manage.py import_inventory_csv --type warehouse_locations --file data/templates/warehouse_locations.csv --dry-run
python backend/manage.py import_inventory_csv --type stock_policies --file data/templates/stock_policies.csv --dry-run
python backend/manage.py import_inventory_csv --type suppliers --file data/templates/suppliers.csv --dry-run
python backend/manage.py import_inventory_csv --type supplier_products --file data/templates/supplier_products.csv --dry-run
python backend/manage.py import_inventory_csv --type inventory_levels --file data/templates/inventory_levels.csv --dry-run
python backend/manage.py import_inventory_csv --type inventory_batches --file data/templates/inventory_batches.csv --dry-run
python backend/manage.py import_inventory_csv --type serial_numbers --file data/templates/serial_numbers.csv --dry-run
python backend/manage.py import_inventory_csv --type reorder_rules --file data/templates/reorder_rules.csv --dry-run
```

---

## Phase 7: Cloudinary Media Master

| Order | Entity | Template File | CLI `--type` | Django Admin Upload URL | Depends On |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **39** | **Media Folders** | `data/templates/media_folders.csv` | `media_folders` | `/admin/media_master/mediafolder/` | None |
| **40** | **Media Transformations** | `data/templates/media_transformations.csv` | `media_transformations` | `/admin/media_master/mediatransformation/` | None |
| **41** | **Media Tags** | `data/templates/media_tags.csv` | `media_tags` | `/admin/media_master/mediatag/` | None |
| **42** | **Media Assets** | `data/templates/media_assets.csv` | `media_assets` | `/admin/media_master/mediaasset/` | Media Folders (39) |
| **43** | **Media Asset Tags** | `data/templates/media_asset_tags.csv` | `media_asset_tags` | `/admin/media_master/mediaassettag/` | Media Assets (42), Tags (41) |
| **44** | **Product Media** | `data/templates/product_media.csv` | `product_media` | `/admin/media_master/productmedia/` | Products, Media Assets (42) |
| **45** | **Variant Media** | `data/templates/variant_media.csv` | `variant_media` | `/admin/media_master/variantmedia/` | SKUs, Media Assets (42) |
| **46** | **Category Media** | `data/templates/category_media.csv` | `category_media` | `/admin/media_master/categorymedia/` | Categories, Media Assets (42) |
| **47** | **Brand Media** | `data/templates/brand_media.csv` | `brand_media` | `/admin/media_master/brandmedia/` | Brands, Media Assets (42) |

```powershell
python backend/manage.py import_media_csv --type media_folders --file data/templates/media_folders.csv --dry-run
python backend/manage.py import_media_csv --type media_transformations --file data/templates/media_transformations.csv --dry-run
python backend/manage.py import_media_csv --type media_tags --file data/templates/media_tags.csv --dry-run
python backend/manage.py import_media_csv --type media_assets --file data/templates/media_assets.csv --dry-run
python backend/manage.py import_media_csv --type media_asset_tags --file data/templates/media_asset_tags.csv --dry-run
python backend/manage.py import_media_csv --type product_media --file data/templates/product_media.csv --dry-run
python backend/manage.py import_media_csv --type variant_media --file data/templates/variant_media.csv --dry-run
python backend/manage.py import_media_csv --type category_media --file data/templates/category_media.csv --dry-run
python backend/manage.py import_media_csv --type brand_media --file data/templates/brand_media.csv --dry-run
```

---

## Useful Flags & Rules
- `--dry-run`: Validates all rows inside a rolled-back transaction and exits non-zero if any row fails.
- `--overwrite-empty`: By default, blank `value` cells in `product_values` / `variant_values` are skipped so optional missing specs do not overwrite existing data. Pass `--overwrite-empty` only when you want blank cells to delete existing values.
- `--export`: Export current database rows to CSV:
  ```powershell
  python backend/manage.py import_attributes_csv --type definitions --export --file exported_definitions.csv
  ```

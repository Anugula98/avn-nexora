# Catalogue import guide

Load brands, products, specifications, tax, prices, stock and pictures from files, in this order.

> **Note:** No CSV files are imported automatically. Follow the exact sequence below so foreign-key dependencies (brands, categories, products, variants, attribute groups, definitions, options, and mappings) resolve cleanly without errors.

> **Launch data:** for the new production database, import the coded copies in `data/Production/`
> (product codes `000001`, SKUs `000001-01`, brands `B-0001`, categories `C-0001`, godown `W-0001`).
> Its `README.md` has the order and the commands.
>
> **Real data and templates:** the shop's own data is in `data/avn_nexora_*`. The files in `data/templates/` show the columns; those for prices, discounts, stock, suppliers and tax mappings are empty on purpose, so importing one cannot change the live shop.
>
> **Blank cells** in brand, category, product and SKU files keep the stored value. A new product needs its own `hsn_code`.
>
> **The example row** of a *CSV Template* or *Excel Template* download is never imported: a row exactly
> like it is left out, and the result page says *Row 2 is the template's example row; it was not
> imported.* Change any cell and the row imports. Write your own rows under it or in its place.

---

## Phase 1: Core Catalog Master Data

| Order | Dataset | CSV File | Django Admin Import URL | Depends On |
|---|---|---|---|---|
| **1** | **Brands** | `data/avn_nexora_brand_master.csv` | `/admin/catalog/brand/` -> **Import CSV / XLSX** | None |
| **2** | **Categories** | `data/avn_nexora_categories_master.csv` | `/admin/catalog/category/` -> **Import CSV / XLSX** | Parent categories (handled in file order / re-import if needed) |
| **3** | **Products & SKU Variants** | `data/avn_nexora_product_master.csv` | `/admin/catalog/product/` -> **Import CSV / XLSX** | Brands (Step 1), Categories (Step 2) |

---

## Phase 2: Dynamic Product Attribute Schema & Values

Always run `--dry-run` first to validate headers, data types, and foreign keys without writing to the database.

| Order | Dataset | CSV File | CLI `--type` | Django Admin Import URL | Depends On |
|---|---|---|---|---|---|
| **4** | **Attribute Groups** | `data/templates/attributes/attribute_groups.csv` | `groups` | `/admin/catalog/attributegroup/` | None *(15 base groups are also seeded by migration `0009`)* |
| **5** | **Attribute Definitions** | `data/templates/attributes/attribute_definitions.csv` | `definitions` | `/admin/catalog/attributedefinition/` | Attribute Groups (Step 4) |
| **6** | **Attribute Options** | `data/templates/attributes/attribute_options.csv` | `options` | `/admin/catalog/attributeoption/` | Attribute Definitions (Step 5) |
| **7** | **Product Type Attribute Mappings** | `data/templates/attributes/product_type_attributes.csv` | `mappings` | `/admin/catalog/producttypeattribute/` | Attribute Definitions (Step 5) |
| **8** | **Product Attribute Values** | `data/templates/attributes/product_attribute_values.csv` | `product_values` | `/admin/catalog/attributevalue/` | Products (Step 3), Definitions (Step 5), Options (Step 6) |
| **9** | **Variant (SKU) Attribute Values** | `data/templates/attributes/variant_attribute_values.csv` | `variant_values` | `/admin/catalog/variantattributevalue/` | SKU Variants (Step 3), Definitions (Step 5), Options (Step 6) |

---

## CLI Commands (Run in Order 4 -> 9)

Run from the repository root (`e:\Django\AVN_NEXORA_final`):

### Step 4: Attribute Groups
```powershell
python backend/manage.py import_attributes_csv --type groups --file data/templates/attributes/attribute_groups.csv --dry-run
python backend/manage.py import_attributes_csv --type groups --file data/templates/attributes/attribute_groups.csv
```

### Step 5: Attribute Definitions
```powershell
python backend/manage.py import_attributes_csv --type definitions --file data/templates/attributes/attribute_definitions.csv --dry-run
python backend/manage.py import_attributes_csv --type definitions --file data/templates/attributes/attribute_definitions.csv
```

### Step 6: Attribute Options
```powershell
python backend/manage.py import_attributes_csv --type options --file data/templates/attributes/attribute_options.csv --dry-run
python backend/manage.py import_attributes_csv --type options --file data/templates/attributes/attribute_options.csv
```

### Step 7: Product Type Attribute Mappings
```powershell
python backend/manage.py import_attributes_csv --type mappings --file data/templates/attributes/product_type_attributes.csv --dry-run
python backend/manage.py import_attributes_csv --type mappings --file data/templates/attributes/product_type_attributes.csv
```

### Step 8: Product-Level Attribute Values
```powershell
python backend/manage.py import_attributes_csv --type product_values --file data/templates/attributes/product_attribute_values.csv --dry-run
python backend/manage.py import_attributes_csv --type product_values --file data/templates/attributes/product_attribute_values.csv
```

### Step 9: Variant-Level (SKU) Attribute Overrides
```powershell
python backend/manage.py import_attributes_csv --type variant_values --file data/templates/attributes/variant_attribute_values.csv --dry-run
python backend/manage.py import_attributes_csv --type variant_values --file data/templates/attributes/variant_attribute_values.csv
```

---

## Phase 3: Product Compatibility Schema & Relationships

| Order | Dataset | CSV File | CLI `--type` | Django Admin Import URL | Depends On |
|---|---|---|---|---|---|
| **10** | **Compatibility Types** | `data/templates/compatibility/compatibility_types.csv` | `types` | `/admin/catalog/compatibilitytype/` | None *(8 base types are also seeded by migration `0011`)* |
| **11** | **Compatibility Rules** | `data/templates/compatibility/compatibility_rules.csv` | `rules` | `/admin/catalog/compatibilityrule/` | Compatibility Types (Step 10), Attribute Definitions (Step 5) |
| **12** | **Product Compatibilities** | `data/templates/compatibility/product_compatibilities.csv` | `product_compatibilities` | `/admin/catalog/productcompatibility/` | Products (Step 3), Compatibility Types (Step 10) |
| **13** | **Variant Compatibilities** | `data/templates/compatibility/variant_compatibilities.csv` | `variant_compatibilities` | `/admin/catalog/variantcompatibility/` | SKU Variants (Step 3), Compatibility Types (Step 10) |

```powershell
python backend/manage.py import_compatibility_csv --type types --file data/templates/compatibility/compatibility_types.csv --dry-run
python backend/manage.py import_compatibility_csv --type types --file data/templates/compatibility/compatibility_types.csv

python backend/manage.py import_compatibility_csv --type rules --file data/templates/compatibility/compatibility_rules.csv --dry-run
python backend/manage.py import_compatibility_csv --type rules --file data/templates/compatibility/compatibility_rules.csv

python backend/manage.py import_compatibility_csv --type product_compatibilities --file data/templates/compatibility/product_compatibilities.csv --dry-run
python backend/manage.py import_compatibility_csv --type product_compatibilities --file data/templates/compatibility/product_compatibilities.csv

python backend/manage.py import_compatibility_csv --type variant_compatibilities --file data/templates/compatibility/variant_compatibilities.csv --dry-run
python backend/manage.py import_compatibility_csv --type variant_compatibilities --file data/templates/compatibility/variant_compatibilities.csv
```

---

## Phase 4: GST, HSN, SAC & Tax Master

| Order | Dataset | CSV File | CLI `--type` | Django Admin Import URL | Depends On |
|---|---|---|---|---|---|
| **14** | **Tax Categories** | `data/templates/tax/tax_categories.csv` | `categories` | `/admin/tax/taxcategory/` | None *(5 base categories seeded by `tax/0002`)* |
| **15** | **Tax Rates** | `data/templates/tax/tax_rates.csv` | `rates` | `/admin/tax/taxrate/` | Tax Categories (Step 14) |
| **16** | **HSN Codes** | `data/templates/tax/hsn_codes.csv` | `hsn` | `/admin/tax/hsncode/` | Tax Categories (Step 14) |
| **17** | **SAC Codes** | `data/templates/tax/sac_codes.csv` | `sac` | `/admin/tax/saccode/` | Tax Categories (Step 14) |
| **18** | **Tax Jurisdictions** | `data/templates/tax/tax_jurisdictions.csv` | `jurisdictions` | `/admin/tax/taxjurisdiction/` | None *(36 Indian states/UTs seeded by `tax/0002`)* |
| **19** | **Tax Rules** | `data/templates/tax/tax_rules.csv` | `rules` | `/admin/tax/taxrule/` | None |
| **20** | **Product Tax Mappings** | `data/templates/tax/product_tax_mappings.csv` | `product_mappings` | `/admin/tax/producttaxmapping/` | Products (Step 3), Categories (14), HSN/SAC (16-17) |
| **21** | **Variant Tax Mappings** | `data/templates/tax/variant_tax_mappings.csv` | `variant_mappings` | `/admin/tax/varianttaxmapping/` | SKU Variants (Step 3), Categories (14), HSN/SAC (16-17) |

```powershell
python backend/manage.py import_tax_csv --type categories --file data/templates/tax/tax_categories.csv --dry-run
python backend/manage.py import_tax_csv --type rates --file data/templates/tax/tax_rates.csv --dry-run
python backend/manage.py import_tax_csv --type hsn --file data/templates/tax/hsn_codes.csv --dry-run
python backend/manage.py import_tax_csv --type sac --file data/templates/tax/sac_codes.csv --dry-run
python backend/manage.py import_tax_csv --type jurisdictions --file data/templates/tax/tax_jurisdictions.csv --dry-run
python backend/manage.py import_tax_csv --type rules --file data/templates/tax/tax_rules.csv --dry-run
python backend/manage.py import_tax_csv --type product_mappings --file data/templates/tax/product_tax_mappings.csv --dry-run
python backend/manage.py import_tax_csv --type variant_mappings --file data/templates/tax/variant_tax_mappings.csv --dry-run
```

---

## Phase 5: Pricing Master

| Order | Dataset | CSV File | CLI `--type` | Django Admin Import URL | Depends On |
|---|---|---|---|---|---|
| **22** | **Currencies** | `data/templates/price/currencies.csv` | `currencies` | `/admin/pricing/currency/` | None *(INR seeded by `pricing/0003`)* |
| **23** | **Customer Price Groups** | `data/templates/price/customer_price_groups.csv` | `customer_price_groups` | `/admin/pricing/customerpricegroup/` | None *(7 groups seeded by `pricing/0003`)* |
| **24** | **Price Lists** | `data/templates/price/price_lists.csv` | `price_lists` | `/admin/pricing/pricelist/` | Currencies (22), Customer Groups (23) |
| **25** | **Price List Items** | `data/templates/price/price_list_items.csv` | `price_list_items` | `/admin/pricing/pricelistitem/` | Price Lists (24), SKU Variants (3) |
| **26** | **Quantity Price Tiers** | `data/templates/price/quantity_price_tiers.csv` | `quantity_price_tiers` | `/admin/pricing/quantitypricetier/` | Price List Items (25) |
| **27** | **Cost Prices** | `data/templates/price/cost_prices.csv` | `cost_prices` | `/admin/pricing/costprice/` | SKU Variants (3), Currencies (22) |
| **28** | **Pricing Rules** | `data/templates/price/pricing_rules.csv` | `pricing_rules` | `/admin/pricing/pricingrule/` | None |
| **29** | **Currency Exchange Rates** | `data/templates/price/currency_exchange_rates.csv` | `currency_exchange_rates` | `/admin/pricing/currencyexchangerate/` | Currencies (22) |

```powershell
python backend/manage.py import_pricing_csv --type currencies --file data/templates/price/currencies.csv --dry-run
python backend/manage.py import_pricing_csv --type customer_price_groups --file data/templates/price/customer_price_groups.csv --dry-run
python backend/manage.py import_pricing_csv --type price_lists --file data/templates/price/price_lists.csv --dry-run
python backend/manage.py import_pricing_csv --type price_list_items --file data/templates/price/price_list_items.csv --dry-run
python backend/manage.py import_pricing_csv --type quantity_price_tiers --file data/templates/price/quantity_price_tiers.csv --dry-run
python backend/manage.py import_pricing_csv --type cost_prices --file data/templates/price/cost_prices.csv --dry-run
python backend/manage.py import_pricing_csv --type pricing_rules --file data/templates/price/pricing_rules.csv --dry-run
python backend/manage.py import_pricing_csv --type currency_exchange_rates --file data/templates/price/currency_exchange_rates.csv --dry-run
```

---

## Phase 6: Inventory, Warehouse & Procurement Master

| Order | Entity | Template File | CLI `--type` | Django Admin Upload URL | Depends On |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **30** | **Warehouses** | `data/templates/inventory/warehouses.csv` | `warehouses` | `/admin/inventory/warehouse/` | None |
| **31** | **Warehouse Locations** | `data/templates/inventory/warehouse_locations.csv` | `warehouse_locations` | `/admin/inventory/warehouselocation/` | Warehouses (30) |
| **32** | **Stock Policies** | `data/templates/inventory/stock_policies.csv` | `stock_policies` | `/admin/inventory/stockpolicy/` | None |
| **33** | **Suppliers** | `data/templates/inventory/suppliers.csv` | `suppliers` | `/admin/inventory/supplier/` | None |
| **34** | **Supplier Products** | `data/templates/inventory/supplier_products.csv` | `supplier_products` | `/admin/inventory/supplierproduct/` | Suppliers (33), SKUs |
| **35** | **Inventory Levels (Opening Stock)** | `data/templates/inventory/inventory_levels.csv` | `inventory_levels` | `/admin/inventory/inventorylevel/` | Warehouses (30), Locations (31), Policies (32), SKUs |
| **36** | **Inventory Batches** | `data/templates/inventory/inventory_batches.csv` | `inventory_batches` | `/admin/inventory/inventorybatch/` | Warehouses (30), Locations (31), SKUs |
| **37** | **Serial Numbers** | `data/templates/inventory/serial_numbers.csv` | `serial_numbers` | `/admin/inventory/serialnumber/` | Warehouses (30), Locations (31), SKUs |
| **38** | **Reorder Rules** | `data/templates/inventory/reorder_rules.csv` | `reorder_rules` | `/admin/inventory/reorderrule/` | Warehouses (30), Suppliers (33), SKUs |

```powershell
python backend/manage.py import_inventory_csv --type warehouses --file data/templates/inventory/warehouses.csv --dry-run
python backend/manage.py import_inventory_csv --type warehouse_locations --file data/templates/inventory/warehouse_locations.csv --dry-run
python backend/manage.py import_inventory_csv --type stock_policies --file data/templates/inventory/stock_policies.csv --dry-run
python backend/manage.py import_inventory_csv --type suppliers --file data/templates/inventory/suppliers.csv --dry-run
python backend/manage.py import_inventory_csv --type supplier_products --file data/templates/inventory/supplier_products.csv --dry-run
python backend/manage.py import_inventory_csv --type inventory_levels --file data/templates/inventory/inventory_levels.csv --dry-run
python backend/manage.py import_inventory_csv --type inventory_batches --file data/templates/inventory/inventory_batches.csv --dry-run
python backend/manage.py import_inventory_csv --type serial_numbers --file data/templates/inventory/serial_numbers.csv --dry-run
python backend/manage.py import_inventory_csv --type reorder_rules --file data/templates/inventory/reorder_rules.csv --dry-run
```

---

## Phase 7: Cloudinary Media Master

| Order | Entity | Template File | CLI `--type` | Django Admin Upload URL | Depends On |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **39** | **Media Assets** | `data/templates/media/media_assets.csv` | `media_assets` | `/admin/media_master/mediaasset/` | None |
| **40** | **Product Media** | `data/templates/media/product_media.csv` | `product_media` | Command only | Products, Media Assets (39) |
| **41** | **Variant Media** | `data/templates/media/variant_media.csv` | `variant_media` | Command only | SKUs, Media Assets (39) |
| **42** | **Category Media** | `data/templates/media/category_media.csv` | `category_media` | Command only | Categories, Media Assets (39) |
| **43** | **Brand Media** | `data/templates/media/brand_media.csv` | `brand_media` | Command only | Brands, Media Assets (39) |

```powershell
python backend/manage.py import_media_csv --type media_assets --file data/templates/media/media_assets.csv --dry-run
python backend/manage.py import_media_csv --type product_media --file data/templates/media/product_media.csv --dry-run
python backend/manage.py import_media_csv --type variant_media --file data/templates/media/variant_media.csv --dry-run
python backend/manage.py import_media_csv --type category_media --file data/templates/media/category_media.csv --dry-run
python backend/manage.py import_media_csv --type brand_media --file data/templates/media/brand_media.csv --dry-run
```

---

## Useful Flags & Rules
- `--dry-run`: Validates all rows inside a rolled-back transaction and exits non-zero if any row fails.
- `--overwrite-empty`: By default, blank `value` cells in `product_values` / `variant_values` are skipped so optional missing specs do not overwrite existing data. Pass `--overwrite-empty` only when you want blank cells to delete existing values.
- `--export`: Export current database rows to CSV:
  ```powershell
  python backend/manage.py import_attributes_csv --type definitions --export --file exported_definitions.csv
  ```

# Catalogue

`catalog` · Implemented

## Business purpose

Products, variants, categories, specifications and compatibility.

## Design

Products hold content; variants hold SKU, price and tax fields. Specifications are stored as attribute definitions and values, so new fields need no release. Other modules read variants through `catalog/services.py`.

## Features

- Categories and brands
- Products with variants, sale prices and MRP
- Specifications
- Filters
- Comparison
- Compatibility with a verification status
- Bundles
- 3D pictures
- CSV and Excel import

## Rules

- A sold variant cannot be deleted.
- Compatibility counts as confirmed only after staff verify it ([BR-R20](../../01-business/BUSINESS_RULES.md)).
- The GST rate of a variant is shown as zero while the seller has no GSTIN.

### Compatibility rules

`catalog/compatibility_services.py` reads conditions as data; it never runs them as code. They combine with `and` and `or`, and compare with `eq`, `neq`, `gt`, `gte`, `lt`, `lte`, `in`, `not_in`, `contains`, `intersects` and `range_contains`:

```json
{"and": [
  {"source_attr": "technology", "operator": "eq", "value": "FDM"},
  {"source_attr": "supported_materials", "operator": "intersects", "target_attr": "material"}
]}
```

A missing specification gives *unknown*, never a match. Rules for "does not fit" are checked first. Values of a variant come before those of its product.

## Screens

Shop: `/`, `/shop`, `/search`, `/categories/[slug]`, `/products/[slug]`, `/compare`. Django admin: *Products*, *Variants*, *Categories*, *Brands*, specification and compatibility screens. A staff page exists at `/admin/products`.

## Permissions

`accounts.manage_product`.

## Processes

[PROC-004](../../05-processes/PROCESS_CATALOG.md), [PROC-027](../../05-processes/PROCESS_CATALOG.md)

## Integrations

Cloudinary for pictures.

## Testing

Listing, search, filters, import rules, specifications, compatibility and 3D links.

## Known limitations


## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-044 | [`catalog.Brand`](../../06-database/tables/catalog.md#db-044--catalogbrand) | Manufacturers shown in the shop |
| DB-047 | [`catalog.Model3D`](../../06-database/tables/catalog.md#db-047--catalogmodel3d) | 3D pictures that staff can give to a category |
| DB-048 | [`catalog.Category`](../../06-database/tables/catalog.md#db-048--catalogcategory) | The shop's category tree |
| DB-045 | [`catalog.Product`](../../06-database/tables/catalog.md#db-045--catalogproduct) | A product page: text, pictures, type, warranty and weight |
| DB-049 | [`catalog.ProductVariant`](../../06-database/tables/catalog.md#db-049--catalogproductvariant) | A sellable SKU with price, MRP, HSN code and GST rate |
| DB-178 | [`catalog.VariantPrice`](../../06-database/tables/catalog.md#db-178--catalogvariantprice) | Selling prices with the day each began, for the lowest price of 30 days |
| DB-165 | [`catalog.ProductKeyFact`](../../06-database/tables/catalog.md#db-165--catalogproductkeyfact) | The short facts with icons on a product page |
| DB-166 | [`catalog.ProductFitNote`](../../06-database/tables/catalog.md#db-166--catalogproductfitnote) | The lines of "Will it work on your printer?" on a product page |
| DB-167 | [`catalog.StockAlert`](../../06-database/tables/catalog.md#db-167--catalogstockalert) | Visitors who asked for one email when a variant is back in stock |
| DB-057 | [`catalog.AttributeGroup`](../../06-database/tables/catalog.md#db-057--catalogattributegroup) | Headings that specification attributes are shown under |
| DB-058 | [`catalog.AttributeDefinition`](../../06-database/tables/catalog.md#db-058--catalogattributedefinition) | A specification field, such as nozzle size, with its type and rules |
| DB-059 | [`catalog.AttributeOption`](../../06-database/tables/catalog.md#db-059--catalogattributeoption) | Allowed values of a choice attribute |
| DB-060 | [`catalog.ProductTypeAttribute`](../../06-database/tables/catalog.md#db-060--catalogproducttypeattribute) | Which attributes a product type uses, and which it requires |
| DB-050 | [`catalog.AttributeValue`](../../06-database/tables/catalog.md#db-050--catalogattributevalue) | A product's specification values |
| DB-053 | [`catalog.VariantAttributeValue`](../../06-database/tables/catalog.md#db-053--catalogvariantattributevalue) | A variant's specification values |
| DB-061 | [`catalog.CompatibilityType`](../../06-database/tables/catalog.md#db-061--catalogcompatibilitytype) | Kinds of compatibility, such as "fits printer" |
| DB-006 | [`catalog.ProductCompatibility`](../../06-database/tables/catalog.md#db-006--catalogproductcompatibility) | Which products work together, with a check status |
| DB-007 | [`catalog.VariantCompatibility`](../../06-database/tables/catalog.md#db-007--catalogvariantcompatibility) | Which variants work together, with a check status |
| DB-062 | [`catalog.CompatibilityRule`](../../06-database/tables/catalog.md#db-062--catalogcompatibilityrule) | Rules that decide compatibility from attributes |
| DB-051 | [`catalog.BundleItem`](../../06-database/tables/catalog.md#db-051--catalogbundleitem) | The variants inside a bundle product |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `import_attribute_csv_row` | `catalog/attribute_csv.py` | Import a single CSV dictionary row for the specified attribute dataset type. |
| `import_attribute_csv_text` | `catalog/attribute_csv.py` | Parse CSV text and import rows for a dynamic attribute dataset type. |
| `parse_multi_select` | `catalog/attribute_services.py` | — |
| `validate_attribute_value` | `catalog/attribute_services.py` | Validate and normalize an attribute value according to definition.data_type and rules. |
| `get_or_create_attribute_definition` | `catalog/attribute_services.py` | Resolve an existing shared or product-type definition, creating if absent. |
| `type_attributes` | `catalog/attribute_services.py` | — |
| `resolve_loaded_attributes` | `catalog/attribute_services.py` | ``resolve_product_attributes`` for a page whose view has prefetched all the values. |
| `resolve_product_attributes` | `catalog/attribute_services.py` | Resolve attributes for a product and optional variant with inheritance. |
| `group_resolved_attributes` | `catalog/attribute_services.py` | Group resolved attribute entries by AttributeGroup position and name. |
| `validate_required_attributes` | `catalog/attribute_services.py` | Validate that all required attributes for product.product_type have values. |
| `get_dynamic_attribute_facets` | `catalog/attribute_services.py` | Build dynamic filter definitions, options, and numeric bounds for storefront. |
| `import_compatibility_csv_row` | `catalog/compatibility_csv.py` | Import one row for types, product_compatibilities, variant_compatibilities, or rules. |
| `import_compatibility_csv_text` | `catalog/compatibility_csv.py` | — |
| `export_compatibility_csv_text` | `catalog/compatibility_csv.py` | — |
| `get_compat_cache_version` | `catalog/compatibility_services.py` | — |
| `invalidate_compatibility_cache` | `catalog/compatibility_services.py` | — |
| `validate_rule_conditions` | `catalog/compatibility_services.py` | Validate a CompatibilityRule JSON condition tree safely (no executable code). |
| `evaluate_rule_conditions` | `catalog/compatibility_services.py` | Evaluate validated JSON condition tree -> 'match', 'no_match', or 'unknown'. |
| `check_compatibility` | `catalog/compatibility_services.py` | Resolve compatibility between two products/variants following strict priority order. |
| `get_product_compatibility_bundle` | `catalog/compatibility_services.py` | Return verified compatible items, incompatibilities, and rule candidates. |
| `verify_product_compatibility` | `catalog/compatibility_services.py` | — |
| `verify_variant_compatibility` | `catalog/compatibility_services.py` | — |
| `parse_conditions_json` | `catalog/compatibility_services.py` | — |
| `get_variant_info` | `catalog/services.py` | Return variant details for cross-app consumers without exposing models. |
| `get_variant_pictures` | `catalog/services.py` | For each variant its product type and a small picture ("" without one). |
| `get_variants_by_ids` | `catalog/services.py` | Batch-fetch variant metadata by IDs. |
| `get_variant_label_data` | `catalog/services.py` | What a printed label needs for one variant, or None if it does not exist. |
| `search_variants_for_labels` | `catalog/services.py` | Variants whose SKU, title or product name contains ``query`` (or whose id it is). |
| `get_variant_id_by_sku` | `catalog/services.py` | Resolve a ProductVariant primary key by SKU without exposing models. |
| `get_variant_sku_map` | `catalog/services.py` | Return a mapping of variant_id -> SKU string. |
| `get_all_variant_policy_inputs` | `catalog/services.py` | Return SKU and product metadata for inventory policy/review generation. |
| `update_product_search_vector` | `catalog/services.py` | Populate PostgreSQL SearchVector for a product. |
| `public_products` | `catalog/services.py` | — |
| `search_products` | `catalog/services.py` | Search and filter active products with bounded prefetches (no N+1). |
| `search_suggestions` | `catalog/services.py` | Return autocomplete suggestions for partial search terms. |
| `search_category_suggestions` | `catalog/services.py` | — |
| `compare_products` | `catalog/services.py` | Compare 2 to 4 products of the same product_type with aligned attribute rows. |
| `upload_product_media` | `catalog/services.py` | Validate and store product image in Cloudinary or local media, then trigger resizing. |
| `product_order_cells` | `catalog/services.py` | — |
| `variant_shipping_cells` | `catalog/services.py` | Prefetch ``product__media_links__media_asset`` when reading several variants. |
| `export_products_csv` | `catalog/services.py` | Export all products and variants to CSV. |
| `import_products_csv` | `catalog/services.py` | Import products/variants from CSV, rejecting bad rows with clear errors. |
| `set_product_attribute` | `catalog/services.py` | — |
| `set_variant_attribute` | `catalog/services.py` | — |
| `get_cached_active_categories` | `catalog/services.py` | Return active categories from Redis/cache, populating on cache miss. |
| `invalidate_catalog_cache` | `catalog/services.py` | — |
| `made_to_order_variant_ids` | `catalog/services.py` | Variants of products that are printed after the order: they have no stock to run out of. |
| `variants_for_sale_without_stock` | `catalog/services.py` | Variants the shop shows as sold out because nobody entered their stock. |
| `spool_count` | `catalog/spools.py` | 5 for “5 kg (5 × 1 kg spools)”, 1 for “1 kg”, 0 when the shop cannot know. |
| `spool_prices` | `catalog/spools.py` | The filament with the most pack sizes: one spool, then each pack with its saving. |
| `range_numbers` | `catalog/spools.py` | Numbers for the About page, counted now. One that cannot be counted is left out. |
| `request_alert` | `catalog/stock_alerts.py` | Save the request. A second one for the same variant and address changes nothing. |
| `send_due_alerts` | `catalog/stock_alerts.py` | Queue the email of every open request whose variant is in stock; returns how many. |
| `alerts_for_email` | `catalog/stock_alerts.py` | — |
| `delete_alerts_for_email` | `catalog/stock_alerts.py` | — |
| `send_stock_alerts_task` | `catalog/tasks.py` | Email the visitors who asked about a variant that is in stock again. |
| `generate_responsive_media` | `catalog/tasks.py` | Generate 300px thumb and 800px medium variants for pictures stored on this server. |
| `validate_menu_picture_url` | `catalog/validators.py` | Accept only a picture on an allowed media host: the storefront loads no others. |
| `validate_model_3d_url` | `catalog/validators.py` | Accept only an https .glb file on an allowed media host (CLOUDINARY_ALLOWED_DOMAINS). |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `send-stock-alerts` | `catalog.tasks.send_stock_alerts_task` | every 300 s |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-050](../../07-api/api-modules/catalog.md#api-050--get-apiv1admincatalogattribute-definitions) | GET `/api/v1/admin/catalog/attribute-definitions/` | Staff: `accounts.manage_product` |
| [API-051](../../07-api/api-modules/catalog.md#api-051--post-apiv1admincatalogattribute-definitions) | POST `/api/v1/admin/catalog/attribute-definitions/` | Staff: `accounts.manage_product` |
| [API-052](../../07-api/api-modules/catalog.md#api-052--patch-apiv1admincatalogattribute-definitionsintdefinition_id) | PATCH `/api/v1/admin/catalog/attribute-definitions/<int:definition_id>/` | Staff: `accounts.manage_product` |
| [API-053](../../07-api/api-modules/catalog.md#api-053--delete-apiv1admincatalogattribute-definitionsintdefinition_id) | DELETE `/api/v1/admin/catalog/attribute-definitions/<int:definition_id>/` | Staff: `accounts.manage_product` |
| [API-054](../../07-api/api-modules/catalog.md#api-054--get-apiv1admincatalogattribute-groups) | GET `/api/v1/admin/catalog/attribute-groups/` | Staff: `accounts.manage_product` |
| [API-055](../../07-api/api-modules/catalog.md#api-055--post-apiv1admincatalogattribute-groups) | POST `/api/v1/admin/catalog/attribute-groups/` | Staff: `accounts.manage_product` |
| [API-056](../../07-api/api-modules/catalog.md#api-056--patch-apiv1admincatalogattribute-groupsintgroup_id) | PATCH `/api/v1/admin/catalog/attribute-groups/<int:group_id>/` | Staff: `accounts.manage_product` |
| [API-057](../../07-api/api-modules/catalog.md#api-057--delete-apiv1admincatalogattribute-groupsintgroup_id) | DELETE `/api/v1/admin/catalog/attribute-groups/<int:group_id>/` | Staff: `accounts.manage_product` |
| [API-058](../../07-api/api-modules/catalog.md#api-058--get-apiv1admincatalogattribute-options) | GET `/api/v1/admin/catalog/attribute-options/` | Staff: `accounts.manage_product` |
| [API-059](../../07-api/api-modules/catalog.md#api-059--post-apiv1admincatalogattribute-options) | POST `/api/v1/admin/catalog/attribute-options/` | Staff: `accounts.manage_product` |
| [API-060](../../07-api/api-modules/catalog.md#api-060--patch-apiv1admincatalogattribute-optionsintoption_id) | PATCH `/api/v1/admin/catalog/attribute-options/<int:option_id>/` | Staff: `accounts.manage_product` |
| [API-061](../../07-api/api-modules/catalog.md#api-061--delete-apiv1admincatalogattribute-optionsintoption_id) | DELETE `/api/v1/admin/catalog/attribute-options/<int:option_id>/` | Staff: `accounts.manage_product` |
| [API-062](../../07-api/api-modules/catalog.md#api-062--get-apiv1admincatalogbrands) | GET `/api/v1/admin/catalog/brands/` | Staff: `accounts.manage_product` |
| [API-063](../../07-api/api-modules/catalog.md#api-063--post-apiv1admincatalogbrands) | POST `/api/v1/admin/catalog/brands/` | Staff: `accounts.manage_product` |
| [API-064](../../07-api/api-modules/catalog.md#api-064--get-apiv1admincatalogcategories) | GET `/api/v1/admin/catalog/categories/` | Staff: `accounts.manage_product` |
| [API-065](../../07-api/api-modules/catalog.md#api-065--post-apiv1admincatalogcategories) | POST `/api/v1/admin/catalog/categories/` | Staff: `accounts.manage_product` |
| [API-066](../../07-api/api-modules/catalog.md#api-066--get-apiv1admincatalogcompatibility-rules) | GET `/api/v1/admin/catalog/compatibility-rules/` | Staff: `accounts.manage_product` |
| [API-067](../../07-api/api-modules/catalog.md#api-067--post-apiv1admincatalogcompatibility-rules) | POST `/api/v1/admin/catalog/compatibility-rules/` | Staff: `accounts.manage_product` |
| [API-068](../../07-api/api-modules/catalog.md#api-068--patch-apiv1admincatalogcompatibility-rulesintrule_id) | PATCH `/api/v1/admin/catalog/compatibility-rules/<int:rule_id>/` | Staff: `accounts.manage_product` |
| [API-069](../../07-api/api-modules/catalog.md#api-069--delete-apiv1admincatalogcompatibility-rulesintrule_id) | DELETE `/api/v1/admin/catalog/compatibility-rules/<int:rule_id>/` | Staff: `accounts.manage_product` |
| [API-070](../../07-api/api-modules/catalog.md#api-070--get-apiv1admincatalogcompatibility-types) | GET `/api/v1/admin/catalog/compatibility-types/` | Staff: `accounts.manage_product` |
| [API-071](../../07-api/api-modules/catalog.md#api-071--post-apiv1admincatalogcompatibility-types) | POST `/api/v1/admin/catalog/compatibility-types/` | Staff: `accounts.manage_product` |
| [API-072](../../07-api/api-modules/catalog.md#api-072--get-apiv1admincatalogproduct-compatibilities) | GET `/api/v1/admin/catalog/product-compatibilities/` | Staff: `accounts.manage_product` |
| [API-073](../../07-api/api-modules/catalog.md#api-073--post-apiv1admincatalogproduct-compatibilities) | POST `/api/v1/admin/catalog/product-compatibilities/` | Staff: `accounts.manage_product` |
| [API-074](../../07-api/api-modules/catalog.md#api-074--post-apiv1admincatalogproduct-compatibilitiesintcompat_idverify) | POST `/api/v1/admin/catalog/product-compatibilities/<int:compat_id>/verify/` | Staff: `accounts.manage_product` |
| [API-075](../../07-api/api-modules/catalog.md#api-075--get-apiv1admincatalogproduct-type-attributes) | GET `/api/v1/admin/catalog/product-type-attributes/` | Staff: `accounts.manage_product` |
| [API-076](../../07-api/api-modules/catalog.md#api-076--post-apiv1admincatalogproduct-type-attributes) | POST `/api/v1/admin/catalog/product-type-attributes/` | Staff: `accounts.manage_product` |
| [API-077](../../07-api/api-modules/catalog.md#api-077--patch-apiv1admincatalogproduct-type-attributesintmapping_id) | PATCH `/api/v1/admin/catalog/product-type-attributes/<int:mapping_id>/` | Staff: `accounts.manage_product` |
| [API-078](../../07-api/api-modules/catalog.md#api-078--delete-apiv1admincatalogproduct-type-attributesintmapping_id) | DELETE `/api/v1/admin/catalog/product-type-attributes/<int:mapping_id>/` | Staff: `accounts.manage_product` |
| [API-079](../../07-api/api-modules/catalog.md#api-079--get-apiv1admincatalogproducts) | GET `/api/v1/admin/catalog/products/` | Staff: `accounts.manage_product` |
| [API-080](../../07-api/api-modules/catalog.md#api-080--post-apiv1admincatalogproducts) | POST `/api/v1/admin/catalog/products/` | Staff: `accounts.manage_product` |
| [API-081](../../07-api/api-modules/catalog.md#api-081--get-apiv1admincatalogproductsintproduct_id) | GET `/api/v1/admin/catalog/products/<int:product_id>/` | Staff: `accounts.manage_product` |
| [API-082](../../07-api/api-modules/catalog.md#api-082--patch-apiv1admincatalogproductsintproduct_id) | PATCH `/api/v1/admin/catalog/products/<int:product_id>/` | Staff: `accounts.manage_product` |
| [API-083](../../07-api/api-modules/catalog.md#api-083--delete-apiv1admincatalogproductsintproduct_id) | DELETE `/api/v1/admin/catalog/products/<int:product_id>/` | Staff: `accounts.manage_product` |
| [API-084](../../07-api/api-modules/catalog.md#api-084--get-apiv1admincatalogproductsintproduct_idattributes) | GET `/api/v1/admin/catalog/products/<int:product_id>/attributes/` | Staff: `accounts.manage_product` |
| [API-085](../../07-api/api-modules/catalog.md#api-085--post-apiv1admincatalogproductsintproduct_idattributes) | POST `/api/v1/admin/catalog/products/<int:product_id>/attributes/` | Staff: `accounts.manage_product` |
| [API-086](../../07-api/api-modules/catalog.md#api-086--delete-apiv1admincatalogproductsintproduct_idattributes) | DELETE `/api/v1/admin/catalog/products/<int:product_id>/attributes/` | Staff: `accounts.manage_product` |
| [API-087](../../07-api/api-modules/catalog.md#api-087--post-apiv1admincatalogproductsintproduct_idmedia) | POST `/api/v1/admin/catalog/products/<int:product_id>/media/` | Staff: `accounts.manage_product` |
| [API-088](../../07-api/api-modules/catalog.md#api-088--post-apiv1admincatalogproductsintproduct_idvariants) | POST `/api/v1/admin/catalog/products/<int:product_id>/variants/` | Staff: `accounts.manage_product` |
| [API-089](../../07-api/api-modules/catalog.md#api-089--get-apiv1admincatalogproductsexport-csv) | GET `/api/v1/admin/catalog/products/export-csv/` | Staff: `accounts.manage_product` |
| [API-090](../../07-api/api-modules/catalog.md#api-090--post-apiv1admincatalogproductsimport-csv) | POST `/api/v1/admin/catalog/products/import-csv/` | Staff: `accounts.manage_product` |
| [API-091](../../07-api/api-modules/catalog.md#api-091--get-apiv1admincatalogvariant-compatibilities) | GET `/api/v1/admin/catalog/variant-compatibilities/` | Staff: `accounts.manage_product` |
| [API-092](../../07-api/api-modules/catalog.md#api-092--post-apiv1admincatalogvariant-compatibilities) | POST `/api/v1/admin/catalog/variant-compatibilities/` | Staff: `accounts.manage_product` |
| [API-093](../../07-api/api-modules/catalog.md#api-093--post-apiv1admincatalogvariant-compatibilitiesintcompat_idverify) | POST `/api/v1/admin/catalog/variant-compatibilities/<int:compat_id>/verify/` | Staff: `accounts.manage_product` |
| [API-094](../../07-api/api-modules/catalog.md#api-094--get-apiv1admincatalogvariantsintvariant_idattributes) | GET `/api/v1/admin/catalog/variants/<int:variant_id>/attributes/` | Staff: `accounts.manage_product` |
| [API-095](../../07-api/api-modules/catalog.md#api-095--post-apiv1admincatalogvariantsintvariant_idattributes) | POST `/api/v1/admin/catalog/variants/<int:variant_id>/attributes/` | Staff: `accounts.manage_product` |
| [API-096](../../07-api/api-modules/catalog.md#api-096--delete-apiv1admincatalogvariantsintvariant_idattributes) | DELETE `/api/v1/admin/catalog/variants/<int:variant_id>/attributes/` | Staff: `accounts.manage_product` |
| [API-097](../../07-api/api-modules/catalog.md#api-097--get-apiv1catalogattributesschema) | GET `/api/v1/catalog/attributes/schema/` | Public |
| [API-098](../../07-api/api-modules/catalog.md#api-098--get-apiv1catalogbrands) | GET `/api/v1/catalog/brands/` | Public |
| [API-099](../../07-api/api-modules/catalog.md#api-099--get-apiv1catalogcategories) | GET `/api/v1/catalog/categories/` | Public |
| [API-100](../../07-api/api-modules/catalog.md#api-100--get-apiv1catalogcompare) | GET `/api/v1/catalog/compare/` | Public |
| [API-101](../../07-api/api-modules/catalog.md#api-101--get-apiv1catalogcompatibilitycheck) | GET `/api/v1/catalog/compatibility/check/` | Public |
| [API-102](../../07-api/api-modules/catalog.md#api-102--get-apiv1catalogcompatibilitytypes) | GET `/api/v1/catalog/compatibility/types/` | Public |
| [API-103](../../07-api/api-modules/catalog.md#api-103--get-apiv1catalogfacets) | GET `/api/v1/catalog/facets/` | Public |
| [API-104](../../07-api/api-modules/catalog.md#api-104--get-apiv1catalogproducts) | GET `/api/v1/catalog/products/` | Public |
| [API-105](../../07-api/api-modules/catalog.md#api-105--get-apiv1catalogproductsslugslug) | GET `/api/v1/catalog/products/<slug:slug>/` | Public |
| [API-106](../../07-api/api-modules/catalog.md#api-106--get-apiv1catalogproductsslugslugcompatible) | GET `/api/v1/catalog/products/<slug:slug>/compatible/` | Public |
| [API-107](../../07-api/api-modules/catalog.md#api-107--get-apiv1catalogsearchsuggestions) | GET `/api/v1/catalog/search/suggestions/` | Public |
| [API-395](../../07-api/api-modules/catalog.md#api-395--get-apiv1catalogspool-prices) | GET `/api/v1/catalog/spool-prices/` | Public |
| [API-393](../../07-api/api-modules/catalog.md#api-393--post-apiv1catalogstock-alerts) | POST `/api/v1/catalog/stock-alerts/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| brands | Activate selected; Deactivate / Archive selected |
| 3D models | — |
| categories | Activate selected; Deactivate / Archive selected |
| products | Activate selected; Deactivate / Archive selected; Duplicate selected products & variants; Made by us: tick for selected; Made by us: untick for selected |
| product variants | Activate selected; Deactivate / Archive selected; Apply percentage discount from MRP / adjust prices; Quick adjust warehouse stock |
| earlier prices | — |
| stock alerts | — |
| attribute groups | — |
| attribute definitions | — |
| attribute options | — |
| product type attributes | — |
| attribute values | — |
| variant attribute values | — |
| compatibility types | — |
| product compatibilitys | Verify selected compatibility records; Reject selected compatibility records; Activate selected; Deactivate / Archive selected |
| variant compatibilitys | Verify selected variant compatibility records; Reject selected variant compatibility records; Activate selected; Deactivate / Archive selected |
| compatibility rules | — |
| bundle items | — |

### Commands

`python manage.py import_attributes_csv`, `python manage.py import_compatibility_csv`, `python manage.py seed_demo_catalog`.

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [checkout](checkout.md), [common](common.md), [integrations](integrations.md), [inventory](inventory.md), [media_master](media_master.md), [notifications](notifications.md)
- **Used by:** [accounts](accounts.md), [b2b](b2b.md), [cart](cart.md), [checkout](checkout.md), [cms](cms.md), [common](common.md), [editorial](editorial.md), [inventory](inventory.md), [labels](labels.md), [media_master](media_master.md), [notifications](notifications.md), [orders](orders.md), [pricing](pricing.md), [returns](returns.md), [reviews](reviews.md), [tax](tax.md)
- **Tests** in `backend/catalog/tests/`: `test_admin_product_code.py`, `test_catalog.py`, `test_catalogue_import_keeps_data.py`, `test_category_menu_pictures.py`, `test_compatibility.py`, `test_demo_visibility.py`, `test_dynamic_attributes.py`, `test_listing_order.py`, `test_model_3d_url.py`, `test_printed_to_order.py`, `test_prior_price.py`, `test_product_list_cache.py`, `test_product_origin.py`, `test_product_page.py`, `test_spools.py`, `test_variant_sizes.py`

<!-- generated:end -->

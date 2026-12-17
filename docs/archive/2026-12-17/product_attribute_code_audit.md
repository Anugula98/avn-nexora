> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Dynamic Product Attribute Code Audit

## Existing Models & Endpoints Audited
- `catalog.models.Product`: Already supported all 8 `PRODUCT_TYPES` (`printer`, `scanner`, `filament`, `resin`, `accessory`, `spare_part`, `printed_product`, `service`) plus authoritative fields `warranty_months`, `lead_time_days`, `min_order_quantity`, `weight_grams`, `dimensions_cm`, `highlights`, `datasheet_url`, `user_manual_url`.
- `catalog.models.ProductVariant`: Already owned `colour`, `colour_hex`, `material`, `sku`, `price_inr`, `mrp_inr`.
- `catalog.models.AttributeDefinition` & `AttributeValue`: Extended in-place rather than replaced, preserving existing product-attribute records and migrations.
- `catalog.services.search_products` & `ProductFacetsView`: Upgraded from static `CATALOG_ATTRIBUTE_FILTERS` to query dynamic `AttributeDefinition(is_filterable=True)` and numeric `min_`/`max_` ranges while preserving legacy keys.
- React Storefront (`CatalogListing`, `ProductInteractive`, `products/[slug]/page.tsx`, `compare/page.tsx`): Extended to render `grouped_specifications`, variant `resolved_attributes`, and numeric range facets without hardcoding product-specific attribute names.

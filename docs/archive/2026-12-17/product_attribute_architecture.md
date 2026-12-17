> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Dynamic Product Attribute Architecture

AVN Nexora's Dynamic Product Attribute Management system extends `catalog` without duplicating existing product or attribute tables.

## Core Design Principles
1. **Shared Reusable Definitions**: `AttributeDefinition` uses `product_type=""` for shared attributes (e.g. `technology`, `material`, `dimensions_cm`) mapped across multiple product types via `ProductTypeAttribute`.
2. **Attribute Groups**: 15 seeded `AttributeGroup` categories organize technical specifications in a consistent order across APIs and storefront pages.
3. **Inheritance Resolution**:
   - `VariantAttributeValue` (highest priority, per-SKU override)
   - `AttributeValue` (product-level default)
   - Authoritative `Product` / `ProductVariant` model fields (`colour`, `colour_hex`, `material`, `warranty_months`, `lead_time_days`, `min_order_quantity`, `weight_grams`, `dimensions_cm`)
   - `AttributeDefinition.default_value` (fallback)
4. **Typed Validation**: `catalog.attribute_services.validate_attribute_value` validates `text`, `integer`, `decimal`, `boolean`, `single_select`, `multi_select`, `range`, `json`, and `url` values with JSON `validation_rules`.

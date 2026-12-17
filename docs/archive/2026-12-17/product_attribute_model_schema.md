> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Dynamic Product Attribute Model Schema

| Model | Key Fields | Purpose |
|---|---|---|
| `AttributeGroup` | `code`, `name`, `description`, `position`, `is_active`, `created_at`, `updated_at` | Logical specification sections (15 seeded groups) |
| `AttributeDefinition` | `code`, `name`, `group`, `product_type`, `data_type`, `unit`, `default_value`, `validation_rules`, `is_filterable`, `is_searchable`, `is_comparable`, `is_variant_attribute`, `is_visible`, `is_active`, `position` | Reusable attribute schema and display/filter flags |
| `AttributeOption` | `attribute`, `code`, `label`, `value`, `colour_hex`, `position`, `is_active` | Controlled vocabulary and swatch colours for select attributes |
| `ProductTypeAttribute` | `product_type`, `attribute`, `is_required`, `position`, `is_active` | Maps shared attributes to each of the 8 product types |
| `AttributeValue` | `product`, `definition`, `value`, `created_at`, `updated_at` | Product-level specification values |
| `VariantAttributeValue` | `variant`, `attribute`, `value`, `created_at`, `updated_at` | SKU-level attribute overrides |

## Migrations
- `catalog/migrations/0008_attributegroup_alter_attributedefinition_options_and_more.py`: Schema migration.
- `catalog/migrations/0009_seed_attribute_groups.py`: Seeds the 15 `AttributeGroup` records and backfills `ProductTypeAttribute` mappings idempotently.

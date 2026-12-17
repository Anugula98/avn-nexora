> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Dynamic Product Attribute Admin Guide

All attribute models are registered in Django Unfold Admin with `CSVAdminMixin` (CSV/XLSX import, export, template download, pagination, timestamps, and AuditLog diffing) and `ActiveToggleMixin` bulk activate/deactivate actions:

1. **Attribute Groups** (`/admin/catalog/attributegroup/`): Manage specification headings and ordering.
2. **Attribute Definitions** (`/admin/catalog/attributedefinition/`): Configure `data_type`, `unit`, JSON `validation_rules`, filter/search/compare/variant flags, and inline `AttributeOption`s.
3. **Product Type Attributes** (`/admin/catalog/producttypeattribute/`): Assign shared definitions to `printer`, `scanner`, `filament`, `resin`, `accessory`, `spare_part`, `printed_product`, or `service`, and mark `is_required`.
4. **Product & Variant Values**: Edit product-level defaults in `/admin/catalog/attributevalue/` and per-SKU overrides inline inside `/admin/catalog/productvariant/` (`VariantAttributeValueInline`). Both validate values against `data_type` and `validation_rules` on save.

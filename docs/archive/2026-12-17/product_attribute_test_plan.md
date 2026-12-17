> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Dynamic Product Attribute Test Plan

Automated coverage lives in `backend/catalog/tests/test_dynamic_attributes.py`:
- **Typed validation**: `text`, `integer`, `decimal`, `boolean`, `single_select`, `multi_select`, `range`, `json`, and `url` valid normalization and invalid input rejection.
- **Inheritance & Required Checks**: `VariantAttributeValue` overriding `AttributeValue`, authoritative field resolution (`warranty_months`), `AttributeGroup` sorting, and `validate_required_attributes`.
- **Search, Facets & Comparison**: Numeric range filtering (`min_<code >` / `max_<code >`), searchable attributes (`q`), `ProductFacetsView` min/max/options, and `compare_products`.
- **Admin APIs & CLI**: RBAC permission checks, validation errors on invalid API payloads, and `import_attributes_csv` `--dry-run` rollback and import persistence.

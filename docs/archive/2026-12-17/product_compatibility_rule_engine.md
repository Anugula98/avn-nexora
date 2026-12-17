> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Compatibility Rule Engine

`catalog.compatibility_services` evaluates `CompatibilityRule.conditions` JSON trees safely without `eval` or `exec`.

## Supported Combinators & Operators
- **Combinators**: `and`, `or`
- **Operators**: `eq`, `neq`, `gt`, `gte`, `lt`, `lte`, `in`, `not_in`, `contains`, `intersects`, `range_contains`

## Example JSON Rule (FDM Printer -> Filament)
```json
{
  "and": [
    {"source_attr": "technology", "operator": "eq", "value": "FDM"},
    {"source_attr": "supported_materials", "operator": "intersects", "target_attr": "material"},
    {"source_attr": "nozzle_temp_range", "operator": "range_contains", "target_attr": "recommended_temp"}
  ]
}
```
- Uses `resolve_product_attributes` so variant-level overrides (`VariantAttributeValue`) take precedence over product-level defaults (`AttributeValue`) and authoritative fields.
- Missing attributes produce `"unknown"` rather than auto-matching.
- Safety-critical `not_compatible_with` rules are always evaluated before positive rules.

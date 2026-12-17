> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Product Compatibility Architecture

AVN Nexora's Product Compatibility Management module delivers verified, rule-aware compatibility matching across all 8 product types without duplicating existing product or attribute structures.

## Resolution Pipeline
1. **Verified Explicit Variant Incompatibility** (`VariantCompatibility` with `not_compatible_with`, `verification_status="verified"`, `is_active=True`)
2. **Verified Explicit Variant Compatibility** (`VariantCompatibility` verified & active)
3. **Verified Explicit Product Incompatibility** (`ProductCompatibility` with `not_compatible_with`, `verification_status="verified"`, `is_active=True`)
4. **Verified Explicit Product Compatibility** (`ProductCompatibility` verified & active)
5. **Safe JSON Compatibility Rules** (`CompatibilityRule` using dynamic attributes; negative safety rules take precedence over positive rules; missing attributes evaluate to `unknown`)
6. **Unknown Compatibility** (fallback when neither explicit verified records nor complete rule data exist)

## Key Guarantees
- Unverified records (`pending`, `rejected`, `expired`) are never exposed to shoppers as confirmed compatibility.
- Directional relationships (`requires`, `replacement_for`, `upgrade_for`, `accessory_for`, `material_for`, `optional_for`) never reverse automatically; symmetric relationships (`compatible_with`, `not_compatible_with`) resolve bidirectionally.
- Commercial add-on suggestions are separated from verified technical fitment claims in the storefront.

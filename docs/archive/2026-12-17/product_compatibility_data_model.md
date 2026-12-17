> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Product Compatibility Data Model

| Django Model | Database Table | Key Fields |
|---|---|---|
| `CompatibilityType` | `compatibility_types` | `code`, `name`, `description`, `is_symmetric`, `is_active`, `created_at`, `updated_at` |
| `ProductCompatibility` | `product_compatibilities` | `source_product`, `target_product`, `compatibility_type`, `notes`, `verification_status`, `verification_source`, `verified_at`, `verified_by`, `is_active`, `created_at`, `updated_at` |
| `VariantCompatibility` | `variant_compatibilities` | `source_variant`, `target_variant`, `compatibility_type`, `notes`, `verification_status`, `verification_source`, `verified_at`, `verified_by`, `is_active`, `created_at`, `updated_at` |
| `CompatibilityRule` | `compatibility_rules` | `code`, `name`, `description`, `source_product_type`, `target_product_type`, `compatibility_type`, `conditions`, `priority`, `is_active`, `created_at`, `updated_at` |

## Constraints & Indexes
- Self-referencing relationships (`source == target`) are blocked in `clean()` and `save()`.
- Composite unique constraints prevent duplicate `(source, target, compatibility_type)` pairs.
- Indexes on `(source_*, verification_status, is_active)`, `(target_*, verification_status, is_active)`, and `(source_product_type, target_product_type, is_active, priority)`.
- Seeded `CompatibilityType` codes (`0011_seed_compatibility_types.py`): `compatible_with`, `requires`, `replacement_for`, `upgrade_for`, `accessory_for`, `material_for`, `optional_for`, `not_compatible_with`.

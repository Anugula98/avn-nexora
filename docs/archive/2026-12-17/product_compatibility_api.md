> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Product Compatibility REST APIs

## Public Storefront Endpoints
- `GET /api/v1/catalog/compatibility/types/`: Lists active compatibility types.
- `GET /api/v1/catalog/products/<slug>/compatible/?kind=materials|accessories|spare_parts`: Returns verified compatible products grouped by role, candidate rule matches (marked `is_verified: false`), and verified incompatibilities.
- `GET /api/v1/catalog/compatibility/check/?source_product=<slug>&target_product=<slug>&source_sku=<sku>&target_sku=<sku>`: Evaluates compatibility using the full priority pipeline.
- `GET /api/v1/catalog/products/<slug>/`: Preserves `compatible_with` for backward compatibility while exposing `compatibility_type_code`, `verification_status`, `verification_source`, and `is_active`.

## Admin Endpoints (`accounts.manage_product` RBAC)
- `GET/POST /api/v1/admin/catalog/compatibility-types/`
- `GET/POST /api/v1/admin/catalog/product-compatibilities/` (filters: `source_product`, `target_product`, `product_type`, `brand`, `category`, `compatibility_type`, `verification_status`)
- `POST /api/v1/admin/catalog/product-compatibilities/<compat_id>/verify/`
- `GET/POST /api/v1/admin/catalog/variant-compatibilities/`
- `POST /api/v1/admin/catalog/variant-compatibilities/<compat_id>/verify/`
- `GET/POST /api/v1/admin/catalog/compatibility-rules/` & `PATCH/DELETE .../<rule_id>/`

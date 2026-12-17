> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Dynamic Product Attribute API Contracts

## Public Storefront Endpoints
- `GET /api/v1/catalog/products/<slug>/`: Includes legacy `attributes`, new `grouped_specifications` (`[{code, name, position, attributes}]`), and `variants[].resolved_attributes`.
- `GET /api/v1/catalog/facets/?product_type=<type>&category=<slug>`: Returns legacy flat facet arrays alongside `attribute_filters` (`code`, `name`, `unit`, `data_type`, `options`, `option_items`, `min`, `max`).
- `GET /api/v1/catalog/products/?<code >=<val>&min_<code >=<n>&max_<code >=<n>`: Filters dynamically by filterable attributes and numeric ranges.
- `GET /api/v1/catalog/compare/?ids=1,2`: Aligns `is_comparable=True` attributes across 2–4 products with `group_name`.
- `GET /api/v1/catalog/attributes/schema/?product_type=<type>`: Returns active `AttributeGroup`s and `ProductTypeAttribute` mappings.

## Admin Endpoints (`accounts.manage_product` RBAC)
- `GET/POST /api/v1/admin/catalog/attribute-groups/` & `PATCH/DELETE .../<group_id>/`
- `GET/POST /api/v1/admin/catalog/attribute-definitions/` & `PATCH/DELETE .../<definition_id>/`
- `GET/POST /api/v1/admin/catalog/attribute-options/` & `PATCH/DELETE .../<option_id>/`
- `GET/POST /api/v1/admin/catalog/product-type-attributes/` & `PATCH/DELETE .../<mapping_id>/`
- `GET/POST/DELETE /api/v1/admin/catalog/products/<product_id>/attributes/`
- `GET/POST/DELETE /api/v1/admin/catalog/variants/<variant_id>/attributes/`

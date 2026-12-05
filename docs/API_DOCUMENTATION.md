# AVN Nexora API Documentation (v1)

Interactive OpenAPI documentation is served at `/api/docs/` and the raw schema at `/api/schema/`.

## Phase 0 – Auth, RBAC, Audit & Flags
- `GET /healthz`, `GET /readyz`
- `GET /api/v1/auth/csrf/`
- `POST /api/v1/auth/register/`, `POST /api/v1/auth/verify-email/`
- `POST /api/v1/auth/login/`, `POST /api/v1/auth/logout/`
- `POST /api/v1/auth/password-reset/`, `POST /api/v1/auth/password-reset/confirm/`
- `GET, PATCH /api/v1/auth/me/`
- `GET, POST /api/v1/auth/addresses/`, `DELETE /api/v1/auth/addresses/<id>/`
- `POST /api/v1/auth/mfa/setup|enable|disable/`
- `GET, POST /api/v1/admin/users/`, `GET, PATCH /api/v1/admin/users/<id>/`
- `GET /api/v1/admin/audit-logs/`, `GET, PATCH /api/v1/admin/flags/`

## Phase 1 – Catalog, Inventory, Cart & Wishlist
- `GET /api/v1/catalog/brands/`
- `GET /api/v1/catalog/categories/`
- `GET /api/v1/catalog/products/` (supports `q`, `category`, `brand`, `product_type`, `material`, `colour`, `min_price`, `max_price`, `in_stock`, `page`)
- `GET /api/v1/catalog/products/<slug>/`
- `GET /api/v1/catalog/search/suggestions/?q=...`
- `GET /api/v1/catalog/compare/?ids=1,2`
- `GET, POST /api/v1/admin/catalog/brands|categories|products/`
- `GET, PATCH, DELETE /api/v1/admin/catalog/products/<id>/`
- `POST /api/v1/admin/catalog/products/<id>/variants|media/`
- `POST /api/v1/admin/catalog/products/import-csv/`, `GET /api/v1/admin/catalog/products/export-csv/`
- `GET, POST /api/v1/admin/inventory/warehouses|suppliers|stock/`, `GET /api/v1/admin/inventory/movements/`
- `GET /api/v1/cart/`, `POST /api/v1/cart/items/`, `DELETE /api/v1/cart/items/<variant_id>/`
- `GET, POST /api/v1/wishlist/`, `DELETE /api/v1/wishlist/<variant_id>/`

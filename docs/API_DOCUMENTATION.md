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

## Phase 2 – Orders, Promotions, Checkout, Payments, Shipping, Invoices, Returns & Notifications
- `GET /api/v1/orders/`, `GET /api/v1/orders/<order_number>/`, `POST /api/v1/orders/<order_number>/cancel/`
- `GET /api/v1/admin/orders/`, `POST /api/v1/admin/orders/<order_id>/transition/`
- `POST /api/v1/promotions/validate/`, `GET, POST /api/v1/admin/promotions/coupons/`, `GET, PATCH, DELETE /api/v1/admin/promotions/coupons/<id>/`
- `POST /api/v1/checkout/sessions/`, `POST /api/v1/checkout/sessions/<token>/confirm/`, `GET, PATCH /api/v1/admin/checkout/seller-settings/`
- `POST /api/v1/payments/orders/<order_number>/initiate/`, `POST /api/v1/payments/verify/`, `POST /api/v1/payments/webhook/`, `GET /api/v1/admin/payments/reconciliation/`
- `POST /api/v1/admin/shipping/shipments/`, `POST /api/v1/shipping/webhook/`, `GET /api/v1/orders/<order_number>/tracking/`
- `GET /api/v1/invoices/<id>/download-link/`, `GET /api/v1/invoices/download/`, `GET /api/v1/admin/invoices/gst-summary/`, `GET /api/v1/admin/invoices/export-csv/`
- `GET, POST /api/v1/returns/`, `POST /api/v1/admin/returns/<id>/approve/`, `POST /api/v1/admin/returns/<id>/inspect/`
- `POST /api/v1/warranty/register/`, `POST /api/v1/warranty/claims/`
- `GET /api/v1/admin/notifications/templates/`, `PATCH /api/v1/admin/notifications/templates/<event_key>/`, `GET /api/v1/admin/notifications/logs/`

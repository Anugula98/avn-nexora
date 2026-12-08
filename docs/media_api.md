# Media Master REST API Reference

## Public Storefront Endpoints
- `GET /api/v1/media/resolve/variant/<variant_id>/?preset=product-detail`
- `GET /api/v1/media/transformations/`

## Authenticated Customer Uploads
- `POST /api/v1/media/customer-upload/` (multipart `file`: `.stl`, `.3mf`, `.obj`, `.step`, `.stp`, `.jpg`, `.jpeg`, `.png`, `.pdf`, max 50MB, stored privately)

## Admin Endpoints (`RBACPermission`, `accounts.manage_product`)
- `GET, POST /api/v1/admin/media/folders/`
- `GET /api/v1/admin/media/assets/`
- `POST /api/v1/admin/media/assets/signed-upload/`
- `POST /api/v1/admin/media/assets/register/`
- `POST /api/v1/admin/media/assets/<asset_id>/safe-delete/`
- `GET, POST /api/v1/admin/media/products/`
- `GET, POST /api/v1/admin/media/variants/`
- `GET, POST /api/v1/admin/media/categories/`
- `GET, POST /api/v1/admin/media/brands/`
- `GET, POST /api/v1/admin/media/transformations/`
- `GET, POST /api/v1/admin/media/tags/`
- `GET /api/v1/admin/media/history/`
- `GET /api/v1/admin/media/reports/`

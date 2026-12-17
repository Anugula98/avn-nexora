> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Media Master REST API Reference

All of these answer 404 while the `media_master_api` flag is off, which is the default.

## Public Storefront Endpoints
- `GET /api/v1/media/resolve/variant/<variant_id>/?preset=product-detail`

## Authenticated Customer Uploads
- `POST /api/v1/media/customer-upload/` (multipart `file`: `.stl`, `.3mf`, `.obj`, `.step`, `.stp`, `.jpg`, `.jpeg`, `.png`, `.pdf`, max 50MB, stored privately)

## Admin Endpoints (`RBACPermission`, `accounts.manage_product`)
- `GET /api/v1/admin/media/assets/`
- `POST /api/v1/admin/media/assets/signed-upload/`
- `POST /api/v1/admin/media/assets/register/`
- `POST /api/v1/admin/media/assets/<asset_id>/safe-delete/`
- `GET /api/v1/admin/media/reports/`

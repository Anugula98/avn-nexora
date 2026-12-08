# Media Security Controls

1. **RBAC**: All admin endpoints require `RBACPermission` (`accounts.manage_product`).
2. **Signed Uploads**: `CLOUDINARY_API_SECRET` remains strictly server-side; `signed-upload/` returns only `api_key`, `timestamp`, `signature`, `cloud_name`, `folder`.
3. **SSRF Protection**: `validate_remote_url` enforces `https://`, blocks localhost and private/reserved IP ranges, and enforces `CLOUDINARY_ALLOWED_DOMAINS`.
4. **File & Content Validation**: Public uploads validate extensions and size limits (25MB image/doc, 100MB video); customer 3D uploads allow `.stl`, `.3mf`, `.obj`, `.step`, `.stp`, `.jpg`, `.jpeg`, `.png`, `.pdf` up to 50MB and store in `PRIVATE_STORAGE_ROOT/customer_uploads/` without execution.
5. **Safe Deletion**: `safe_delete_asset` blocks deletion if any active `ProductMedia`, `VariantMedia`, `CategoryMedia`, or `BrandMedia` mapping references the asset.
6. **Transformation Allowlist**: `MediaTransformation.clean()` validates `crop_mode`, `gravity`, `quality`, `output_format`, and `transformation_parameters`.
7. **Webhook Signature Verification**: `verify_cloudinary_webhook_signature` validates SHA-1 signatures using `CLOUDINARY_API_SECRET`.

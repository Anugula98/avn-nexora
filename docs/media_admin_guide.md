# Media Admin Guide

All 10 `media_master` models are registered in Django Unfold Admin under **Cloudinary Media Master**.
- CSV import is supported on `MediaFolder`, `MediaAsset`, `ProductMedia`, `VariantMedia`, `CategoryMedia`, `BrandMedia`, `MediaTransformation`, `MediaTag`, and `MediaAssetTag`.
- `MediaUploadHistory` is read-only in Django Admin.
- React admin/storefront components live in `frontend/src/components/media/` and `frontend/src/services/media.ts`.

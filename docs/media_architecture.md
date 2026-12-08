# Cloudinary Media Master Architecture

AVN Nexora centralizes all product images, variant colour imagery, category banners, brand logos, videos, 360-degree sequences, and private customer 3D files in the `media_master` Django app while preserving existing `catalog` and Wagtail CMS models.

## Resolution Priority

`media_master.services.resolve_variant_image(variant_id)` resolves imagery in strict fallback order:
1. Active primary `VariantMedia` (`is_primary=True, is_active=True`)
2. Active primary `ProductMedia` (`is_generic_illustration=True`)
3. Active primary `CategoryMedia` placeholder (`is_generic_illustration=True`)
4. Website placeholder in `website/placeholders/`

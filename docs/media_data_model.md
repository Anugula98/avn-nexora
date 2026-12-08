# Media Master Data Model

| # | Django Model | Database Table | Purpose |
| --- | --- | --- | --- |
| 1 | `MediaFolder` | `media_folders` | Hierarchical Cloudinary/logical folders |
| 2 | `MediaAsset` | `media_assets` | Central asset registry (image/video/raw) |
| 3 | `ProductMedia` | `product_media` | Product-to-asset role mappings (unique active primary) |
| 4 | `VariantMedia` | `variant_media` | SKU/colour-to-asset role mappings (unique active primary) |
| 5 | `CategoryMedia` | `category_media` | Category icons, cards, and banners |
| 6 | `BrandMedia` | `brand_media` | Brand logos and banners |
| 7 | `MediaTransformation` | `media_transformations` | Allowlisted Cloudinary transformation presets |
| 8 | `MediaTag` | `media_tags` | Searchable taxonomy tags |
| 9 | `MediaAssetTag` | `media_asset_tags` | Deduplicated asset-tag links |
| 10 | `MediaUploadHistory` | `media_upload_history` | Auditable upload/register/delete history |

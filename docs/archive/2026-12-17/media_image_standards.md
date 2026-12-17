> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Media Image & Transformation Standards

| Preset Code | Width x Height | Crop Mode | Use Case |
| --- | --- | --- | --- |
| `product-card` | 400 x 400 | `fill` | Storefront product grid cards |
| `product-thumbnail` | 200 x 200 | `fill` | Gallery thumbnails and cart items |
| `product-detail` | 1200 x 1200 | `limit` | Product detail main view |
| `product-zoom` | 1600 x 1600 | `limit` | High-resolution product zoom |
| `category-card` | 800 x 800 | `fill` | Category tiles |
| `category-banner` | 1920 x 600 | `fill` | Category header banners |
| `homepage-banner` | 1920 x 800 | `fill` | Homepage hero banners |
| `mobile-banner` | 1080 x 1350 | `fill` | Mobile promotional banners |
| `brand-logo` | 256 x 256 | `fit` | Brand logos (preserves aspect ratio) |
| `colour-swatch` | 80 x 80 | `fill` | Filament colour swatch previews |

Defined in `IMAGE_PRESETS` in `backend/media_master/services.py`.

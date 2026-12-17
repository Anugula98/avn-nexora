> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Media CSV import and export

`python backend/manage.py import_media_csv` (`--type`, `--file`, `--dry-run`, `--export`).

| `--type` | Template in `data/templates/` | Fills |
| --- | --- | --- |
| `media_assets` | `media_assets.csv` | `MediaAsset` |
| `product_media` | `product_media.csv` | `MediaLink` |
| `variant_media` | `variant_media.csv` | `MediaLink` |
| `category_media` | `category_media.csv` | `MediaLink` |
| `brand_media` | `brand_media.csv` | `MediaLink` |

Import `media_assets` first. An old `folder_code` column is ignored.

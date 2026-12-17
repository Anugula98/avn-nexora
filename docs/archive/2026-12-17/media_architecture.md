> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Pictures: architecture

| Model | Holds |
|---|---|
| `media_master.MediaAsset` | One picture: address, size, alt text |
| `media_master.MediaLink` | Where a picture is used: `media_type` is product, variant, category, brand or site |

`MediaLink.media_type` follows from the target that is set. Database constraints allow exactly one target and one main picture per target.

## Copies on the catalogue models

`Product.image_url`, `Product.thumbnail_url`, `Category.image_url` and `Brand.logo_url` are copies of the main picture, kept by `media_master/signals.py`. They let CSV export, search and the API read a picture without another query. An address written to one of them (CSV import, admin or API) becomes the main picture. `QuerySet.update()` sends no signals, so change pictures through `MediaLink` or `save()`.

## Not in this model

- Customer 3D files and personalised designs (`printing`): private files with their own access rules.
- Wagtail images: pictures inside CMS pages.

## Removed tables

Migration `media_master/0006` drops the tables that `MediaLink` replaced: both `ProductMedia` tables, `VariantMedia`, `CategoryMedia`, `BrandMedia`, `MediaFolder`, `MediaTag`, `MediaAssetTag`, `MediaTransformation` and `MediaUploadHistory`.

Before it drops anything, it stops if one of them holds data that is stored nowhere else: a picture that `0005` did not copy, a folder or image size that staff added, a tag, or upload history. The message counts the rows. Back up the database, check the rows, then run `migrate` again with the environment variable `DROP_OLD_MEDIA_TABLES=1` to delete them.

The previous release reads the dropped `media_assets.folder_id` column, so restart the backend and workers with the new code straight after `migrate`.

Reversing the migration recreates the tables empty. To get rows back, restore the backup.

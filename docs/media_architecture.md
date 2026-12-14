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

## Being retired

These tables are no longer used by the website or shown in the admin, or are used only by the hidden `media_master_api` endpoints. Migration `media_master/0005` copied their pictures and left every row in place. Drop them in a later release, once the live data is checked:

`catalog.ProductMedia`, `media_master.ProductMedia`, `VariantMedia`, `CategoryMedia`, `BrandMedia`, `MediaFolder`, `MediaTag`, `MediaAssetTag`, `MediaTransformation`, `MediaUploadHistory`.

Keep the `media_master_api` flag off until then: its product, variant, category and brand endpoints still write to the old tables.

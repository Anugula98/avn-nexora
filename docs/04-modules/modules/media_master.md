# Media library

`media_master` · Implemented in Django admin; its API is switched off by a flag

## Business purpose

Pictures and files with their usage, rights and checks.

## Design

A library of assets and one table that says where each is used. The main picture address is copied to the product so that older readers keep working.

## Features

- Picture library with checks of type, size and content
- Usage links for products, variants, brands, categories and site slots
- Safe delete
- CSV import

## Rules

- An asset that is in use cannot be deleted.
- A private file cannot be stored in a public folder.

### Picture sizes

| Preset | Pixels | Cut |
| --- | --- | --- |
| `product-card` | 400 × 400 | fill |
| `product-thumbnail` | 200 × 200 | fill |
| `product-detail` | 1200 × 1200 | limit |
| `product-zoom` | 1600 × 1600 | limit |
| `category-card` | 800 × 800 | fill |
| `category-banner` | 1920 × 600 | fill |
| `homepage-banner` | 1920 × 800 | fill |
| `mobile-banner` | 1080 × 1350 | fill |
| `brand-logo` | 256 × 256 | fit |
| `colour-swatch` | 80 × 80 | fill |

They are defined in `IMAGE_PRESETS` in `media_master/services.py`.

## Screens

Django admin: *Media assets*, *Media links*, and the picture section of a product.

## Permissions

`accounts.manage_product`. Every API route is also behind the flag `media_master_api`, which is off.

## Processes

[PROC-025](../../05-processes/PROCESS_CATALOG.md)

## Integrations

Cloudinary.

## Testing

Links, uploads, safe delete and the removal of the old media tables.

## Known limitations

- The API stays switched off until a page uses it (owner decision).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-040 | [`media_master.MediaAsset`](../../06-database/tables/media_master.md#db-040--media_mastermediaasset) | The picture and file library |
| DB-046 | [`media_master.MediaLink`](../../06-database/tables/media_master.md#db-046--media_mastermedialink) | Where a library picture is used: products, brands, categories and site slots |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `picture_preview` | `media_master/admin_forms.py` | — |
| `import_media_csv_text` | `media_master/csv_io.py` | — |
| `export_media_csv_text` | `media_master/csv_io.py` | — |
| `public_id_from_url` | `media_master/library.py` | — |
| `asset_for_url` | `media_master/library.py` | The library entry for an address, added if it is new. |
| `upload_picture` | `media_master/library.py` | Upload to Cloudinary and return the values for a ``MediaAsset``. |
| `main_link` | `media_master/library.py` | — |
| `mirror_main_picture` | `media_master/library.py` | Copy the main picture's address to the product, category or brand. |
| `follow_picture_field` | `media_master/library.py` | Take over an address written straight to a catalogue field (CSV import, admin or API). |
| `configure_cloudinary` | `media_master/services.py` | — |
| `validate_upload_file` | `media_master/services.py` | — |
| `validate_remote_url` | `media_master/services.py` | — |
| `refuse_public_file_in_private_folder` | `media_master/services.py` | — |
| `validate_upload_content` | `media_master/services.py` | The content must match the extension (videos and SVG are checked by name only). |
| `compute_sha256` | `media_master/services.py` | — |
| `generate_signed_upload_params` | `media_master/services.py` | — |
| `verify_cloudinary_webhook_signature` | `media_master/services.py` | — |
| `audit_new_asset` | `media_master/services.py` | — |
| `register_existing_asset` | `media_master/services.py` | — |
| `upload_asset_to_cloudinary` | `media_master/services.py` | — |
| `safe_delete_asset` | `media_master/services.py` | — |
| `build_preset_url` | `media_master/services.py` | The picture at a named size, or the original for an unknown size or another host. |
| `resolve_variant_image` | `media_master/services.py` | Resolve image with priority: variant -> product -> category. |
| `get_media_reports` | `media_master/services.py` | — |
| `link_changed` | `media_master/signals.py` | — |
| `asset_changed` | `media_master/signals.py` | — |
| `picture_field_changed` | `media_master/signals.py` | — |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-207](../../07-api/api-modules/media.md#api-207--get-apiv1adminmediaassets) | GET `/api/v1/admin/media/assets/` | Staff: `accounts.manage_product` · behind flag `media_master_api` |
| [API-208](../../07-api/api-modules/media.md#api-208--post-apiv1adminmediaassetsintasset_idsafe-delete) | POST `/api/v1/admin/media/assets/<int:asset_id>/safe-delete/` | Staff: `accounts.manage_product` · behind flag `media_master_api` |
| [API-209](../../07-api/api-modules/media.md#api-209--post-apiv1adminmediaassetsregister) | POST `/api/v1/admin/media/assets/register/` | Staff: `accounts.manage_product` · behind flag `media_master_api` |
| [API-210](../../07-api/api-modules/media.md#api-210--post-apiv1adminmediaassetssigned-upload) | POST `/api/v1/admin/media/assets/signed-upload/` | Staff: `accounts.manage_product` · behind flag `media_master_api` |
| [API-211](../../07-api/api-modules/media.md#api-211--get-apiv1adminmediareports) | GET `/api/v1/admin/media/reports/` | Staff: `accounts.manage_product` · behind flag `media_master_api` |
| [API-212](../../07-api/api-modules/media.md#api-212--post-apiv1mediacustomer-upload) | POST `/api/v1/media/customer-upload/` | Signed in · behind flag `media_master_api` |
| [API-213](../../07-api/api-modules/media.md#api-213--get-apiv1mediaresolvevariantintvariant_id) | GET `/api/v1/media/resolve/variant/<int:variant_id>/` | Public · behind flag `media_master_api` |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| media assets | Activate selected; Deactivate / Archive selected; Mark as 3D preview (not a photo); Mark as photo |
| media links | Activate selected; Deactivate / Archive selected |

### Commands

`python manage.py import_media_csv`.

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [catalog](catalog.md), [common](common.md)
- **Used by:** [catalog](catalog.md), [common](common.md), [editorial](editorial.md)
- **Tests** in `backend/media_master/tests/`: `test_media_links.py`, `test_media_master.py`, `test_old_tables_migrations.py`

<!-- generated:end -->

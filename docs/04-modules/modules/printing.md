# Custom print files and personalised products

`printing` · Implemented; a personalised order has no price and cannot be paid for online

## Business purpose

Takes 3D files, checks them, and handles personalised designs.

## Design

Files go straight to private storage with a signed address. A job on its own queue scans the file, then measures it with limits on time and memory. Personalised orders are a separate process with design revisions.

## Features

- STL, OBJ and 3MF uploads, and STEP for manual review
- Virus scan
- Size, volume and printer fit
- Print options
- Personalised products with preview and approval
- Automatic deletion of old files

## Rules

- Files may have at most 10 MB by default ([BR-R22](../../01-business/BUSINESS_RULES.md)).
- A file is deleted 30 days after upload unless a quote, order or print job needs it ([BR-R23](../../01-business/BUSINESS_RULES.md)).
- A personalised order is printed only after the customer approves the design ([BR-R24](../../01-business/BUSINESS_RULES.md)).

## Screens

Shop: `/custom-print`, `/personalised`, `/account/models`. Django admin: print options, storage settings, model files and personalised orders.

## Permissions

Owner or guest session for files. `accounts.manage_quotation` sees all files and handles previews.

## Processes

[PROC-013](../../05-processes/PROCESS_CATALOG.md), [PROC-014](../../05-processes/PROCESS_CATALOG.md), [PROC-015](../../05-processes/PROCESS_CATALOG.md)

## Integrations

Cloudinary or local private storage; ClamAV.

## Testing

Upload checks, large files, analysis, unsafe archives, options, revisions and deletion.

## Known limitations

- A personalised order has no price, payment or link to a shop order ([PROD-099](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-099)).
- Previews can be uploaded only through the API ([PROD-081](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-081)).
- The virus scanner was tested on the production server on 2026-12-26 ([PROD-023](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-023)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-115 | [`printing.PrintingStorageSettings`](../../06-database/tables/printing.md#db-115--printingprintingstoragesettings) | Upload size limit and storage periods of 3D files |
| DB-013 | [`printing.ModelFile`](../../06-database/tables/printing.md#db-013--printingmodelfile) | A customer's 3D file and the result of its check |
| DB-117 | [`printing.PrinterProfile`](../../06-database/tables/printing.md#db-117--printingprinterprofile) | Printer sizes used to check whether a model fits |
| DB-118 | [`printing.PrintMaterial`](../../06-database/tables/printing.md#db-118--printingprintmaterial) | Materials offered for custom prints |
| DB-119 | [`printing.PrintColor`](../../06-database/tables/printing.md#db-119--printingprintcolor) | Colours offered for custom prints |
| DB-120 | [`printing.PrintLayerHeight`](../../06-database/tables/printing.md#db-120--printingprintlayerheight) | Layer heights offered for custom prints |
| DB-121 | [`printing.PrintInfillOption`](../../06-database/tables/printing.md#db-121--printingprintinfilloption) | Infill percentages offered for custom prints |
| DB-122 | [`printing.PrintFinishOption`](../../06-database/tables/printing.md#db-122--printingprintfinishoption) | Finishes offered for custom prints |
| DB-123 | [`printing.PrintDeliveryOption`](../../06-database/tables/printing.md#db-123--printingprintdeliveryoption) | Delivery speeds offered for custom prints |
| DB-116 | [`printing.ModelConfiguration`](../../06-database/tables/printing.md#db-116--printingmodelconfiguration) | Print options a customer chose for a 3D file |
| DB-124 | [`printing.PersonalisedProductType`](../../06-database/tables/printing.md#db-124--printingpersonalisedproducttype) | Personalised products with their option fields |
| DB-014 | [`printing.PersonalisedOrder`](../../06-database/tables/printing.md#db-014--printingpersonalisedorder) | A personalised product that needs design approval |
| DB-015 | [`printing.PersonalisedAsset`](../../06-database/tables/printing.md#db-015--printingpersonalisedasset) | Photos, logos and previews of a personalised order |
| DB-016 | [`printing.DesignRevision`](../../06-database/tables/printing.md#db-016--printingdesignrevision) | History of previews, change requests and approval |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `check_3mf_zip_safety` | `printing/analyzer.py` | Protect against 3MF zip bombs by capping entries, expanded size, and ratio. |
| `fits_printer` | `printing/analyzer.py` | — |
| `analyze_mesh_payload` | `printing/analyzer.py` | Analyze a validated STL/3MF/OBJ payload and return structured metrics + warnings. |
| `scan_bytes_for_malware` | `printing/scanner.py` | Run ClamAV scan when enabled; always reject EICAR test signatures. |
| `get_storage_settings` | `printing/services.py` | — |
| `can_access_model_file` | `printing/services.py` | — |
| `assert_model_file_access` | `printing/services.py` | — |
| `list_model_files` | `printing/services.py` | — |
| `init_model_upload` | `printing/services.py` | Validate pre-upload metadata, create pending ModelFile, and return signed upload URL. |
| `store_direct_upload` | `printing/services.py` | Verify the signed upload token, then pass the request body on to private storage. |
| `complete_model_upload` | `printing/services.py` | Verify uploaded object in storage (size, magic bytes, SHA-256) and finalize status. |
| `get_authorized_download_url` | `printing/services.py` | — |
| `verify_signed_download` | `printing/services.py` | — |
| `claim_guest_model_files` | `printing/services.py` | Attach guest session-bound model uploads to the authenticated user on login. |
| `update_storage_settings` | `printing/services.py` | — |
| `cleanup_abandoned_uploads` | `printing/services.py` | Delete storage objects and mark expired for abandoned/expired ModelFile rows. |
| `assert_model_file_available` | `printing/services.py` | Refuse new work on a file that was deleted after the retention period. |
| `cleanup_expired_uploads` | `printing/services.py` | Delete finished uploads after the retention period, unless something still needs them. |
| `purge_old_personalised_pictures` | `printing/services.py` | Delete photos, logos and previews of personalised orders that ended before ``older_than``. |
| `mark_analysis_failure` | `printing/services.py` | — |
| `run_model_analysis` | `printing/services.py` | Run ClamAV malware scan and Trimesh analysis on an uploaded ModelFile. |
| `list_printer_profiles` | `printing/services.py` | — |
| `create_printer_profile` | `printing/services.py` | — |
| `update_printer_profile` | `printing/services.py` | — |
| `get_active_print_options` | `printing/services.py` | Return active admin-managed print options and configured printer build volumes. |
| `configure_model_file` | `printing/services.py` | Validate material compatibility, scale dimensions, and persist ModelConfiguration. |
| `get_configuration_pricing_context` | `printing/services.py` | Return modular-monolith-safe configuration & volume data for pricing. |
| `assert_personalised_order_access` | `printing/services.py` | — |
| `create_personalised_order` | `printing/services.py` | — |
| `upload_personalised_asset` | `printing/services.py` | — |
| `upload_staff_design_preview` | `printing/services.py` | — |
| `approve_personalised_design` | `printing/services.py` | — |
| `request_personalised_revision` | `printing/services.py` | — |
| `start_personalised_production` | `printing/services.py` | — |
| `get_personalised_asset_download_url` | `printing/services.py` | — |
| `get_configuration_full_snapshot` | `printing/services.py` | Return full print configuration snapshot for manufacturing PrintJob creation. |
| `get_approved_personalised_order_context` | `printing/services.py` | Return context for an approved 3F PersonalisedOrder, or raise if not approved. |
| `check_customer_file` | `printing/services.py` | Refuse malware in a file that staff will open. |
| `save_failure_photo_asset` | `printing/services.py` | Validate and privately store a manufacturing failure photo; return storage key. |
| `sign_action_token` | `printing/storage.py` | — |
| `verify_action_token` | `printing/storage.py` | — |
| `generate_upload_url` | `printing/storage.py` | Return (upload_url, upload_method). The link leads past the shop's server if it can. |
| `generate_download_url` | `printing/storage.py` | Return an expiring signed download URL for private storage. |
| `save_local_object` | `printing/storage.py` | — |
| `save_private_object` | `printing/storage.py` | Save bytes to private Cloudinary storage or local private storage. |
| `save_private_file` | `printing/storage.py` | Like save_private_object, for a file that is already on disk. |
| `read_object_head_and_stats` | `printing/storage.py` | Return (prefix_bytes, actual_size_bytes, sha256_hex) from private storage. |
| `read_local_object_bytes` | `printing/storage.py` | — |
| `read_object_bytes` | `printing/storage.py` | Read full object bytes from private Cloudinary storage or local private storage. |
| `delete_object` | `printing/storage.py` | — |
| `purge_file_rows` | `printing/storage.py` | Delete each row's stored file and then the row (PROD-095). |
| `cleanup_abandoned_model_files` | `printing/tasks.py` | Delete abandoned uploads, and finished uploads past the retention period. |
| `purge_old_personalised_pictures_task` | `printing/tasks.py` | — |
| `analyze_model_file` | `printing/tasks.py` | Scan and analyze an uploaded 3D model file in the isolated analysis queue. |
| `validate_pre_upload` | `printing/validators.py` | Validate filename extension, declared MIME type, and size before issuing upload URL. |
| `validate_file_content` | `printing/validators.py` | Validate actual uploaded size, dangerous signatures, and format magic bytes. |
| `validate_image_asset` | `printing/validators.py` | Validate uploaded photo/logo for personalised orders; return canonical MIME type. |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `purge-old-personalised-pictures` | `printing.tasks.purge_old_personalised_pictures_task` | daily at 04:35 (Indian time) |
| `cleanup-abandoned-model-files` | `printing.tasks.cleanup_abandoned_model_files` | every 3600 s |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-248](../../07-api/api-modules/printing.md#api-248--post-apiv1printingadminoptionsstroption_kind) | POST `/api/v1/printing/admin/options/<str:option_kind>/` | Staff: `accounts.manage_quotation` |
| [API-249](../../07-api/api-modules/printing.md#api-249--post-apiv1printingadminpersonalisedordersuuidorder_idpreview) | POST `/api/v1/printing/admin/personalised/orders/<uuid:order_id>/preview/` | Staff: `accounts.manage_quotation` |
| [API-250](../../07-api/api-modules/printing.md#api-250--post-apiv1printingadminpersonalisedordersuuidorder_idstart-production) | POST `/api/v1/printing/admin/personalised/orders/<uuid:order_id>/start-production/` | Staff: `accounts.manage_quotation` |
| [API-251](../../07-api/api-modules/printing.md#api-251--get-apiv1printingadminprinters) | GET `/api/v1/printing/admin/printers/` | Staff: `accounts.manage_quotation` |
| [API-252](../../07-api/api-modules/printing.md#api-252--post-apiv1printingadminprinters) | POST `/api/v1/printing/admin/printers/` | Staff: `accounts.manage_quotation` |
| [API-253](../../07-api/api-modules/printing.md#api-253--patch-apiv1printingadminprintersintprinter_id) | PATCH `/api/v1/printing/admin/printers/<int:printer_id>/` | Staff: `accounts.manage_quotation` |
| [API-254](../../07-api/api-modules/printing.md#api-254--get-apiv1printingadminsettings) | GET `/api/v1/printing/admin/settings/` | Staff: `accounts.manage_quotation` |
| [API-255](../../07-api/api-modules/printing.md#api-255--patch-apiv1printingadminsettings) | PATCH `/api/v1/printing/admin/settings/` | Staff: `accounts.manage_quotation` |
| [API-256](../../07-api/api-modules/printing.md#api-256--get-apiv1printingfiles) | GET `/api/v1/printing/files/` | Public |
| [API-257](../../07-api/api-modules/printing.md#api-257--get-apiv1printingfilesuuidfile_id) | GET `/api/v1/printing/files/<uuid:file_id>/` | Public |
| [API-258](../../07-api/api-modules/printing.md#api-258--post-apiv1printingfilesuuidfile_idcomplete) | POST `/api/v1/printing/files/<uuid:file_id>/complete/` | Public |
| [API-259](../../07-api/api-modules/printing.md#api-259--post-apiv1printingfilesuuidfile_idconfigure) | POST `/api/v1/printing/files/<uuid:file_id>/configure/` | Public |
| [API-260](../../07-api/api-modules/printing.md#api-260--put-apiv1printingfilesuuidfile_iddirect-upload) | PUT `/api/v1/printing/files/<uuid:file_id>/direct-upload/` | Public |
| [API-261](../../07-api/api-modules/printing.md#api-261--get-apiv1printingfilesuuidfile_iddownload-url) | GET `/api/v1/printing/files/<uuid:file_id>/download-url/` | Public |
| [API-262](../../07-api/api-modules/printing.md#api-262--get-apiv1printingfilesuuidfile_idsigned-download) | GET `/api/v1/printing/files/<uuid:file_id>/signed-download/` | Public |
| [API-263](../../07-api/api-modules/printing.md#api-263--post-apiv1printingfilesclaim) | POST `/api/v1/printing/files/claim/` | Signed in |
| [API-264](../../07-api/api-modules/printing.md#api-264--get-apiv1printingoptions) | GET `/api/v1/printing/options/` | Public |
| [API-265](../../07-api/api-modules/printing.md#api-265--get-apiv1printingpersonalisedassetsuuidasset_iddownload-url) | GET `/api/v1/printing/personalised/assets/<uuid:asset_id>/download-url/` | Signed in |
| [API-266](../../07-api/api-modules/printing.md#api-266--get-apiv1printingpersonalisedassetsuuidasset_iddownload) | GET `/api/v1/printing/personalised/assets/<uuid:asset_id>/download/` | Signed in |
| [API-267](../../07-api/api-modules/printing.md#api-267--get-apiv1printingpersonalisedorders) | GET `/api/v1/printing/personalised/orders/` | Signed in |
| [API-268](../../07-api/api-modules/printing.md#api-268--post-apiv1printingpersonalisedorders) | POST `/api/v1/printing/personalised/orders/` | Signed in |
| [API-269](../../07-api/api-modules/printing.md#api-269--get-apiv1printingpersonalisedordersuuidorder_id) | GET `/api/v1/printing/personalised/orders/<uuid:order_id>/` | Signed in |
| [API-270](../../07-api/api-modules/printing.md#api-270--post-apiv1printingpersonalisedordersuuidorder_idapprove) | POST `/api/v1/printing/personalised/orders/<uuid:order_id>/approve/` | Signed in |
| [API-271](../../07-api/api-modules/printing.md#api-271--post-apiv1printingpersonalisedordersuuidorder_idassets) | POST `/api/v1/printing/personalised/orders/<uuid:order_id>/assets/` | Signed in |
| [API-272](../../07-api/api-modules/printing.md#api-272--post-apiv1printingpersonalisedordersuuidorder_idrequest-revision) | POST `/api/v1/printing/personalised/orders/<uuid:order_id>/request-revision/` | Signed in |
| [API-273](../../07-api/api-modules/printing.md#api-273--get-apiv1printingpersonalisedtypes) | GET `/api/v1/printing/personalised/types/` | Public |
| [API-274](../../07-api/api-modules/printing.md#api-274--post-apiv1printinguploadsinit) | POST `/api/v1/printing/uploads/init/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| Printing storage settings | — |
| model files | — |
| printer profiles | — |
| print materials | — |
| print colors | — |
| print layer heights | — |
| print infill options | — |
| print finish options | — |
| print delivery options | — |
| model configurations | — |
| personalised product types | — |
| personalised orders | Upload staff design preview; Start production for approved orders |
| personalised assets | — |
| design revisions | — |

### Commands

`python manage.py seed_printing_options`.

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [common](common.md)
- **Used by:** [accounts](accounts.md), [cms](cms.md), [manufacturing](manufacturing.md), [pricing](pricing.md), [quotations](quotations.md), [returns](returns.md), [support](support.md)
- **Tests** in `backend/printing/tests/`: `test_large_uploads.py`, `test_personalised_products.py`, `test_printing_analysis.py`, `test_printing_config.py`, `test_printing_upload.py`, `test_upload_retention.py`

<!-- generated:end -->

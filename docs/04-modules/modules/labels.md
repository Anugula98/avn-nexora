# Labels and barcodes

`labels` · Implemented and tested on Linux behind a flag; not yet proven on real printers

## Business purpose

Barcodes for variants, versioned label layouts, label jobs and their print history, as PDF or ZPL.

## Design

A layout is validated JSON (`labels/schema.py`): text, barcode, QR, line and rectangle elements with whitelisted variables; nothing is evaluated. A job keeps a data snapshot, so a PDF or ZPL rendered later is identical. The catalogue is read through `catalog.services`. Details: [labels_api.md](../../abms/labels_api.md).

## Features

- EAN-13 (own check-digit validation) and Code 128 barcodes; in-store numbers from the `200` range
- Template versions: draft, publish, archive
- Label Studio canvas designer and print screens in the shop's staff pages
- PDF on a roll or an A4 sheet grid; ZPL at 203, 300 and 600 dpi
- Seven starter templates and five more, imported from `backend/data/import/label_templates.csv` on the *Label templates* screen (*Import CSV*); `manage.py seed_label_templates` still makes the seven
- Templates to and from CSV (`labels/imports.py`): each row is checked like the Label Studio; a changed layout becomes a new version
- *Scan barcode* in Django admin (`/admin/scan/`): a USB scanner, the camera (Chrome, Edge) or a typed SKU shows the product, its prices and its stock per godown

## Rules

- A published version never changes.
- A reprint needs a reason; every print is logged and the log cannot change.
- Missing legal declarations are shown as warnings; what a product legally needs is for the owner's adviser to confirm.

## Screens

Shop: `/admin/labels`, `/admin/labels/templates`. Django admin: *Label templates*, *Label jobs*, *Barcodes*.

## Permissions

`accounts.manage_labels` to design, publish and assign barcodes; `accounts.print_labels` to make and print jobs. Every route answers 404 while the `label_management` flag is off.

## Processes

None yet.

## Integrations

None. Printing to thermal printers goes through [labelprint](labelprint.md).

## Testing

`pytest labels`: barcodes, layout validation, versions, jobs, PDF and ZPL output, including a ZPL-injection regression test.

## Known limitations

- ZPL has not run on a real printer ([windows_pilot_checklist.md](../../abms/windows_pilot_checklist.md)).
- No image elements; rotated elements are skipped in ZPL.
- The rupee sign needs DejaVu fonts (in the Docker image); without them the PDF prints `Rs.`.

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-154 | [`labels.BarcodeCounter`](../../06-database/tables/labels.md#db-154--labelsbarcodecounter) | The next in-store barcode number per prefix |
| DB-155 | [`labels.BarcodeIdentifier`](../../06-database/tables/labels.md#db-155--labelsbarcodeidentifier) | A scannable EAN-13 or Code 128 value that identifies one variant |
| DB-156 | [`labels.LabelTemplate`](../../06-database/tables/labels.md#db-156--labelslabeltemplate) | A named label layout with its size and category |
| DB-157 | [`labels.LabelTemplateVersion`](../../06-database/tables/labels.md#db-157--labelslabeltemplateversion) | One version of a label layout: draft, published or archived |
| DB-158 | [`labels.LabelJob`](../../06-database/tables/labels.md#db-158--labelslabeljob) | A request to print labels, with the template version and declarations it used |
| DB-159 | [`labels.LabelJobItem`](../../06-database/tables/labels.md#db-159--labelslabeljobitem) | The variants and copies of a label job, with a frozen data snapshot |
| DB-160 | [`labels.LabelPrintEvent`](../../06-database/tables/labels.md#db-160--labelslabelprintevent) | Every first print and reprint of a label job, with the reason for a reprint |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `can_use_shop_label_screens` | `labels/admin_nav.py` | — |
| `can_scan` | `labels/admin_nav.py` | — |
| `ean13_check_digit` | `labels/barcodes.py` | — |
| `is_valid_ean13` | `labels/barcodes.py` | — |
| `is_valid_code128` | `labels/barcodes.py` | — |
| `instore_ean13` | `labels/barcodes.py` | — |
| `import_template_row` | `labels/imports.py` | Create or update one template from a CSV row. Returns created, updated or unchanged. |
| `export_template_row` | `labels/imports.py` | — |
| `fill` | `labels/renderer.py` | Replace ``{{name}}`` with the value; a missing value becomes empty. Nothing is evaluated. |
| `render_labels` | `labels/renderer.py` | Render every copy of every item. ``items`` is (data, copies) in print order. |
| `may_scan` | `labels/scan.py` | — |
| `find` | `labels/scan.py` | The variant a scanned code names: by barcode first, then by SKU. |
| `scan_view` | `labels/scan.py` | — |
| `variables_in` | `labels/schema.py` | — |
| `validate_layout` | `labels/schema.py` | Return the layout if it is valid, else raise ``LayoutError`` listing every problem. |
| `empty_layout` | `labels/schema.py` | — |
| `validate_sheet_config` | `labels/schema.py` | An empty sheet means one label per page (a roll). Otherwise the grid must fit the page. |
| `create_template` | `labels/services.py` | — |
| `save_draft` | `labels/services.py` | Save the layout as the template's draft (creating the next version if none is open). |
| `publish_template` | `labels/services.py` | Make the draft the live version. The previous live version is archived, never changed. |
| `published_version` | `labels/services.py` | — |
| `suggest_template_code` | `labels/services.py` | — |
| `preview` | `labels/services.py` | One label with sample data, for the designer. Nothing is saved or logged. |
| `primary_barcode` | `labels/services.py` | — |
| `assign_barcode` | `labels/services.py` | Give a variant a barcode: the given value, or the next in-store EAN-13. |
| `label_variables` | `labels/services.py` | Every name a layout may use, with its label and the sample the designer shows. |
| `search_variants` | `labels/services.py` | Variants to choose from on the print screens, each with its primary barcode ("" if none). |
| `lookup_barcode` | `labels/services.py` | Resolve a scanned value to a variant (retired codes still resolve, flagged). |
| `compliance_warnings` | `labels/services.py` | Notes for the reviewer. They never block printing: see ``MRP_REVIEW_FIELDS``. |
| `create_job` | `labels/services.py` | Make a print job from the template's published layout. Returns (job, created). |
| `print_job` | `labels/services.py` | First print of a job. Later prints are reprints and need a reason. |
| `reprint_job` | `labels/services.py` | Print the same job again, exactly as first made. A reason is required (BR-013). |
| `job_facts` | `labels/services.py` | What the print queue needs to know about a job, or None if it does not exist. |
| `job_summaries` | `labels/services.py` | Number, template code and label count of each job, for the print queue (one query). |
| `print_job_by_id` | `labels/services.py` | First print, or a reprint when the job was printed before (which needs ``reason``). |
| `ensure_starter_templates` | `labels/starters.py` | Create the missing starter templates, published. Existing ones are left alone. |
| `render_zpl` | `labels/zpl.py` | One ``^XA..^XZ`` block per item, repeated with ``^PQ`` for its copies. |
| `find_disallowed` | `labels/zpl.py` | Commands in a ZPL script that this system never generates. An empty list means safe. |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-378](../../07-api/api-modules/labels.md#api-378--post-apiv1labelsbarcodesassign) | POST `/api/v1/labels/barcodes/assign/` | Staff: `manage_labels` · behind flag `label_management` |
| [API-379](../../07-api/api-modules/labels.md#api-379--get-apiv1labelsbarcodeslookup) | GET `/api/v1/labels/barcodes/lookup/` | Staff: `print_labels` · behind flag `label_management` |
| [API-380](../../07-api/api-modules/labels.md#api-380--get-apiv1labelsjobs) | GET `/api/v1/labels/jobs/` | Staff: `print_labels` · behind flag `label_management` |
| [API-381](../../07-api/api-modules/labels.md#api-381--post-apiv1labelsjobs) | POST `/api/v1/labels/jobs/` | Staff: `print_labels` · behind flag `label_management` |
| [API-382](../../07-api/api-modules/labels.md#api-382--get-apiv1labelsjobsintpk) | GET `/api/v1/labels/jobs/<int:pk>/` | Staff: `print_labels` · behind flag `label_management` |
| [API-383](../../07-api/api-modules/labels.md#api-383--post-apiv1labelsjobsintpkprint) | POST `/api/v1/labels/jobs/<int:pk>/print/` | Staff: `print_labels` · behind flag `label_management` |
| [API-384](../../07-api/api-modules/labels.md#api-384--post-apiv1labelsjobsintpkreprint) | POST `/api/v1/labels/jobs/<int:pk>/reprint/` | Staff: `print_labels` · behind flag `label_management` |
| [API-385](../../07-api/api-modules/labels.md#api-385--get-apiv1labelstemplates) | GET `/api/v1/labels/templates/` | Staff: `print_labels to read, manage_labels to change` · behind flag `label_management` |
| [API-386](../../07-api/api-modules/labels.md#api-386--post-apiv1labelstemplates) | POST `/api/v1/labels/templates/` | Staff: `print_labels to read, manage_labels to change` · behind flag `label_management` |
| [API-387](../../07-api/api-modules/labels.md#api-387--get-apiv1labelstemplatesintpk) | GET `/api/v1/labels/templates/<int:pk>/` | Staff: `manage_labels` · behind flag `label_management` |
| [API-388](../../07-api/api-modules/labels.md#api-388--put-apiv1labelstemplatesintpkdraft) | PUT `/api/v1/labels/templates/<int:pk>/draft/` | Staff: `manage_labels` · behind flag `label_management` |
| [API-389](../../07-api/api-modules/labels.md#api-389--post-apiv1labelstemplatesintpkpreview) | POST `/api/v1/labels/templates/<int:pk>/preview/` | Staff: `manage_labels` · behind flag `label_management` |
| [API-390](../../07-api/api-modules/labels.md#api-390--post-apiv1labelstemplatesintpkpublish) | POST `/api/v1/labels/templates/<int:pk>/publish/` | Staff: `manage_labels` · behind flag `label_management` |
| [API-391](../../07-api/api-modules/labels.md#api-391--get-apiv1labelsvariables) | GET `/api/v1/labels/variables/` | Staff: `print_labels` · behind flag `label_management` |
| [API-392](../../07-api/api-modules/labels.md#api-392--get-apiv1labelsvariants) | GET `/api/v1/labels/variants/` | Staff: `print_labels` · behind flag `label_management` |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| barcode identifiers | — |
| label templates | — |
| label jobs | — |

### Commands

`python manage.py seed_label_templates`.

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [catalog](catalog.md), [common](common.md), [inventory](inventory.md)
- **Used by:** [checkout](checkout.md), [common](common.md), [labelprint](labelprint.md)
- **Tests** in `backend/labels/tests/`: `test_admin_nav.py`, `test_labels.py`, `test_scan.py`, `test_zpl.py`

<!-- generated:end -->

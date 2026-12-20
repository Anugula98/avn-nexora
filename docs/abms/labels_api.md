# Labels and barcodes API (flag `label_management`, off by default)

Base `/api/v1/labels/`. Staff only. `manage_labels` = design; `print_labels` = jobs and lookup.
Errors are `{"detail": "..."}` with 400 (rule broken), 403, 404 (flag off), 409 (already printed).

| Method | Path | Permission | Purpose |
| --- | --- | --- | --- |
| GET | `templates/` | print | List active templates with `is_published` |
| POST | `templates/` | manage | Create (size in mm, optional `sheet_config`, `layout`) |
| GET | `templates/{id}/` | manage | Template with all versions |
| PUT | `templates/{id}/draft/` | manage | Save layout as draft (becomes version N+1 if none open) |
| POST | `templates/{id}/publish/` | manage | Publish draft; the old live version is archived |
| POST | `templates/{id}/preview/` | manage | Inline PDF with sample data; nothing saved |
| POST | `barcodes/assign/` | manage | Generate an in-store EAN-13 or store a given code |
| GET | `barcodes/lookup/?value=` | print | Scanned value to variant |
| GET | `jobs/` | print | Latest 50 jobs with label counts |
| POST | `jobs/` | print | Create a job (header `Idempotency-Key` makes retries safe) |
| GET | `jobs/{id}/` | print | Job, item snapshots, warnings, print history |
| POST | `jobs/{id}/print/?output=pdf\|zpl&dpi=203\|300\|600` | print | First print; later calls get 409. ZPL is a text file for a thermal printer (`output`, not `format`: DRF reserves that name) |
| POST | `jobs/{id}/reprint/?output=&dpi=` | print | `{"reason": "..."}` required; logged with its output format |

Layout: `{"schema_version":1,"elements":[{"id","type":"text|barcode|qr|line|rect","x","y","w","h"(mm, from top-left),
"rotation":0|90|180|270, ...}]}`. Text: `text`, `font_size` 3-72, `bold`, `align`, `wrap`. Barcode/QR: `data`
(e.g. `{{barcode}}`), barcode `symbology` `ean13|code128`. Variables: see `labels/schema.py` `VARIABLES`.
The print screen also has a **Thermal print queue**: send a job to a printer (a reason is required for a job printed before), see order status, "Stuck" orders and cancel waiting ones.

Job items: `{"variant_id", "copies", "extra": {declaration fields}}`; job-level `declarations` apply to all items.

## Screens (Next.js, `frontend/src/app/admin/labels/`)

| Route | Who | What |
| --- | --- | --- |
| `/admin/labels` | print_labels | New job, recent jobs, print, reprint with reason, barcode lookup and assign |
| `/admin/labels/printers` | print_labels to view; manage_labels to change | Label printers, print agents (create with one-time enrolment code shown once, revoke with a confirm step, "Not responding" after 60 s of silence), server signing key |
| `/admin/labels/templates` | manage_labels | Template list; create from a size preset |
| `/admin/labels/templates/[id]` | manage_labels | Label Studio: canvas in mm, drag and resize, snap (off/0.5/1/2 mm), keyboard move, undo/redo, lock, duplicate, field picker, PDF preview, save draft, publish |

`frontend/src/lib/labelLayout.ts` mirrors the variable list in `backend/labels/schema.py`. If you add a
variable on the server, add it there too; the server still validates every save.

ZPL limits (reported as warnings, never silently dropped): rotated elements are skipped; text size is estimated;
A4 sheets are PDF only; the rupee sign prints as `Rs.`. Proven only against the ZPL commands, not on hardware.

# Deployment guide

How the system is put on a server, and how a release is undone. Building and releasing step by step: [build and release](BUILD_AND_RELEASE.md).

| You want to | Read |
| --- | --- |
| Create production | [Production on Render](PRODUCTION_RENDER.md), or the cheaper [production on one VPS](PRODUCTION_VPS.md) |
| Work on staging | [Staging on Render](STAGING_RENDER.md) |
| Run everything on one computer | [Development setup](DEVELOPMENT_SETUP.md) |
| Look up a setting | [Environment configuration](ENVIRONMENT_CONFIGURATION.md) |

The parts and where they run: [deployment architecture](../03-architecture/DEPLOYMENT_ARCHITECTURE.md).

## Order of a first installation

1. Database and Redis
2. Virus scanner
3. API, with migrations run once before the start
4. Worker with the scheduler, exactly one
5. Shop, built with its own address
6. Webhooks, DNS, alerts

## Rollback

1. Before deploying: take a backup (`pg_dump -Fc`) and note the current image tags.
2. Deploy. The backend container runs `migrate` on start.
3. To roll back the code only: redeploy the previous image tags.
4. If the release added migrations, redeploying the old images alone is often enough: the old code ran on the database with an extra nullable column. Reverse the migration only when the old code fails, or later and calmly: reversing **deletes what the new columns and tables hold**. To reverse: first run `python manage.py migrate <app> <previous_migration>` for each app, using the new image, because it still has the migration files. Then redeploy the previous images. F4 showed every app's latest migration can be reversed on seeded data.
5. If data was damaged: restore the pre-deploy backup into a new database, check it with `restore_drill.py`, then switch `DATABASE_URL`.

Measured on a developer PC on 2026-12-14: 17 seconds in total ([report](../a4_evidence/rollback_rehearsal.json)). On the Oracle server, 2026-12-29: 1 minute 7 seconds with the *Rollback* workflow, without a changed database ([PROD-010](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-010)).

## Uploaded files and Cloudinary

Checked in session A3 (2026-12-14) with a stand-in for Cloudinary. No live account has been used.

### Where each kind of file goes

| File | Public? | With Cloudinary | Without Cloudinary | How it is opened |
| --- | --- | --- | --- | --- |
| Product, category, brand and website pictures (including editorial and CMS pictures from the picture library) | Yes | `<prefix>/products/…`, `categories`, `brands`, `library`, `website` (type `upload`) | Product pictures: `MEDIA_ROOT`. Others need Cloudinary or a typed address | Public address |
| Product datasheets and manuals (PDF) | Yes | `<prefix>/docs/…` (raw, type `upload`) | Needs Cloudinary or a typed address | Public address |
| Customer 3D models | No | `<prefix>/private/printing/…` (raw, type `private`) | `PRIVATE_STORAGE_ROOT` | Signed link, 5 minutes by default (`PrintingStorageSettings`) |
| Personalised-order photos and design previews | No | `<prefix>/private/printing/personalised/…` | `PRIVATE_STORAGE_ROOT` | Signed link with Cloudinary. From disk: no expiring link, but login and ownership are checked on every request |
| Support attachments | No | `<prefix>/private/support/…` | `PRIVATE_STORAGE_ROOT/support` | Login, permission and a 5-minute link |
| Return photos | No | `<prefix>/private/returns/…` | `PRIVATE_STORAGE_ROOT/returns` | Login, permission and a 5-minute link |
| Workshop failure and inspection photos | No | `<prefix>/private/manufacturing/…` | `PRIVATE_STORAGE_ROOT` | No download screen exists |
| Invoices and credit notes (PDF) | No | Never sent | `PRIVATE_STORAGE_ROOT/invoices` | Invoices: login, ownership and a 5-minute link |
| Uploads through the hidden `media_master` API | By type | Public pictures; a private folder refuses public files | Customer files: `PRIVATE_STORAGE_ROOT/customer_uploads` | API is off |

`<prefix>` is `CLOUDINARY_FOLDER_PREFIX`. Give staging and production different prefixes (or accounts).
Only `common/media_service.py` and `media_master/services.py` publish files, and only
`printing/storage.py` stores private ones. `common/tests/test_private_files.py` fails if a private
file gets a public address or if a new module starts uploading.

Files saved before A3 stay where they are and still open: invoices in `MEDIA_ROOT/private_invoices`,
attachments in `MEDIA_ROOT/private_support`. Never let a web server serve `MEDIA_ROOT` directly while
those folders exist. Django serves `/media/` only with `DEBUG=True`.

### Setup

1. Create the Cloudinary account and a key for this environment only.
2. Set `CLOUDINARY_URL` (or `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY` and
   `CLOUDINARY_API_SECRET`) on the API **and the worker**, as secrets on the host. Never use a
   `NEXT_PUBLIC_` variable for them. Set `CLOUDINARY_FOLDER_PREFIX`.
3. Run `python manage.py check --deploy`. `avn.E002` means the three values are only partly set, or
   `CLOUDINARY_URL` cannot be read, and stops the start. If `CLOUDINARY_URL` is set, private files use
   it and ignore the three values. `avn.W002` means no Cloudinary: files stay on this server's disk. With a
   persistent, backed-up volume instead, set `ALLOW_LOCAL_FILE_STORAGE=True` to silence it.
   `avn.E003` means the courier login or pickup location is missing (see [INTEGRATION_ARCHITECTURE.md](../03-architecture/INTEGRATION_ARCHITECTURE.md)).
   `avn.E004` means the mail server or the shop address for email links is missing. Every code is
   explained in [PRODUCTION_RENDER.md](PRODUCTION_RENDER.md#4-first-deploy).
4. Compare the account's limits for raw files with the 3D upload limit
   (`PrintingStorageSettings.max_file_size_mb`, 10 MB by default) and lower ours if needed. A file
   the account refuses for its size is reported to the customer as a storage problem.
5. Upload one product picture, one 3D model and one support attachment, then redeploy and open them
   again (launch gate [PROD-005](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-005)).

### Checks before a file is stored

- Public pictures: the content must be a real JPEG, PNG, WebP or AVIF, up to 10 MB (5 MB through the
  product API). Datasheets and manuals: a real PDF, up to 10 MB.
- Private files: extension, size and content signature. 3D models, customer photos, return photos and
  support attachments also pass the malware scan when ClamAV is on.

### When Cloudinary does not answer

| Situation | What happens |
| --- | --- |
| Pictures do not load in the shop | An icon or a named placeholder replaces them. Browsing, cart, checkout and payment do not use Cloudinary |
| A customer uploads or opens a private file | 503 with "try again in a few minutes". Nothing is half saved; a 3D upload can be repeated |
| A 3D model is waiting for its check | The task tries again 5 times over about half an hour, then marks the check as failed |
| Staff upload a picture | The form shows the error and keeps the old picture |
| Invoices | Not affected. If the PDF is gone (some hosts wipe the disk at each deploy), it is rebuilt from the stored invoice record. Credit-note PDFs are not rebuilt; the record stays |

Every call has a 30-second limit, so a hanging service cannot block a worker.

### Repair stored addresses

`python manage.py repair_cloudinary_urls --dry-run` shows wrong Cloudinary addresses in the database. Without `--dry-run` it corrects them.

## Known deployment risks

| ID | Finding | Severity | Status |
| --- | --- | --- | --- |
| D-F4-11 | In compose, `analysis_worker` reads uploaded files with `printing.storage.read_object_bytes`. With Cloudinary it needs the internet, but it is only on the `internal: true` network. With local storage it needs `private_storage`, but no volume is shared with the backend. **Custom-print analysis cannot work in either mode.** Found by reading the code, not by running it. | High | Fixed in the files 2026-12-21 (shared read-only volume), not run yet: [PROD-012](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-012). Only compose: on Render one worker does both jobs and reads the files from Cloudinary |
| D-F4-12 | The compose `backend` has no volume for `media/` or `private_storage/`. Uploads are lost whenever the container is recreated, unless Cloudinary is configured. | Medium | Fixed in the files 2026-12-21 (named volumes), not run yet. [PROD-012](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-012) |
| D-F4-13 | Production gunicorn runs 3 single-threaded workers with a 300 s timeout, so three slow requests block the site. Carried over from F3. | Medium | `render.production.yaml` uses 3 processes with 4 threads each and 60 s (2026-12-15). Load test open. [PROD-013](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-013) |
| D-F4-14 | `migrate` runs on every backend container start, so several replicas would race. | Low | Solved on Render: migrations run once, before each deploy. Compose: a one-shot `migrate` service, 2026-12-21, not run yet ([PROD-086](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-086)) |
| D-F4-15 | The backend image kept `build-essential` (a compiler) and installs from version ranges, with no lock file. | Low | Compiler removed in A5. Lock file added 2026-12-21: `backend/requirements.lock` |
| D-F4-16 | Staging Prometheus ran the image's default config: it scraped nothing and loaded no alerts. | Medium | Fixed (config file added; checked with `promtool` only) |

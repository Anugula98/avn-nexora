> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Cloudinary Configuration

Setup steps, folders and failure behaviour: [`DEPLOYMENT.md`](DEPLOYMENT.md), "Uploaded files and Cloudinary".

Environment variables read in `backend/config/settings/base.py`:
- `CLOUDINARY_URL` (alternative to the three variables below: `cloudinary://<key>:<secret>@<cloud_name>`)
- `CLOUDINARY_CLOUD_NAME`
- `CLOUDINARY_API_KEY`
- `CLOUDINARY_API_SECRET` (server-side only; never exposed to React, public APIs, logs, or CSVs)
- `CLOUDINARY_FOLDER_PREFIX` (default: `avn-nexora`)
- `CLOUDINARY_ALLOWED_DOMAINS` (default: `res.cloudinary.com`)

Signed uploads use `cloudinary.utils.api_sign_request` via `POST /api/v1/admin/media/assets/signed-upload/`.

## Repairing stored URLs (checked in F4)

`python manage.py repair_cloudinary_urls [--dry-run] [--verbose] [--batch-size N]` fixes invalid
Cloudinary URLs stored in database records (`--dry-run` previews without writing). It is covered
by `common/tests/test_repair_command.py`. Whether a Cloudinary account is configured, and what
happens without one (local disk), is tracked in [`INTEGRATIONS.md`](INTEGRATIONS.md); this
replaces the archived Cloudinary audit and quick-reference documents.

# Cloudinary Configuration

Environment variables read in `backend/config/settings/base.py`:
- `CLOUDINARY_CLOUD_NAME`
- `CLOUDINARY_API_KEY`
- `CLOUDINARY_API_SECRET` (server-side only; never exposed to React, public APIs, logs, or CSVs)
- `CLOUDINARY_FOLDER_PREFIX` (default: `avn-nexora`)
- `CLOUDINARY_ALLOWED_DOMAINS` (default: `res.cloudinary.com`)

Signed uploads use `cloudinary.utils.api_sign_request` via `POST /api/v1/admin/media/assets/signed-upload/`.

> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Media Master Testing Guide

Automated tests live in `backend/media_master/tests/` (`test_old_tables_migrations.py` covers the removal of the old tables) and mock external Cloudinary calls (`cloudinary.utils.api_sign_request`, `cloudinary.uploader.upload`, `cloudinary.uploader.destroy`).

```powershell
pytest media_master/tests/ catalog/tests/test_catalog.py -v
```

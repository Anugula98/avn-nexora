# Media Master Testing Guide

Automated tests live in `backend/media_master/tests/test_media_master.py` and mock external Cloudinary calls (`cloudinary.utils.api_sign_request`, `cloudinary.uploader.upload`, `cloudinary.uploader.destroy`).

```powershell
pytest media_master/tests/ catalog/tests/test_catalog.py -v
```

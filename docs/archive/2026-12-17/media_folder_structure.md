> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Media Folder Structure

Folder names used in Cloudinary. They are a convention, not a table:

- `avn-nexora/products/` (`3d-printers/`, `3d-scanners/`, `filaments/`, `resins/`, `accessories/`, `spare-parts/`, `3d-printed-products/`, `services/`)
- `avn-nexora/categories/` (`icons/`, `banners/`)
- `avn-nexora/brands/` (`logos/`)
- `avn-nexora/marketing/` (`homepage/`, `campaigns/`, `social-media/`)
- `avn-nexora/videos/` (`product-demos/`, `printing-process/`, `360-previews/`)
- `avn-nexora/website/` (`branding/`, `placeholders/`)
- `avn-nexora/customer-uploads/private/` (private customer 3D models/reference photos)

Uploads from Django admin go to `avn-nexora/products/`, `avn-nexora/categories/` or `avn-nexora/library/`. See `media_admin_guide.md`.

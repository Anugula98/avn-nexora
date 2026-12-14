# Media Folder Structure

Seeded by migration `0002_seed_folders_and_transformations`:

- `avn-nexora/products/` (`3d-printers/`, `3d-scanners/`, `filaments/`, `resins/`, `accessories/`, `spare-parts/`, `3d-printed-products/`, `services/`)
- `avn-nexora/categories/` (`icons/`, `banners/`)
- `avn-nexora/brands/` (`logos/`)
- `avn-nexora/marketing/` (`homepage/`, `campaigns/`, `social-media/`)
- `avn-nexora/videos/` (`product-demos/`, `printing-process/`, `360-previews/`)
- `avn-nexora/website/` (`branding/`, `placeholders/`)
- `avn-nexora/customer-uploads/private/` (private customer 3D models/reference photos)

## Pictures the storefront expects by name

- `avn-nexora/categories/<slug>.png`: `3d-printers`, `3d-scanners`, `filaments`, `resins`, `accessories`, `spare-parts`, `3d-printing-services`
- `avn-nexora/CMS/og-share.png`: 1200 x 630 link preview

After adding or replacing one, raise `IMAGE_VERSION` in `frontend/src/lib/site.ts` and redeploy. The CDN otherwise keeps
serving its earlier answer, including "not found".

> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# GST Tax REST APIs

- `GET /api/v1/tax/jurisdictions/`: Lists active Indian states & UTs.
- `POST /api/v1/tax/validate-gstin/`: Validates 15-char GSTIN format, check digit, and state code (distinguishing format validation from live GSTN verification).
- `POST /api/v1/tax/estimate/`: Computes inclusive/exclusive GST breakdown for cart, checkout, or SKU.
- `GET /api/v1/tax/products/<slug>/?sku=<sku>`: Resolves effective tax classification.
- `GET/POST /api/v1/admin/tax/...` (`accounts.manage_product`): CRUD, verification (`/api/v1/admin/tax/verify/<kind>/<obj_id>/`), and reports (`/api/v1/admin/tax/reports/?type=sales_summary|missing`).

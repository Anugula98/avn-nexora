# Admin Guide — AVN Nexora

- **Access & MFA:** Staff roles (`Super Admin`, `Finance`, `Order Manager`, `Quotation Manager`, `Support Agent`) must enroll TOTP MFA via `/api/v1/auth/mfa/setup/` and `/api/v1/auth/mfa/enable/` before logging in.
- **Catalog & Inventory:** Manage brands, categories, products, variants, CSV imports (`/api/v1/admin/catalog/`), and warehouse stock (`/api/v1/admin/inventory/`).
- **Orders, Finance & Returns:** Every order has a sales channel (`website` today), shown in the order list with a filter. Update the seller (Checkout → Sellers: legal name, GSTIN, PAN, address, state, bank details; Finance may edit it, every change is audited, issued invoices keep the old details) and `ReturnPolicySettings` before launch (requires professional tax/legal review). Process refunds, reconciliation mismatches, and GST summaries under `/api/v1/admin/payments/` and `/api/v1/admin/invoices/`.
- **Custom Printing & Manufacturing:** Configure `PrinterProfile`, print options, and publish `PricingConfigVersion` (`/api/v1/pricing/admin/versions/`). Enter `Bambu Lab H2D` specs and register `Spool`s at `/admin/manufacturing`.
- **B2B, Support & CMS:** Verify B2B organisations, enable `credit_terms_enabled` only when approved, manage support SLAs/canned replies/assignment rules (`/api/v1/support/admin/`), and publish CMS/legal pages (`/api/v1/cms/admin/`).

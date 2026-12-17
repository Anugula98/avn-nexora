> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Functional Requirements Document (FRD) — AVN Nexora

## Modules Implemented
1. **Accounts & RBAC (`accounts`, `audit`, `common`):** Email login, email verification, TOTP MFA (mandatory for `Super Admin`, `Finance`, `Order Manager`, `Quotation Manager`, `Support Agent`), 11 RBAC roles, append-only `AuditLog`, Redis-cached `FeatureFlag`s.
2. **Catalog, Inventory & Cart (`catalog`, `inventory`, `cart`):** Decimal INR pricing with GST/HSN, full-text search, product comparison, row-locked stock reservations with expiry release, CSV bulk import/export.
3. **Checkout, Payments, Shipping, Invoices & Returns (`checkout`, `payments`, `shipping`, `invoices`, `promotions`, `returns`, `notifications`):** CGST/SGST vs IGST split, Razorpay signature + idempotent webhook verification, Delhivery and Shiprocket integration (chosen by feature flag, Delhivery first) with flat-rate fallback, sequential FY GST PDF invoices & credit notes, return inspection + refunds + serial warranty claims.
4. **Custom Printing, Pricing & Quotations (`printing`, `pricing`, `quotations`):** Magic-byte/3MF zip-bomb validated uploads, isolated Trimesh + ClamAV analysis worker, React Three Fiber 3D viewer, versioned Decimal pricing engine, manual quotation & personalised design review workflows.
5. **Manufacturing (`manufacturing`):** Printer registry (Bambu Lab H2D seeded without assumed specs), spool consumption, PrintJob scheduling, operator workflow, QC & packing checklists, margin reporting, KPI dashboard.
6. **B2B & Support (`b2b`, `support`):** GSTIN format validation, bulk/negotiated pricing, RFQs with attachments & negotiation threads, PO approval limits & Order conversion, enterprise enquiries, support tickets with bidirectional email & SLAs, repair/maintenance service requests, knowledge base.
7. **CMS & SEO (`cms`):** Banners, navigation, landing & legal pages (marked requiring professional review), blog, redirects, dynamic sitemap, real-only JSON-LD structured data.

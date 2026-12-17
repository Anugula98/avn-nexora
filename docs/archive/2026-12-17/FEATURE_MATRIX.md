> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# AVN Nexora Feature Matrix

| Capability | Phase | Status | Feature Flag |
| --- | --- | --- | --- |
| Email Auth, Verification, Password Reset | 0 | Active | - |
| TOTP MFA | 0 | Active; required for superusers and staff with money or customer data | `mfa_required` |
| 11-Role RBAC & Default-Deny | 0 | Active | - |
| Append-Only AuditLog | 0 | Active | - |
| 6-Type Catalog, Variants (INR Decimal, GST, HSN), Bundles, Compatibility | 1 | Active | - |
| PostgreSQL FTS + GIN + Filters + Bounded Queries | 1 | Active | - |
| Atomic Stock Reservations (`select_for_update`), Expiry Celery Task, Alerts | 1 | Active | - |
| Guest Cart Merge on Login & Wishlist | 1 | Active | - |
| Product Comparison (2–4 same type) | 1 | Active | - |
| Bulk CSV Import/Export & Media Upload (Cloudinary + Pillow) | 1 | Active | - |
| Courier: Delhivery | 2 | Active (used first) | `courier_delhivery` |
| Courier: Shiprocket | 2 | Built, off | `courier_shiprocket` |
| Slicer Auto-Quote | Future | Disabled | `slicer_auto_quote` |
| Image-to-3D | Future | Disabled | `image_to_3d` |
| Digital Marketplace | Future | Disabled | `digital_marketplace` |
| Multi-Vendor | Future | Disabled | `multi_vendor` |

# Test cases

Each test case is an automated test file, a browser journey or a script in the repository. Paths without a folder in front are under `backend/`. Results of past runs are in the [test run history](TEST_RUN_HISTORY.md).

| ID | What is checked | Kind | Functions | Files |
| --- | --- | --- | --- | --- |
| TC-001 | Sign up, confirm the email address, sign in, change the password | Backend | FR-001, FR-002, FR-003 | `accounts/tests/test_accounts.py` |
| TC-002 | Ask for the confirmation email again; limits and equal answers | Backend, browser | FR-001 | `accounts/tests/test_resend_verification.py`, `frontend/e2e/resend_verification.spec.ts` |
| TC-003 | Two-step login for staff at the admin and website editor logins; a code works once | Backend | FR-002 | `accounts/tests/test_two_step_staff.py`, `accounts/tests/test_totp_single_use.py` |
| TC-004 | Login refuses requests without a CSRF token | Backend | FR-002 | `accounts/tests/test_login_csrf.py` |
| TC-005 | Saved addresses with one default | Backend, unit | FR-004 | `accounts/tests/test_saved_addresses.py`, `frontend/src/__tests__/saved_addresses.test.tsx` |
| TC-006 | Every API route: visitor, customer, every staff role and four kinds of stranger | Backend | FR-005 | `common/tests/test_permission_matrix.py`, `common/tests/test_access_by_role.py` |
| TC-007 | Audit entries cannot be changed | Backend | FR-006 | `audit/tests/test_audit.py` |
| TC-008 | Product listing, search, filters and product page | Backend, unit, browser | FR-007, FR-008 | `catalog/tests/test_catalog.py`, `frontend/src/__tests__/catalog_listing.test.tsx`, `frontend/e2e/shop.spec.ts` |
| TC-009 | Specifications and compatibility with verification | Backend | FR-009 | `catalog/tests/test_dynamic_attributes.py`, `catalog/tests/test_compatibility.py` |
| TC-010 | Catalogue import keeps existing data | Backend | FR-010 | `catalog/tests/test_catalogue_import_keeps_data.py` |
| TC-011 | Pictures: upload, links, safe delete, 3D model address | Backend | FR-010 | `media_master/tests/test_media_links.py`, `media_master/tests/test_media_master.py`, `catalog/tests/test_model_3d_url.py` |
| TC-012 | Cart, wishlist and merging at sign-in | Backend, unit | FR-011 | `cart/tests/test_cart.py`, `frontend/src/__tests__/cart.test.tsx`, `frontend/src/__tests__/wishlist.test.tsx` |
| TC-013 | Stock holds; 50 buyers for the last unit; every path that changes stock | Backend | FR-012, FR-053 | `inventory/tests/test_inventory.py`, `inventory/tests/test_stock_paths.py` |
| TC-014 | Comparison of stock with the ledger; recount; unsellable bins | Backend | FR-055 | `inventory/tests/test_stock_reconciliation.py`, `inventory/tests/test_stock_recount.py`, `inventory/tests/test_unsellable_bins.py` |
| TC-015 | Warehouses, transfers, suppliers and goods receipt service | Backend | FR-053, FR-054, FR-056 | `inventory/tests/test_wms_procurement.py` |
| TC-016 | Checkout totals, GST split, coupon, changed price, repeated confirmation | Backend, unit, browser | FR-013 | `checkout/tests/test_checkout.py`, `frontend/src/__tests__/checkout.test.tsx`, `frontend/e2e/checkout.spec.ts` |
| TC-017 | Seller details, and selling without GST | Backend | FR-014 | `checkout/tests/test_seller.py`, `checkout/tests/test_seller_without_gst.py` |
| TC-018 | Coupon limits, dates and discount split | Backend | FR-017 | `promotions/tests/test_promotions.py`, `checkout/tests/test_weight_and_exclusions.py` |
| TC-019 | Tax classification, GSTIN check and estimate | Backend | FR-015 | `tax/tests/test_tax_system.py` |
| TC-020 | Price lists, quantity prices and print price formula | Backend | FR-016, FR-034 | `pricing/tests/test_pricing_master.py`, `pricing/tests/test_pricing_engine.py` |
| TC-021 | Payment success, failure, retry and repeated webhooks | Backend, browser | FR-018, FR-019, FR-020, FR-021 | `payments/tests/test_payments.py`, `payments/tests/test_webhook_idempotency.py`, `frontend/e2e/journeys/purchase.spec.ts` |
| TC-022 | Who may start a payment | Backend | FR-018 | `payments/tests/test_initiate_access.py` |
| TC-023 | Refund once, refund status, refund after cancelling | Backend | FR-021, FR-023, FR-025 | `payments/tests/test_refund_idempotency.py`, `payments/tests/test_refund_status.py`, `payments/tests/test_cancel_refund.py` |
| TC-024 | Razorpay requests and signatures against a stand-in; opt-in test against Razorpay test mode | Backend | FR-018 | `integrations/tests/test_razorpay_contract.py`, `integrations/tests/test_razorpay_sandbox.py` |
| TC-025 | Order steps, guest access, cancellation, staff actions | Backend, unit, browser | FR-022, FR-023 | `orders/tests/test_orders.py`, `orders/tests/test_staff_admin.py`, `frontend/src/__tests__/orders.test.tsx`, `frontend/e2e/journeys/orders.spec.ts` |
| TC-026 | Invoices without number gaps, GST split, downloads, no changes | Backend | FR-024, FR-025 | `invoices/tests/test_invoices.py` |
| TC-027 | Accounting export files and columns | Backend | FR-026 | `accounting/tests/test_accounting_export.py` |
| TC-028 | Delhivery and Shiprocket requests against stand-ins | Backend | FR-027 | `shipping/tests/test_delhivery.py`, `shipping/tests/test_shiprocket.py`, `integrations/tests/test_provider_selection.py` |
| TC-029 | Delivery areas and tracking | Backend | FR-022, FR-028, FR-029 | `shipping/tests/test_delivery_areas.py`, `shipping/tests/test_shipping.py` |
| TC-030 | Returns, inspection, refund, failed provider | Backend | FR-030, FR-031 | `returns/tests/test_returns.py`, `returns/tests/test_refund_provider_error.py` |
| TC-031 | Warranty registration, claim and its shipping charge | Backend, unit | FR-032 | `returns/tests/test_warranty_shipping.py`, `frontend/src/__tests__/warranty_text.test.ts` |
| TC-032 | Upload checks, large files, virus result and analysis | Backend, unit, browser | FR-033 | `printing/tests/test_printing_upload.py`, `printing/tests/test_large_uploads.py`, `printing/tests/test_printing_analysis.py`, `frontend/src/__tests__/upload_errors.test.tsx`, `frontend/e2e/journeys/custom-print.spec.ts` |
| TC-033 | Print options and deletion of old files | Backend | FR-034, FR-037 | `printing/tests/test_printing_config.py`, `printing/tests/test_upload_retention.py` |
| TC-034 | Personalised order: upload, preview, revision, approval | Backend, browser | FR-038 | `printing/tests/test_personalised_products.py`, `frontend/e2e/journeys/personalised.spec.ts` |
| TC-035 | Quote from request to paid order, and expiry | Backend, unit | FR-035, FR-036 | `quotations/tests/test_quotations_workflow.py`, `frontend/src/__tests__/quote_page.test.tsx` |
| TC-036 | Print jobs, printers, spools and operator steps | Backend | FR-039 | `manufacturing/tests/test_manufacturing_jobs.py`, `manufacturing/tests/test_manufacturing_registry.py`, `manufacturing/tests/test_operator_workflow.py` |
| TC-037 | Quality check, reprint, cost, cancelled order | Backend | FR-040, FR-041 | `manufacturing/tests/test_qc_costing_dashboard.py`, `manufacturing/tests/test_order_cancelled.py` |
| TC-038 | Company registration, prices and access | Backend, unit | FR-042, FR-043 | `b2b/tests/test_b2b_accounts_pricing.py`, `frontend/src/__tests__/b2b_portal.test.tsx` |
| TC-039 | Company requests, purchase orders, approval and conversion | Backend, browser | FR-044, FR-045 | `b2b/tests/test_b2b_rfq_po.py`, `frontend/e2e/journeys/b2b.spec.ts` |
| TC-040 | Tickets, deadlines, inbound email | Backend, unit, browser | FR-046, FR-047 | `support/tests/test_support_desk.py`, `support/tests/test_inbound_secret_setting.py`, `frontend/src/__tests__/support_page.test.tsx`, `frontend/e2e/journeys/support.spec.ts` |
| TC-041 | Service requests, help articles and reports | Backend | FR-048, FR-049 | `support/tests/test_service_requests_kb_reports.py` |
| TC-042 | Order emails are sent once, also after an outage | Backend | FR-052 | `notifications/tests/test_order_emails.py`, `notifications/tests/test_email_outbox.py` |
| TC-043 | Legal pages, drafts, redirects and structured data | Backend | FR-050, FR-051 | `cms/tests/test_cms_seo_legal.py`, `cms/tests/test_policy_page_drafts.py` |
| TC-044 | Home page and editorial pages from Wagtail | Backend, browser | FR-050 | `editorial/tests/test_storefront.py`, `editorial/tests/test_wagtail_cms.py`, `editorial/tests/test_home_3d.py`, `frontend/e2e/storefront.spec.ts` |
| TC-045 | Feature flags hide routes | Backend | FR-057 | `common/tests/test_f1_scope_flags.py` |
| TC-046 | Database rules: money limits, foreign keys, refund race | Backend | Quality requirements | `common/tests/test_f1_schema_integrity.py` |
| TC-047 | Outages of database, Redis, payment and mail; queue and metrics | Backend | FR-058 | `common/tests/test_outages.py`, `common/tests/test_observability_phase6d.py` |
| TC-048 | Every scheduled job exists and is scheduled | Backend | FR-020, FR-055 | `common/tests/test_beat_schedule.py` |
| TC-049 | Start-up checks refuse unsafe production settings | Backend | Quality requirements | `common/tests/test_hosting_settings.py`, `common/tests/test_mail_settings.py`, `common/tests/test_media_service.py` |
| TC-050 | Private files never get a public address | Backend | Quality requirements | `common/tests/test_private_files.py` |
| TC-051 | Visitor address and request limits | Backend, unit | Quality requirements | `common/tests/test_client_ip.py`, `frontend/src/__tests__/proxy_client_ip.test.ts` |
| TC-052 | Accessibility rules (axe) on 25 pages in light and dark | Browser | Quality requirements | `frontend/e2e/a11y.spec.ts` |
| TC-053 | Page speed and Lighthouse scores | Browser | Quality requirements | `frontend/scripts/lighthouse.mjs` |
| TC-054 | Bounded number of queries and slow providers | Backend | Quality requirements | `common/tests/test_performance_reliability_phase6c.py` |
| TC-055 | API answers match the published schema | Backend | Quality requirements | `common/tests/test_response_contract.py`, `common/tests/test_openapi_schema_portable.py` |
| TC-056 | Staff pages refuse customers and visitors | Unit | FR-005 | `frontend/src/__tests__/staff_access.test.tsx` |
| TC-057 | Backup, restore and comparison | Script | Quality requirements | `scripts/ops/restore_drill.py` |
| TC-058 | Deploy a release with a migration and roll back | Script | Quality requirements | `scripts/ops/rollback_rehearsal.py` |
| TC-059 | Load with many users | Script | Quality requirements | `scripts/load/locustfile.py` |
| TC-060 | Secrets and card data in logs and database | Script | Quality requirements | `scripts/ops/secret_scan.py` |
| TC-061 | Business events are saved with the change and processed | Backend | FR-061 | `events/tests/test_events.py` |
| TC-062 | Security headers of the shop and browser security journey | Unit, browser | Quality requirements | `frontend/src/__tests__/next-config-headers.test.ts`, `frontend/e2e/security.spec.ts` |

## Manual test cases

These are **not done yet**. They need production, a device or a person.

| ID | Steps | Expected | Launch item |
| --- | --- | --- | --- |
| TC-101 | Buy one product with a real card or UPI | Order paid, invoice, email, payment captured at Razorpay | [PROD-001](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-001) |
| TC-102 | Return it and refund it | Money back, credit note, stock back | [PROD-002](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-002) |
| TC-103 | Ship it to the owner with Delhivery | Real tracking number; the order becomes delivered by itself | [PROD-003](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-003) |
| TC-104 | Send the EICAR text to the production virus scanner | It is found; a harmless text is not | [PROD-023](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-023) |
| TC-105 | Upload a picture and a 3D file, deploy again, open both | Both open | [PROD-005](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-005) |
| TC-106 | Buy something with only the keyboard, then with a screen reader | Every step works | [PROD-014](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-014) |
| TC-107 | Restore a production backup to a new database | Counts match; login and invoice work | [PROD-008](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-008) |
| TC-108 | Stop the worker, the database and Redis on staging | The right alert reaches a person | [PROD-009](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-009) |
| TC-109 | Sign in with Safari and Firefox on production | The session stays | [PROD-031](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-031) |

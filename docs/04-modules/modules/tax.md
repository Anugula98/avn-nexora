# GST and tax

`tax` · Partially implemented: checkout uses the rate on the variant, not this module's mappings

## Business purpose

GST rates, HSN and SAC codes and the tax classification of products.

## Design

Master data for GST with dates and a verification status, plus a service that resolves the tax of a product. Checkout itself uses `checkout/tax.py` with the rate stored on the variant.

## Features

- GST rates
- HSN and SAC codes
- Product and variant classification
- States
- GSTIN check
- Tax reports
- CSV import

## Rules

- Only verified records count.
- A GSTIN is checked for its format, state code and check digit, not against a government service.

### How the tax of an item is found

Only verified records count. The first hit wins: mapping of the variant, mapping of the product, rate stored on the variant. Otherwise the result is *unresolved*.

Amounts are rounded half up to 0.01 INR. From a price with GST: taxable = gross × 100 / (100 + rate). Same state: CGST and SGST; union territory: CGST and UTGST; other state: IGST.

## Screens

Django admin: *GST, HSN & Tax*.

## Permissions

`accounts.manage_product`.

## Processes

[PROC-027](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None.

## Testing

Classification, GSTIN check, estimates and imports.

## Known limitations

- The mappings are not used by checkout or invoices ([PROD-093](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-093)).
- No accountant has reviewed the data ([PROD-006](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-006)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-063 | [`tax.TaxCategory`](../../06-database/tables/tax.md#db-063--taxtaxcategory) | Tax treatment groups, such as taxable or exempt |
| DB-064 | [`tax.TaxRate`](../../06-database/tables/tax.md#db-064--taxtaxrate) | GST rates with their CGST, SGST, IGST split and dates |
| DB-065 | [`tax.HSNCode`](../../06-database/tables/tax.md#db-065--taxhsncode) | Goods classification codes |
| DB-066 | [`tax.SACCode`](../../06-database/tables/tax.md#db-066--taxsaccode) | Service classification codes |
| DB-052 | [`tax.ProductTaxMapping`](../../06-database/tables/tax.md#db-052--taxproducttaxmapping) | A product's tax classification |
| DB-054 | [`tax.VariantTaxMapping`](../../06-database/tables/tax.md#db-054--taxvarianttaxmapping) | A variant's tax classification, when it differs from the product |
| DB-067 | [`tax.TaxJurisdiction`](../../06-database/tables/tax.md#db-067--taxtaxjurisdiction) | Indian states and union territories with GST codes |
| DB-068 | [`tax.TaxRule`](../../06-database/tables/tax.md#db-068--taxtaxrule) | Conditional tax treatment rules |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `round_paisa` | `tax/services.py` | — |
| `get_tax_cache_version` | `tax/services.py` | — |
| `invalidate_tax_cache` | `tax/services.py` | — |
| `validate_gstin_format` | `tax/services.py` | Validate 15-char Indian GSTIN format + checksum + state code (not live GSTN check). |
| `resolve_tax_for_item` | `tax/services.py` | Resolve verified tax classification: Variant -> Product -> Legacy -> Unresolved. |
| `resolve_jurisdiction` | `tax/services.py` | — |
| `calculate_gst_breakdown` | `tax/services.py` | Compute Decimal-exact GST breakdown (inclusive/exclusive, CGST/SGST/UTGST/IGST, Cess). |
| `verify_tax_object` | `tax/services.py` | — |
| `get_missing_and_unverified_classifications` | `tax/services.py` | Return products/variants without verified active tax mappings. |
| `generate_gst_sales_report` | `tax/services.py` | Aggregate sales tax metrics from immutable Invoice & CreditNote snapshots. |
| `state_key` | `tax/states.py` | One comparable key for "29", "Karnataka" and " karnataka ". |
| `import_tax_csv_row` | `tax/tax_csv.py` | — |
| `import_tax_csv_text` | `tax/tax_csv.py` | — |
| `export_tax_csv_text` | `tax/tax_csv.py` | — |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-325](../../07-api/api-modules/tax.md#api-325--get-apiv1admintaxcategories) | GET `/api/v1/admin/tax/categories/` | Staff: `accounts.manage_product` |
| [API-326](../../07-api/api-modules/tax.md#api-326--post-apiv1admintaxcategories) | POST `/api/v1/admin/tax/categories/` | Staff: `accounts.manage_product` |
| [API-327](../../07-api/api-modules/tax.md#api-327--get-apiv1admintaxhsn) | GET `/api/v1/admin/tax/hsn/` | Staff: `accounts.manage_product` |
| [API-328](../../07-api/api-modules/tax.md#api-328--post-apiv1admintaxhsn) | POST `/api/v1/admin/tax/hsn/` | Staff: `accounts.manage_product` |
| [API-329](../../07-api/api-modules/tax.md#api-329--get-apiv1admintaxproduct-mappings) | GET `/api/v1/admin/tax/product-mappings/` | Staff: `accounts.manage_product` |
| [API-330](../../07-api/api-modules/tax.md#api-330--post-apiv1admintaxproduct-mappings) | POST `/api/v1/admin/tax/product-mappings/` | Staff: `accounts.manage_product` |
| [API-331](../../07-api/api-modules/tax.md#api-331--get-apiv1admintaxrates) | GET `/api/v1/admin/tax/rates/` | Staff: `accounts.manage_product` |
| [API-332](../../07-api/api-modules/tax.md#api-332--post-apiv1admintaxrates) | POST `/api/v1/admin/tax/rates/` | Staff: `accounts.manage_product` |
| [API-333](../../07-api/api-modules/tax.md#api-333--get-apiv1admintaxreports) | GET `/api/v1/admin/tax/reports/` | Staff: `accounts.manage_product` |
| [API-334](../../07-api/api-modules/tax.md#api-334--get-apiv1admintaxrules) | GET `/api/v1/admin/tax/rules/` | Staff: `accounts.manage_product` |
| [API-335](../../07-api/api-modules/tax.md#api-335--post-apiv1admintaxrules) | POST `/api/v1/admin/tax/rules/` | Staff: `accounts.manage_product` |
| [API-336](../../07-api/api-modules/tax.md#api-336--get-apiv1admintaxsac) | GET `/api/v1/admin/tax/sac/` | Staff: `accounts.manage_product` |
| [API-337](../../07-api/api-modules/tax.md#api-337--post-apiv1admintaxsac) | POST `/api/v1/admin/tax/sac/` | Staff: `accounts.manage_product` |
| [API-338](../../07-api/api-modules/tax.md#api-338--get-apiv1admintaxvariant-mappings) | GET `/api/v1/admin/tax/variant-mappings/` | Staff: `accounts.manage_product` |
| [API-339](../../07-api/api-modules/tax.md#api-339--post-apiv1admintaxvariant-mappings) | POST `/api/v1/admin/tax/variant-mappings/` | Staff: `accounts.manage_product` |
| [API-340](../../07-api/api-modules/tax.md#api-340--post-apiv1admintaxverifystrkindintobj_id) | POST `/api/v1/admin/tax/verify/<str:kind>/<int:obj_id>/` | Staff: `accounts.manage_product` |
| [API-341](../../07-api/api-modules/tax.md#api-341--post-apiv1taxestimate) | POST `/api/v1/tax/estimate/` | Public |
| [API-342](../../07-api/api-modules/tax.md#api-342--get-apiv1taxjurisdictions) | GET `/api/v1/tax/jurisdictions/` | Public |
| [API-343](../../07-api/api-modules/tax.md#api-343--get-apiv1taxproductsslugslug) | GET `/api/v1/tax/products/<slug:slug>/` | Public |
| [API-344](../../07-api/api-modules/tax.md#api-344--post-apiv1taxvalidate-gstin) | POST `/api/v1/tax/validate-gstin/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| Tax categories | — |
| tax rates | Verify & activate selected tax records; Reject selected tax records; Activate selected; Deactivate / Archive selected |
| hsn codes | Verify & activate selected tax records; Reject selected tax records |
| sac codes | Verify & activate selected tax records; Reject selected tax records |
| product tax mappings | Verify & activate selected tax records; Reject selected tax records |
| variant tax mappings | Verify & activate selected tax records; Reject selected tax records |
| tax jurisdictions | — |
| tax rules | — |

### Commands

`python manage.py import_tax_csv`.

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [catalog](catalog.md), [checkout](checkout.md), [common](common.md), [invoices](invoices.md)
- **Used by:** [accounting](accounting.md), [checkout](checkout.md), [common](common.md), [pricing](pricing.md)
- **Tests** in `backend/tax/tests/`: `test_tax_system.py`

<!-- generated:end -->

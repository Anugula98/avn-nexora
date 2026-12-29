# Business customers

`b2b` · Partially implemented: most steps exist only in the API

## Business purpose

Companies, agreed prices, requests for quote and purchase orders.

## Design

A company has members with roles and spending limits. Requests for quote, purchase orders and their approval have their own statuses; converting an approved purchase order creates a shop order.

## Features

- Registration with GSTIN check
- Verification by staff
- Agreed and quantity prices
- Requests for quote with messages
- Purchase orders with approval
- Statement
- Business enquiries

## Rules

- Staff verify a company before it can use company prices ([BR-R28](../../01-business/BUSINESS_RULES.md)).
- A purchase order within the member's spending limit is approved at once ([BR-R29](../../01-business/BUSINESS_RULES.md)).
- Prices typed by a buyer are accepted only if they are not below the agreed or catalogue price.
- Converting a purchase order adds GST as the checkout does, and needs a phone number: in the delivery address, or in the account of the person who made it.
- Converting takes stock like the checkout; with too little of a product it is refused ([BR-R31](../../01-business/BUSINESS_RULES.md)).
- A prepaid order waits 7 days for payment. An order on credit is never cancelled for being unpaid, may be shipped before payment, and finance records the bank payment in Django admin.
- Every invoice of a company order carries the company's GSTIN, whichever way it is issued.
- Only staff add members.

## Screens

Shop: `/b2b` (registration and enquiry). Django admin: companies, members and prices. Requests and purchase orders are view-only there, with actions. The status of a company changes only through *Approve*, *Reject* and *Suspend*.

## Permissions

Company members by role. `accounts.manage_order` for staff.

## Processes

[PROC-017](../../05-processes/PROCESS_CATALOG.md), [PROC-018](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None.

## Testing

Company access, prices, requests, approval limits and conversion.

## Known limitations

- Requests for quote and purchase orders have no screens ([PROD-081](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-081)).
- A bank payment cannot be refunded through the system ([PROD-114](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-114)).
- A prepaid order can get its invoice before payment ([PROD-054](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-054)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-025 | [`b2b.Organisation`](../../06-database/tables/b2b.md#db-025--b2borganisation) | A business customer, verified by staff |
| DB-026 | [`b2b.OrganisationMembership`](../../06-database/tables/b2b.md#db-026--b2borganisationmembership) | Who belongs to a company, with role and spending limit |
| DB-141 | [`b2b.BulkPriceTier`](../../06-database/tables/b2b.md#db-141--b2bbulkpricetier) | Quantity prices for every buyer |
| DB-140 | [`b2b.OrganisationPriceListItem`](../../06-database/tables/b2b.md#db-140--b2borganisationpricelistitem) | Prices agreed with one company |
| DB-027 | [`b2b.RequestForQuote`](../../06-database/tables/b2b.md#db-027--b2brequestforquote) | A company's request for prices, and the answer |
| DB-142 | [`b2b.RFQLineItem`](../../06-database/tables/b2b.md#db-142--b2brfqlineitem) | Lines of a request for quote |
| DB-028 | [`b2b.PurchaseOrder`](../../06-database/tables/b2b.md#db-028--b2bpurchaseorder) | A company's purchase order with its approval |
| DB-143 | [`b2b.PurchaseOrderLineItem`](../../06-database/tables/b2b.md#db-143--b2bpurchaseorderlineitem) | Lines of a company purchase order |
| DB-029 | [`b2b.RFQAttachment`](../../06-database/tables/b2b.md#db-029--b2brfqattachment) | File references on a request for quote |
| DB-030 | [`b2b.RFQMessage`](../../06-database/tables/b2b.md#db-030--b2brfqmessage) | Messages on a request for quote |
| DB-031 | [`b2b.EnterpriseEnquiry`](../../06-database/tables/b2b.md#db-031--b2benterpriseenquiry) | Business enquiries from the website |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `validate_gstin_format` | `b2b/services.py` | Validate Indian 15-character GSTIN format only (no external government DB lookup). |
| `register_organisation` | `b2b/services.py` | — |
| `verify_organisation` | `b2b/services.py` | — |
| `get_user_membership` | `b2b/services.py` | — |
| `get_user_verified_organisation` | `b2b/services.py` | — |
| `assert_organisation_access` | `b2b/services.py` | — |
| `add_organisation_member` | `b2b/services.py` | — |
| `get_effective_unit_price` | `b2b/services.py` | Apply bulk price tiers and verified organisation negotiated prices cleanly. |
| `get_effective_unit_prices` | `b2b/services.py` | The lowest of base price, bulk tier and negotiated price for each line of a cart. |
| `get_organisation_price_list` | `b2b/services.py` | — |
| `get_organisation_orders` | `b2b/services.py` | — |
| `submit_rfq` | `b2b/services.py` | — |
| `list_organisation_rfqs` | `b2b/services.py` | — |
| `add_rfq_attachment` | `b2b/services.py` | — |
| `post_rfq_message` | `b2b/services.py` | — |
| `quote_rfq` | `b2b/services.py` | — |
| `respond_to_rfq` | `b2b/services.py` | — |
| `set_organisation_credit_terms` | `b2b/services.py` | — |
| `create_purchase_order` | `b2b/services.py` | — |
| `list_organisation_purchase_orders` | `b2b/services.py` | — |
| `approve_purchase_order` | `b2b/services.py` | — |
| `convert_purchase_order_to_order` | `b2b/services.py` | — |
| `get_company_order_terms` | `b2b/services.py` | Payment terms of the orders that were made from a purchase order; others are left out. |
| `is_credit_order` | `b2b/services.py` | A company order that may be shipped before it is paid. |
| `company_order_ids` | `b2b/services.py` | Ids of company orders, as a subquery for lists. |
| `get_company_gstin_for_order` | `b2b/services.py` | — |
| `issue_b2b_invoice` | `b2b/services.py` | — |
| `get_organisation_statement` | `b2b/services.py` | — |
| `export_organisation_statement_csv` | `b2b/services.py` | — |
| `create_enterprise_enquiry` | `b2b/services.py` | — |
| `assign_enterprise_enquiry` | `b2b/services.py` | — |
| `get_b2b_cockpit_report` | `b2b/services.py` | — |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-019](../../07-api/api-modules/b2b.md#api-019--post-apiv1b2badminbulk-tiers) | POST `/api/v1/b2b/admin/bulk-tiers/` | Staff: `accounts.manage_order` |
| [API-020](../../07-api/api-modules/b2b.md#api-020--get-apiv1b2badminenquiries) | GET `/api/v1/b2b/admin/enquiries/` | Staff: `accounts.manage_order` |
| [API-021](../../07-api/api-modules/b2b.md#api-021--post-apiv1b2badminenquiriesuuidenquiry_idassign) | POST `/api/v1/b2b/admin/enquiries/<uuid:enquiry_id>/assign/` | Staff: `accounts.manage_order` |
| [API-022](../../07-api/api-modules/b2b.md#api-022--post-apiv1b2badminorganisationsuuidorg_idcredit-terms) | POST `/api/v1/b2b/admin/organisations/<uuid:org_id>/credit-terms/` | Staff: `accounts.manage_order` |
| [API-023](../../07-api/api-modules/b2b.md#api-023--post-apiv1b2badminorganisationsuuidorg_idprices) | POST `/api/v1/b2b/admin/organisations/<uuid:org_id>/prices/` | Staff: `accounts.manage_order` |
| [API-024](../../07-api/api-modules/b2b.md#api-024--post-apiv1b2badminorganisationsuuidorg_idverify) | POST `/api/v1/b2b/admin/organisations/<uuid:org_id>/verify/` | Staff: `accounts.manage_order` |
| [API-025](../../07-api/api-modules/b2b.md#api-025--get-apiv1b2badminreports) | GET `/api/v1/b2b/admin/reports/` | Staff: `accounts.manage_order` |
| [API-026](../../07-api/api-modules/b2b.md#api-026--post-apiv1b2badminrfqsuuidrfq_idquote) | POST `/api/v1/b2b/admin/rfqs/<uuid:rfq_id>/quote/` | Staff: `accounts.manage_order` |
| [API-027](../../07-api/api-modules/b2b.md#api-027--post-apiv1b2benquiries) | POST `/api/v1/b2b/enquiries/` | Public |
| [API-028](../../07-api/api-modules/b2b.md#api-028--post-apiv1b2borganisationsuuidorg_idmembers) | POST `/api/v1/b2b/organisations/<uuid:org_id>/members/` | Signed in |
| [API-029](../../07-api/api-modules/b2b.md#api-029--get-apiv1b2borganisationsuuidorg_idorders) | GET `/api/v1/b2b/organisations/<uuid:org_id>/orders/` | Signed in |
| [API-030](../../07-api/api-modules/b2b.md#api-030--post-apiv1b2borganisationsuuidorg_idordersintorder_idinvoice) | POST `/api/v1/b2b/organisations/<uuid:org_id>/orders/<int:order_id>/invoice/` | Signed in |
| [API-031](../../07-api/api-modules/b2b.md#api-031--get-apiv1b2borganisationsuuidorg_idprices) | GET `/api/v1/b2b/organisations/<uuid:org_id>/prices/` | Signed in |
| [API-032](../../07-api/api-modules/b2b.md#api-032--get-apiv1b2borganisationsuuidorg_idpurchase-orders) | GET `/api/v1/b2b/organisations/<uuid:org_id>/purchase-orders/` | Signed in |
| [API-033](../../07-api/api-modules/b2b.md#api-033--post-apiv1b2borganisationsuuidorg_idpurchase-orders) | POST `/api/v1/b2b/organisations/<uuid:org_id>/purchase-orders/` | Signed in |
| [API-034](../../07-api/api-modules/b2b.md#api-034--post-apiv1b2borganisationsuuidorg_idpurchase-ordersuuidpo_idapprove) | POST `/api/v1/b2b/organisations/<uuid:org_id>/purchase-orders/<uuid:po_id>/approve/` | Signed in |
| [API-035](../../07-api/api-modules/b2b.md#api-035--post-apiv1b2borganisationsuuidorg_idpurchase-ordersuuidpo_idconvert) | POST `/api/v1/b2b/organisations/<uuid:org_id>/purchase-orders/<uuid:po_id>/convert/` | Signed in |
| [API-036](../../07-api/api-modules/b2b.md#api-036--get-apiv1b2borganisationsuuidorg_idrfqs) | GET `/api/v1/b2b/organisations/<uuid:org_id>/rfqs/` | Signed in |
| [API-037](../../07-api/api-modules/b2b.md#api-037--post-apiv1b2borganisationsuuidorg_idrfqs) | POST `/api/v1/b2b/organisations/<uuid:org_id>/rfqs/` | Signed in |
| [API-038](../../07-api/api-modules/b2b.md#api-038--post-apiv1b2borganisationsuuidorg_idrfqsuuidrfq_idattachments) | POST `/api/v1/b2b/organisations/<uuid:org_id>/rfqs/<uuid:rfq_id>/attachments/` | Signed in |
| [API-039](../../07-api/api-modules/b2b.md#api-039--get-apiv1b2borganisationsuuidorg_idrfqsuuidrfq_idmessages) | GET `/api/v1/b2b/organisations/<uuid:org_id>/rfqs/<uuid:rfq_id>/messages/` | Signed in |
| [API-040](../../07-api/api-modules/b2b.md#api-040--post-apiv1b2borganisationsuuidorg_idrfqsuuidrfq_idmessages) | POST `/api/v1/b2b/organisations/<uuid:org_id>/rfqs/<uuid:rfq_id>/messages/` | Signed in |
| [API-041](../../07-api/api-modules/b2b.md#api-041--post-apiv1b2borganisationsuuidorg_idrfqsuuidrfq_idrespond) | POST `/api/v1/b2b/organisations/<uuid:org_id>/rfqs/<uuid:rfq_id>/respond/` | Signed in |
| [API-042](../../07-api/api-modules/b2b.md#api-042--get-apiv1b2borganisationsuuidorg_idstatement) | GET `/api/v1/b2b/organisations/<uuid:org_id>/statement/` | Signed in |
| [API-043](../../07-api/api-modules/b2b.md#api-043--get-apiv1b2borganisationsme) | GET `/api/v1/b2b/organisations/me/` | Signed in |
| [API-044](../../07-api/api-modules/b2b.md#api-044--post-apiv1b2borganisationsregister) | POST `/api/v1/b2b/organisations/register/` | Signed in |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| organisations | Approve selected organisations; Reject selected organisations; Suspend selected organisations |
| organisation memberships | — |
| bulk price tiers | — |
| organisation price list items | — |
| request for quotes | Send quote for selected RFQ |
| rfq line items | — |
| purchase orders | Convert approved POs to orders |
| purchase order line items | — |
| rfq attachments | — |
| rfq messages | — |
| enterprise enquirys | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [catalog](catalog.md), [checkout](checkout.md), [common](common.md), [events](events.md), [inventory](inventory.md), [invoices](invoices.md), [orders](orders.md), [payments](payments.md)
- **Used by:** [cart](cart.md), [invoices](invoices.md), [orders](orders.md), [payments](payments.md), [pricing](pricing.md), [shipping](shipping.md)
- **Tests** in `backend/b2b/tests/`: `test_b2b_accounts_pricing.py`, `test_b2b_rfq_po.py`, `test_company_invoice_gstin.py`, `test_company_order_payment.py`, `test_convert_gst.py`

<!-- generated:end -->

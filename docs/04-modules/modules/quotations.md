# Print quotes

`quotations` · Implemented

## Business purpose

Turns a checked 3D file into a price, an order and a payment.

## Design

A quote has its own allowed status steps and history. Accepting it and paying it create one order; paying marks the quote paid and creates the print job.

## Features

- Quote request from a saved configuration
- Automatic estimate
- Staff price with expiry
- Revision
- Acceptance
- Payment

## Rules

- A quote expires after the set number of hours ([BR-R25](../../01-business/BUSINESS_RULES.md)).
- The price cannot change after acceptance.

## Screens

Shop: `/quotes`, `/quotes/[id]`. A staff page exists at `/admin/quotations`. Django admin: *Quote requests* with *Start review*, *Send a price* and *Reject* (no typing over a status or price), *Quotation settings*.

## Permissions

Owner. `accounts.manage_quotation` for staff.

## Processes

[PROC-014](../../05-processes/PROCESS_CATALOG.md)

## Integrations

Razorpay through the payments module; SMTP.

## Testing

The whole path from request to paid order, access and expiry.

## Known limitations

- The staff page in the shop and the action in Django admin do the same; there is no bulk pricing.

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-134 | [`quotations.QuotationSettings`](../../06-database/tables/quotations.md#db-134--quotationsquotationsettings) | How long quotes are valid, and the review target |
| DB-019 | [`quotations.QuoteRequest`](../../06-database/tables/quotations.md#db-019--quotationsquoterequest) | A request for a custom print price, and the answer |
| DB-135 | [`quotations.QuoteStatusHistory`](../../06-database/tables/quotations.md#db-135--quotationsquotestatushistory) | Every status change of a quote |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `assert_quote_access` | `quotations/services.py` | — |
| `transition_quote` | `quotations/services.py` | Enforce allowed quote status transitions and record history + AuditLog. |
| `submit_quote_request` | `quotations/services.py` | Create a submitted QuoteRequest from a saved ModelConfiguration with auto-estimate. |
| `start_quote_review` | `quotations/services.py` | — |
| `send_manual_quote` | `quotations/services.py` | Set editable final price + expiry on a quote and transition it to 'quoted'. |
| `accept_quote` | `quotations/services.py` | — |
| `request_quote_revision` | `quotations/services.py` | — |
| `reject_quote` | `quotations/services.py` | — |
| `checkout_accepted_quote` | `quotations/services.py` | Create or reuse the order and then initiate the payment outside the quote lock. |
| `mark_quote_paid_for_order` | `quotations/services.py` | Transition an accepted QuoteRequest linked to order_id to 'paid'. |
| `expire_stale_quotes` | `quotations/services.py` | Expire open quotes whose expires_at has passed. |
| `get_paid_quote_job_context` | `quotations/services.py` | Return manufacturing PrintJob context if order_id belongs to a paid QuoteRequest. |
| `get_quote_financial_summary` | `quotations/services.py` | Return quoted subtotal & customer email for an order_id. |
| `expire_stale_quotes_task` | `quotations/tasks.py` | Expire stale quotations past their validity timestamp. |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `expire-stale-quotes` | `quotations.tasks.expire_stale_quotes_task` | every 3600 s |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-281](../../07-api/api-modules/quotations.md#api-281--get-apiv1quotations) | GET `/api/v1/quotations/` | Signed in |
| [API-282](../../07-api/api-modules/quotations.md#api-282--post-apiv1quotations) | POST `/api/v1/quotations/` | Signed in |
| [API-283](../../07-api/api-modules/quotations.md#api-283--get-apiv1quotationsuuidquote_id) | GET `/api/v1/quotations/<uuid:quote_id>/` | Signed in |
| [API-284](../../07-api/api-modules/quotations.md#api-284--post-apiv1quotationsuuidquote_idaccept) | POST `/api/v1/quotations/<uuid:quote_id>/accept/` | Signed in |
| [API-285](../../07-api/api-modules/quotations.md#api-285--post-apiv1quotationsuuidquote_idcheckout) | POST `/api/v1/quotations/<uuid:quote_id>/checkout/` | Signed in |
| [API-286](../../07-api/api-modules/quotations.md#api-286--post-apiv1quotationsuuidquote_idreject) | POST `/api/v1/quotations/<uuid:quote_id>/reject/` | Signed in |
| [API-287](../../07-api/api-modules/quotations.md#api-287--post-apiv1quotationsuuidquote_idrequest-revision) | POST `/api/v1/quotations/<uuid:quote_id>/request-revision/` | Signed in |
| [API-288](../../07-api/api-modules/quotations.md#api-288--get-apiv1quotationsadmin) | GET `/api/v1/quotations/admin/` | Staff: `accounts.manage_quotation` |
| [API-289](../../07-api/api-modules/quotations.md#api-289--post-apiv1quotationsadminuuidquote_idquote) | POST `/api/v1/quotations/admin/<uuid:quote_id>/quote/` | Staff: `accounts.manage_quotation` |
| [API-290](../../07-api/api-modules/quotations.md#api-290--post-apiv1quotationsadminuuidquote_idreject) | POST `/api/v1/quotations/admin/<uuid:quote_id>/reject/` | Staff: `accounts.manage_quotation` |
| [API-291](../../07-api/api-modules/quotations.md#api-291--post-apiv1quotationsadminuuidquote_idreview) | POST `/api/v1/quotations/admin/<uuid:quote_id>/review/` | Staff: `accounts.manage_quotation` |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| quotation settingss | — |
| quote requests | Start review of selected quotes; Send a price for selected quote; Reject selected quotes |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [checkout](checkout.md), [common](common.md), [events](events.md), [integrations](integrations.md), [notifications](notifications.md), [orders](orders.md), [payments](payments.md), [pricing](pricing.md), [printing](printing.md), [shipping](shipping.md)
- **Used by:** [accounts](accounts.md), [manufacturing](manufacturing.md), [notifications](notifications.md), [payments](payments.md)
- **Tests** in `backend/quotations/tests/`: `test_quotations_workflow.py`

<!-- generated:end -->

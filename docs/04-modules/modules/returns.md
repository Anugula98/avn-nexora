# Returns and warranty

`returns` · Implemented

## Business purpose

Returns, inspection, refunds, warranty registration and claims.

## Design

A request holds the items as JSON. Approval books the reverse pickup; inspection refunds, writes the credit note, restocks if asked, and closes the order.

## Features

- Return requests with up to five photos
- Approval
- Inspection
- Full and partial refunds
- Restocking
- Warranty registration and claims

## Rules

- Only delivered orders, within 7 days by default ([BR-R21](../../01-business/BUSINESS_RULES.md)).
- Only the product types set by staff can be returned.
- Only the buyer can register a warranty, for a product in their own paid order.

## Screens

Shop: `/account/returns`, and the order page. Django admin: *Return requests* with approve and inspect actions, *Return and Warranty Settings*, warranty screens.

## Permissions

Owner for requests. `accounts.manage_order` approves, `accounts.manage_finance` refunds.

## Processes

[PROC-011](../../05-processes/PROCESS_CATALOG.md), [PROC-012](../../05-processes/PROCESS_CATALOG.md)

## Integrations

The courier for the pickup and Razorpay for the refund.

## Testing

Period, product types, refunds, failed providers, photos and warranty shipping.

## Known limitations

- The steps *received* and *inspected* exist in the data but no code sets them.
- The period counts from the last change of the order, not from the delivery scan.
- No accountant or lawyer has reviewed the policy ([PROD-006](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-006)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-109 | [`returns.ReturnPolicySettings`](../../06-database/tables/returns.md#db-109--returnsreturnpolicysettings) | Return period, returnable product types and warranty shipping charge |
| DB-100 | [`returns.ReturnRequest`](../../06-database/tables/returns.md#db-100--returnsreturnrequest) | A customer's request to return items |
| DB-110 | [`returns.ReturnPhoto`](../../06-database/tables/returns.md#db-110--returnsreturnphoto) | Photos of a returned item, in private storage |
| DB-111 | [`returns.WarrantyRegistration`](../../06-database/tables/returns.md#db-111--returnswarrantyregistration) | A serial number registered for warranty |
| DB-112 | [`returns.WarrantyClaim`](../../06-database/tables/returns.md#db-112--returnswarrantyclaim) | A claim under warranty |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `get_return_policy` | `returns/services.py` | — |
| `create_return_request` | `returns/services.py` | Validate return window & eligible product types, then create ReturnRequest. |
| `add_return_photo` | `returns/services.py` | Store a customer's photo privately while the return is still waiting for a decision. |
| `purge_old_return_photos` | `returns/services.py` | Delete the photos of returns that ended before ``older_than``; the return stays. |
| `returned_items` | `returns/services.py` | What comes back, as (product and quantity, what the customer paid for it with GST). |
| `approve_return_request` | `returns/services.py` | Approve return, schedule reverse pickup via ShippingProvider, and transition order. |
| `inspect_and_decide_return` | `returns/services.py` | Record inspection, optionally restock, issue refund + credit note, and update order. |
| `register_warranty` | `returns/services.py` | — |
| `register_customer_warranty` | `returns/services.py` | Register a product the customer bought. Its warranty length comes from the catalogue. |
| `file_warranty_claim` | `returns/services.py` | With `user_id` (a customer's request) only that customer's registrations count. |
| `purge_old_return_photos_task` | `returns/tasks.py` | — |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `purge-old-return-photos` | `returns.tasks.purge_old_return_photos_task` | daily at 04:25 (Indian time) |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-292](../../07-api/api-modules/returns.md#api-292--post-apiv1adminreturnsintreturn_idapprove) | POST `/api/v1/admin/returns/<int:return_id>/approve/` | Staff: `accounts.manage_order` |
| [API-293](../../07-api/api-modules/returns.md#api-293--post-apiv1adminreturnsintreturn_idinspect) | POST `/api/v1/admin/returns/<int:return_id>/inspect/` | Staff: `accounts.manage_finance` |
| [API-294](../../07-api/api-modules/returns.md#api-294--get-apiv1returns) | GET `/api/v1/returns/` | Signed in |
| [API-295](../../07-api/api-modules/returns.md#api-295--post-apiv1returns) | POST `/api/v1/returns/` | Signed in |
| [API-296](../../07-api/api-modules/returns.md#api-296--post-apiv1returnsintreturn_idphotos) | POST `/api/v1/returns/<int:return_id>/photos/` | Signed in |
| [API-297](../../07-api/api-modules/returns.md#api-297--get-apiv1returnsphotosintphoto_iddownload-link) | GET `/api/v1/returns/photos/<int:photo_id>/download-link/` | Signed in |
| [API-298](../../07-api/api-modules/returns.md#api-298--get-apiv1returnsphotosintphoto_iddownload) | GET `/api/v1/returns/photos/<int:photo_id>/download/` | Signed in |
| [API-349](../../07-api/api-modules/warranty.md#api-349--post-apiv1warrantyclaims) | POST `/api/v1/warranty/claims/` | Signed in |
| [API-350](../../07-api/api-modules/warranty.md#api-350--post-apiv1warrantyregister) | POST `/api/v1/warranty/register/` | Signed in |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| return policy settingss | — |
| return requests | Approve return (books reverse pickup); Approve return (customer sends it back, no pickup); Inspect and refund / reject |
| warranty registrations | — |
| warranty claims | Approve selected warranty claims; Reject selected warranty claims; Complete approved warranty claims |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [catalog](catalog.md), [checkout](checkout.md), [common](common.md), [events](events.md), [integrations](integrations.md), [inventory](inventory.md), [notifications](notifications.md), [orders](orders.md), [payments](payments.md), [printing](printing.md), [shipping](shipping.md), [support](support.md)
- **Used by:** [cms](cms.md)
- **Tests** in `backend/returns/tests/`: `test_refund_provider_error.py`, `test_return_period.py`, `test_returns.py`, `test_warranty_shipping.py`, `test_warranty_ticket_link.py`

<!-- generated:end -->

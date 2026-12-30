# Checkout and sellers

`checkout` · Implemented

## Business purpose

Calculates shipping, discount and GST, and places the order.

## Design

A session stores a calculated total and a snapshot of prices. Confirming it checks everything again, then creates the order in one transaction. Confirming twice returns the same order.

## Features

- Address and PIN check
- Delivery areas
- Courier coverage and rate
- Coupon
- GST split
- Changed-price confirmation
- Seller details

## Rules

- GST is CGST plus SGST inside the seller's state and IGST outside it ([BR-R04](../../01-business/BUSINESS_RULES.md)).
- Without a GSTIN on the seller, no GST is charged ([BR-R07](../../01-business/BUSINESS_RULES.md)).
- The seller form in Django admin asks *Registered for GST* (GSTIN required) or *Not registered* (PAN required; the GSTIN is cleared). The API follows the same rules: one of the two is required, a GSTIN must pass its check digit, and an empty PAN is filled in from the GSTIN.
- If the courier does not answer within about 8 seconds, shipping is our own price for the weight, at least INR 149, with 5 days ([BR-R12](../../01-business/BUSINESS_RULES.md)).
- If a price or the stock changed, the customer must agree to the new total.

## Screens

Shop: `/checkout`. Django admin: *Sellers*, *Checkout sessions*.

## Permissions

Public for customers. `accounts.manage_finance` for seller details in the API.

## Processes

[PROC-005](../../05-processes/PROCESS_CATALOG.md)

## Integrations

The chosen courier for coverage and rates.

## Testing

Totals, the GST split, selling without GST, changed prices, sellers and repeated confirmation.

## Known limitations

- The delivery price uses the weight of the cart; a product without a weight counts as at least 1 kg. The price steps stop at 2 kg ([PROD-112](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-112)).
- GST on shipping is undecided ([PROD-033](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-033)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-180 | [`checkout.SellerSignature`](../../06-database/tables/checkout.md#db-180--checkoutsellersignature) | Signature pictures shown on invoices and credit notes |
| DB-043 | [`checkout.Seller`](../../06-database/tables/checkout.md#db-043--checkoutseller) | The legal entity on invoices; an empty GSTIN means no GST is charged |
| DB-095 | [`checkout.CheckoutSession`](../../06-database/tables/checkout.md#db-095--checkoutcheckoutsession) | A calculated checkout that waits for confirmation |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `check_seller_details` | `checkout/checks.py` | — |
| `get_default_seller` | `checkout/sellers.py` | The seller for new orders; created with placeholder details on first use. |
| `seller_overview` | `checkout/sellers.py` | For the seller dashboard: who sells, the GST choice and which details are still missing. |
| `show_phone` | `checkout/sellers.py` | An Indian number as people read it: +91 98765 43210. Any other number stays as typed. |
| `current_seller` | `checkout/sellers.py` | The default seller for reading. Not saved when there is none yet. |
| `hide_legal_name` | `checkout/sellers.py` | ``text`` with the company name for the legal name, unless staff chose to show it there. |
| `shown_legal_name` | `checkout/sellers.py` | The legal name where staff chose to show it, else empty. |
| `legal_name_warnings` | `checkout/sellers.py` | What to tell staff who saved a text with the legal name in it. Never stops the saving. |
| `maker_text` | `checkout/sellers.py` | Name and address of the seller as the manufacturer of a product. |
| `seller_information` | `checkout/sellers.py` | The Seller information page. Never the PAN or the bank account. |
| `public_company` | `checkout/sellers.py` | The company as customers see it, for pages, policies and emails. Read-only. |
| `order_alert_recipients` | `checkout/sellers.py` | Who hears about a new order: the addresses in the seller's details, or its contact email. |
| `sample_gstin_takes_money` | `checkout/sellers.py` | A made-up GSTIN with Razorpay's live keys: customers would pay GST to nobody. |
| `charges_gst` | `checkout/sellers.py` | Whether the shop adds GST: a seller without a GSTIN is not registered and may not (L-75). |
| `sales_gst_rate` | `checkout/sellers.py` | The GST rate to charge and show for a stored rate. ``gst`` saves the lookup in a list. |
| `seller_snapshot` | `checkout/sellers.py` | What an invoice keeps, so that later edits of the seller never change it. |
| `signature_image` | `checkout/sellers.py` | The PNG that an invoice with this signature shows. |
| `save_seller` | `checkout/sellers.py` | Save an edited seller together with its audit row. |
| `create_checkout_session` | `checkout/services.py` | — |
| `confirm_checkout_session` | `checkout/services.py` | Re-validate cart, coupon, and stock, then idempotently create the Order. |
| `purge_old_checkout_sessions` | `checkout/services.py` | Delete checkout sessions (address, e-mail, prices) last changed before ``older_than``. |
| `prepare_signature` | `checkout/signature.py` | The picture as a small PNG on white, without the empty paper around the signature. |
| `fetch_picture` | `checkout/signature.py` | The file behind an https link. Follows no redirects: they could lead anywhere. |
| `purge_old_shopping_data_task` | `checkout/tasks.py` | — |
| `delivery_by_rate` | `checkout/tax.py` | The delivery charge by GST rate, to the paisa (PROD-033). |
| `calculate_gst_for_lines` | `checkout/tax.py` | Compute per-line GST split: CGST+SGST for intra-state, IGST for inter-state. |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `purge-old-shopping-data` | `checkout.tasks.purge_old_shopping_data_task` | daily at 04:15 (Indian time) |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-108](../../07-api/api-modules/checkout.md#api-108--get-apiv1admincheckoutseller-settings) | GET `/api/v1/admin/checkout/seller-settings/` | Staff: `accounts.manage_finance` |
| [API-109](../../07-api/api-modules/checkout.md#api-109--patch-apiv1admincheckoutseller-settings) | PATCH `/api/v1/admin/checkout/seller-settings/` | Staff: `accounts.manage_finance` |
| [API-110](../../07-api/api-modules/checkout.md#api-110--post-apiv1checkoutsessions) | POST `/api/v1/checkout/sessions/` | Public |
| [API-111](../../07-api/api-modules/checkout.md#api-111--post-apiv1checkoutsessionsstrsession_tokenconfirm) | POST `/api/v1/checkout/sessions/<str:session_token>/confirm/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| sellers | — |
| checkout sessions | — |

### Commands

`python manage.py prepare_launch`.

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [cart](cart.md), [catalog](catalog.md), [common](common.md), [editorial](editorial.md), [integrations](integrations.md), [labels](labels.md), [orders](orders.md), [payments](payments.md), [promotions](promotions.md), [shipping](shipping.md), [tax](tax.md)
- **Used by:** [b2b](b2b.md), [catalog](catalog.md), [cms](cms.md), [common](common.md), [editorial](editorial.md), [invoices](invoices.md), [notifications](notifications.md), [orders](orders.md), [pricing](pricing.md), [quotations](quotations.md), [returns](returns.md), [tax](tax.md)
- **Tests** in `backend/checkout/tests/`: `test_checkout.py`, `test_checkout_query_count.py`, `test_checkout_under_load.py`, `test_gst_2027.py`, `test_legal_name_places.py`, `test_prepare_launch.py`, `test_retention.py`, `test_seller.py`, `test_seller_company.py`, `test_seller_information.py`, `test_seller_registration.py`, `test_seller_signature.py`, `test_seller_without_gst.py`, `test_weight_and_exclusions.py`

<!-- generated:end -->

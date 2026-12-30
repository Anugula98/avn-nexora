# Orders

`orders` · Implemented

## Business purpose

The order, its lines and its allowed status changes.

## Design

The order and its lines are snapshots. `transition()` is the only way to change a status; it checks the allowed steps and writes history, audit and email in one transaction.

## Features

- Order list and detail
- Guest lookup with email or token
- Cancellation
- Status history
- Sales channel label
- Staff view

## Rules

- Only the steps in the [status diagram](../../05-processes/END_TO_END_PROCESSES.md#order-status) are allowed ([BR-R13](../../01-business/BUSINESS_RULES.md)).
- A shipped order cannot be cancelled.

## Screens

Shop: `/orders`, `/orders/[number]`, `/tracking`. Django admin: *Orders* with shipment, delivery and refund actions. A staff page exists at `/admin/orders`.

## Permissions

Owner, or guest with the order's email or token. `accounts.manage_order` for staff.

## Processes

[PROC-005](../../05-processes/PROCESS_CATALOG.md), [PROC-007](../../05-processes/PROCESS_CATALOG.md), [PROC-009](../../05-processes/PROCESS_CATALOG.md), [PROC-010](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None.

## Testing

Status rules, simultaneous cancellation, guest access, admin actions and email privacy.

## Known limitations

- A partial refund of a return also ends the order as *refunded* ([PROD-029](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-029)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-088 | [`orders.SalesChannel`](../../06-database/tables/orders.md#db-088--orderssaleschannel) | Where an order came from; a label only |
| DB-089 | [`orders.Order`](../../06-database/tables/orders.md#db-089--ordersorder) | A customer order with its status and totals |
| DB-090 | [`orders.OrderLine`](../../06-database/tables/orders.md#db-090--ordersorderline) | What was ordered, with price and tax at that moment |
| DB-091 | [`orders.OrderAddress`](../../06-database/tables/orders.md#db-091--ordersorderaddress) | The delivery address of an order |
| DB-174 | [`orders.OrderNote`](../../06-database/tables/orders.md#db-174--ordersordernote) | Notes that staff leave each other about an order; the customer never sees them |
| DB-092 | [`orders.OrderStatusHistory`](../../06-database/tables/orders.md#db-092--ordersorderstatushistory) | Every status change of an order, with who and why |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `oms_list_view` | `orders/oms.py` | — |
| `oms_detail_view` | `orders/oms.py` | — |
| `get_default_channel` | `orders/services.py` | The channel of an order that names none: the website. |
| `emit_order_placed` | `orders/services.py` | — |
| `attach_guest_orders` | `orders/services.py` | Give a customer the guest orders placed with their email address; returns how many. |
| `transition` | `orders/services.py` | Enforce allowed order status transitions, write history and audit log. |
| `create_order_from_cart` | `orders/services.py` | Create an order from a reserved cart and commit stock in one transaction. |
| `create_order_from_quote` | `orders/services.py` | Create a pending_payment Order for an accepted custom print quotation. |
| `add_order_note` | `orders/services.py` | Save a note for staff. Notes are kept: a wrong one is corrected by the next. |
| `get_first_delivered_at` | `orders/services.py` | When the order first became delivered. A rejected return sets that status again. |
| `get_order_basic_by_id` | `orders/services.py` | — |
| `get_order_by_id` | `orders/services.py` | — |
| `list_orders_for_user_ids` | `orders/services.py` | Return summary orders placed by the given user IDs (for B2B org isolation). |
| `cancel_order` | `orders/services.py` | Cancel an order before shipment and restore committed stock exactly once. |
| `get_unpaid_order` | `orders/services.py` | The newest order that still waits for an online payment by this visitor. |
| `return_order_to_cart` | `orders/services.py` | Cancel an unpaid order and put its products back in the cart. |
| `get_order_for_lookup` | `orders/services.py` | Resolve an order only if authenticated owner, matching email, or matching token. |
| `get_order_snapshot_for_invoice` | `orders/services.py` | Return full order + lines + address snapshot for invoicing without exposing models. |
| `can_change_address` | `orders/services.py` | Until the order is packed. A company's order goes where its purchase order says. |
| `change_delivery_address` | `orders/services.py` | The customer sends an order somewhere else. The price stays; the expected day may move. |
| `update_order_details` | `orders/services.py` | Update editable OMS order fields (customer name, delivery estimate, shipping address). |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-217](../../07-api/api-modules/orders.md#api-217--get-apiv1adminorders) | GET `/api/v1/admin/orders/` | Staff: `accounts.manage_order` |
| [API-362](../../07-api/api-modules/orders.md#api-362--get-apiv1adminordersintorder_id) | GET `/api/v1/admin/orders/<int:order_id>/` | Staff: `accounts.manage_order` |
| [API-363](../../07-api/api-modules/orders.md#api-363--patch-apiv1adminordersintorder_id) | PATCH `/api/v1/admin/orders/<int:order_id>/` | Staff: `accounts.manage_order` |
| [API-218](../../07-api/api-modules/orders.md#api-218--post-apiv1adminordersintorder_idtransition) | POST `/api/v1/admin/orders/<int:order_id>/transition/` | Staff: `accounts.manage_order` |
| [API-219](../../07-api/api-modules/orders.md#api-219--get-apiv1orders) | GET `/api/v1/orders/` | Signed in |
| [API-220](../../07-api/api-modules/orders.md#api-220--get-apiv1ordersstrorder_number) | GET `/api/v1/orders/<str:order_number>/` | Public |
| [API-404](../../07-api/api-modules/orders.md#api-404--put-apiv1ordersstrorder_numberaddress) | PUT `/api/v1/orders/<str:order_number>/address/` | Signed in |
| [API-221](../../07-api/api-modules/orders.md#api-221--post-apiv1ordersstrorder_numbercancel) | POST `/api/v1/orders/<str:order_number>/cancel/` | Signed in |
| [API-405](../../07-api/api-modules/orders.md#api-405--get-apiv1ordersunpaid) | GET `/api/v1/orders/unpaid/` | Public |
| [API-406](../../07-api/api-modules/orders.md#api-406--post-apiv1ordersunpaidback-to-cart) | POST `/api/v1/orders/unpaid/back-to-cart/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| sales channels | — |
| orders | Create shipment (marks the order shipped); Mark delivered; Record bank payment of a company order; Refund cancelled order in full (retry); Record bank refund of a cancelled company order; Add an internal note |
| order lines | — |
| order addresss | — |
| order notes | — |
| order status historys | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [b2b](b2b.md), [cart](cart.md), [catalog](catalog.md), [checkout](checkout.md), [common](common.md), [events](events.md), [inventory](inventory.md), [invoices](invoices.md), [manufacturing](manufacturing.md), [notifications](notifications.md), [payments](payments.md), [promotions](promotions.md), [shipping](shipping.md)
- **Used by:** [accounts](accounts.md), [b2b](b2b.md), [checkout](checkout.md), [common](common.md), [invoices](invoices.md), [manufacturing](manufacturing.md), [notifications](notifications.md), [payments](payments.md), [quotations](quotations.md), [returns](returns.md), [reviews](reviews.md), [shipping](shipping.md)
- **Tests** in `backend/orders/tests/`: `test_admin_order_edit.py`, `test_change_address.py`, `test_guest_orders_join_account.py`, `test_guest_token.py`, `test_order_pictures.py`, `test_orders.py`, `test_sales_channel.py`, `test_staff_admin.py`, `test_staff_email_privacy.py`, `test_unpaid_order.py`

<!-- generated:end -->

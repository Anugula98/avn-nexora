# Shipping

`shipping` · Implemented; never used with a live courier account

## Business purpose

Books couriers, tracks parcels and limits delivery areas.

## Design

A shipment belongs to one order. Booking saves the shipment first and calls the courier outside the transaction, so a lost answer can be repeated. Each tracking event is stored once.

## Features

- Booking with address, weight and items
- Pickup request
- Labels
- Tracking by webhook and by a job every 15 minutes
- Delivery areas

## Rules

- An order ships only when paid, or as a company order on credit ([BR-R19](../../01-business/BUSINESS_RULES.md)).
- A custom print ships only after its quality check.
- Delivered stays delivered.
- A parcel stays with the courier that booked it, whatever the flags say now.

## Screens

Shop: `/tracking`, and the order page. Django admin: *Shipments* (view-only), *Delivery areas*, and the action *Create shipment* on orders.

## Permissions

`accounts.manage_order`. The webhook needs a valid signature.

## Processes

[PROC-009](../../05-processes/PROCESS_CATALOG.md), [PROC-011](../../05-processes/PROCESS_CATALOG.md)

## Integrations

Delhivery first, Shiprocket as the alternative.

## Testing

Every request and answer of both couriers against stand-ins, delivery areas and tracking.

## Known limitations

- Never used with a live account ([PROD-003](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-003)).
- The screen *Shipping rates* has no effect ([PROD-112](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-112)).
- Return parcels are not tracked.

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-101 | [`shipping.Shipment`](../../06-database/tables/shipping.md#db-101--shippingshipment) | The parcel of an order with its tracking number |
| DB-102 | [`shipping.ShipmentItem`](../../06-database/tables/shipping.md#db-102--shippingshipmentitem) | What is in a parcel |
| DB-103 | [`shipping.TrackingEvent`](../../06-database/tables/shipping.md#db-103--shippingtrackingevent) | Courier scans, stored once each |
| DB-104 | [`shipping.ShippingRate`](../../06-database/tables/shipping.md#db-104--shippingshippingrate) | Own flat shipping rates per PIN prefix |
| DB-105 | [`shipping.DeliveryArea`](../../06-database/tables/shipping.md#db-105--shippingdeliveryarea) | PIN codes the shop delivers to; none active means no limit of ours |
| DB-181 | [`shipping.DeliverySettings`](../../06-database/tables/shipping.md#db-181--shippingdeliverysettings) | From which value of the products delivery is free (one record) |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `delivery_area_problem` | `shipping/areas.py` | Why we do not deliver to this PIN code, or "". No active area means no limit of ours. |
| `free_delivery_from` | `shipping/areas.py` | From which value of the products delivery is free; None when it never is. |
| `catalogue_weight_grams` | `shipping/services.py` | Weight of these (line, quantity) pairs, or None when the catalogue lacks one. |
| `catalogue_box_cm` | `shipping/services.py` | The boxes of these (line, quantity) pairs stacked flat, or "" when the catalogue lacks one. |
| `parcel_for` | `shipping/services.py` | Weight and box size known for this order's parcel: None or "" is for staff to fill in. |
| `courier_payload` | `shipping/services.py` | What a courier needs to know about a parcel with these (line, quantity) pairs. |
| `mark_shipment_delivered` | `shipping/services.py` | For a locked shipment that is not delivered yet. |
| `create_shipment_for_order` | `shipping/services.py` | Create or retry a shipment for a paid/processing order without duplicating. |
| `record_tracking_event` | `shipping/services.py` | Idempotently record a tracking event and map courier status to Order status. |
| `get_courier_delivered_at` | `shipping/services.py` | When the courier says it delivered the order's parcel, or None. |
| `sync_shipment_tracking` | `shipping/services.py` | Fetch live tracking from the shipment's courier and persist events + expected delivery. |
| `poll_active_shipments` | `shipping/services.py` | Fallback polling task for active shipments. |
| `order_lead_time_days` | `shipping/services.py` | Business days until the slowest product of an order can be sent; 0 once it has left. |
| `days_until_sent` | `shipping/services.py` | Calendar days in which that many business days pass. The shop works Monday to Saturday. |
| `ask_courier` | `shipping/services.py` | Whether the courier goes there and for how much, while a customer waits. |
| `price_without_courier` | `shipping/services.py` | Our own price for the weight, never less than the flat charge. |
| `estimate_delivery_for_pin` | `shipping/services.py` | Return serviceability, shipping rate, and expected delivery date for a PIN code. |
| `get_order_tracking` | `shipping/services.py` | — |
| `poll_shipment_tracking_task` | `shipping/tasks.py` | — |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `poll-shipment-tracking` | `shipping.tasks.poll_shipment_tracking_task` | every 900 s |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-222](../../07-api/api-modules/orders.md#api-222--get-apiv1ordersstrorder_numbertracking) | GET `/api/v1/orders/<str:order_number>/tracking/` | Public |
| [API-223](../../07-api/api-modules/orders.md#api-223--post-apiv1ordersstrorder_numbertracking) | POST `/api/v1/orders/<str:order_number>/tracking/` | Public |
| [API-300](../../07-api/api-modules/shipping.md#api-300--post-apiv1adminshippingshipments) | POST `/api/v1/admin/shipping/shipments/` | Staff: `accounts.manage_order` |
| [API-354](../../07-api/api-modules/shipping.md#api-354--get-apiv1shippingestimate) | GET `/api/v1/shipping/estimate/` | Public |
| [API-301](../../07-api/api-modules/shipping.md#api-301--post-apiv1shippingwebhook) | POST `/api/v1/shipping/webhook/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| shipments | — |
| shipment items | — |
| tracking events | — |
| shipping rates | — |
| delivery areas | — |
| Delivery settings | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [b2b](b2b.md), [common](common.md), [events](events.md), [integrations](integrations.md), [manufacturing](manufacturing.md), [notifications](notifications.md), [orders](orders.md)
- **Used by:** [cart](cart.md), [checkout](checkout.md), [manufacturing](manufacturing.md), [notifications](notifications.md), [orders](orders.md), [quotations](quotations.md), [returns](returns.md)
- **Tests** in `backend/shipping/tests/`: `test_delhivery.py`, `test_delivery_areas.py`, `test_delivery_dates.py`, `test_parcel_size.py`, `test_shipping.py`, `test_shiprocket.py`

<!-- generated:end -->

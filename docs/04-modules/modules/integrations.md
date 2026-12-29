# Outside providers

`integrations` · Partially implemented: no SMS provider

## Business purpose

One interface each for payment, courier and SMS providers.

## Design

An abstract class per provider type with real and fake versions. The setting or flag picks one when it is needed, so business code never names a provider.

## Features

- Payment: Razorpay and a fake provider. Courier: Delhivery, Shiprocket, a fake one, and one that refuses with a reason. SMS: none

## Rules

- Production never uses the fake payment provider, and uses the fake courier only with `ALLOW_FAKE_COURIER`.

## Screens

None. The courier is chosen in Django admin, *Feature flags*.

## Permissions

None of its own.

## Processes

[PROC-005](../../05-processes/PROCESS_CATALOG.md), [PROC-006](../../05-processes/PROCESS_CATALOG.md), [PROC-009](../../05-processes/PROCESS_CATALOG.md), [PROC-010](../../05-processes/PROCESS_CATALOG.md), [PROC-011](../../05-processes/PROCESS_CATALOG.md)

## Integrations

Razorpay, Delhivery, Shiprocket. See [integration architecture](../../03-architecture/INTEGRATION_ARCHITECTURE.md).

## Testing

Provider choice, and every request against stand-ins. Four tests call the Razorpay test system and are skipped without keys.

## Known limitations

- No live call was ever made to Delhivery or Shiprocket from the application ([PROD-003](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-003)).
- `NullSMSProvider` sends nothing ([PROD-018](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-018)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `get_payment_provider` | `integrations/payment.py` | — |
| `get_checkout_provider` | `integrations/payment.py` | — |
| `delivery_price_for_weight` | `integrations/shipping.py` | What the customer pays for delivery (PROD-112, owner 2026-12-21). |
| `box_size` | `integrations/shipping.py` | — |
| `server_courier` | `integrations/shipping.py` | DELIVERY_PROVIDER overrides the admin flags. Development sets it to "fake". |
| `chosen_courier` | `integrations/shipping.py` | The courier for new shipments; empty when no flag is on. |
| `courier_problem` | `integrations/shipping.py` | Why this courier cannot be used, for the start-up check and for staff. |
| `delivery_estimate` | `integrations/shipping.py` | Delivery price to show before checkout, or None when it cannot be known yet. |
| `get_shipping_provider` | `integrations/shipping.py` | The chosen courier, or the named one (for a parcel it already has). |
| `get_sms_provider` | `integrations/sms.py` | — |

### Dependencies and tests

- **Uses:** [common](common.md)
- **Used by:** [cart](cart.md), [catalog](catalog.md), [checkout](checkout.md), [common](common.md), [notifications](notifications.md), [payments](payments.md), [quotations](quotations.md), [returns](returns.md), [shipping](shipping.md)
- **Tests** in `backend/integrations/tests/`: `test_delivery_price_by_weight.py`, `test_provider_selection.py`, `test_razorpay_contract.py`, `test_razorpay_sandbox.py`

<!-- generated:end -->

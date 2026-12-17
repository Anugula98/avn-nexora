# Promotions

`promotions` · Implemented

## Business purpose

Coupons with limits and dates.

## Design

A pure function evaluates a coupon and spreads the discount over the lines to the exact paisa. Redemption locks the coupon row, so a limit cannot be passed by two buyers at once.

## Features

- Percentage, fixed and free-shipping coupons
- Minimum cart value
- Limits in total and per customer
- Dates
- Excluded categories and brands

## Rules

- A coupon is counted when the order is placed, and released if the order is cancelled before payment ([BR-R08](../../01-business/BUSINESS_RULES.md)).

## Screens

Shop: the coupon field at `/checkout`. Django admin: *Coupons*. A staff page exists at `/admin/marketing`.

## Permissions

`accounts.manage_marketing`.

## Processes

[PROC-005](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None.

## Testing

Discount spread, limits, dates and simultaneous use.

## Known limitations

- Checkout does not pass the category and brand of a product, so exclusions have no effect there ([PROD-083](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-083)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-093 | [`promotions.Coupon`](../../06-database/tables/promotions.md#db-093--promotionscoupon) | Discount codes with limits and dates |
| DB-094 | [`promotions.CouponRedemption`](../../06-database/tables/promotions.md#db-094--promotionscouponredemption) | A coupon used on an order |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `apply_coupon` | `promotions/services.py` | Pure coupon evaluation with exact-paisa proportional line discount spread. |
| `redeem_coupon` | `promotions/services.py` | Atomically lock coupon row, validate, and record CouponRedemption on order placement. |
| `release_coupon_redemption` | `promotions/services.py` | Release active coupon redemptions if an order is cancelled before payment. |
| `get_coupon_by_code` | `promotions/services.py` | — |
| `serialize_coupon_result` | `promotions/services.py` | — |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-275](../../07-api/api-modules/promotions.md#api-275--get-apiv1adminpromotionscoupons) | GET `/api/v1/admin/promotions/coupons/` | Staff: `accounts.manage_marketing` |
| [API-276](../../07-api/api-modules/promotions.md#api-276--post-apiv1adminpromotionscoupons) | POST `/api/v1/admin/promotions/coupons/` | Staff: `accounts.manage_marketing` |
| [API-277](../../07-api/api-modules/promotions.md#api-277--get-apiv1adminpromotionscouponsintcoupon_id) | GET `/api/v1/admin/promotions/coupons/<int:coupon_id>/` | Staff: `accounts.manage_marketing` |
| [API-278](../../07-api/api-modules/promotions.md#api-278--patch-apiv1adminpromotionscouponsintcoupon_id) | PATCH `/api/v1/admin/promotions/coupons/<int:coupon_id>/` | Staff: `accounts.manage_marketing` |
| [API-279](../../07-api/api-modules/promotions.md#api-279--delete-apiv1adminpromotionscouponsintcoupon_id) | DELETE `/api/v1/admin/promotions/coupons/<int:coupon_id>/` | Staff: `accounts.manage_marketing` |
| [API-280](../../07-api/api-modules/promotions.md#api-280--post-apiv1promotionsvalidate) | POST `/api/v1/promotions/validate/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| coupons | — |
| coupon redemptions | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [common](common.md)
- **Used by:** [checkout](checkout.md), [payments](payments.md)
- **Tests** in `backend/promotions/tests/`: `test_promotions.py`

<!-- generated:end -->

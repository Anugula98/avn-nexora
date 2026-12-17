# Known issues

What does not work as people expect, and what to do meanwhile. Details, evidence and owners are in the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md), which also decide the priority.

## Customers notice

| Issue | Meanwhile | ID |
| --- | --- | --- |
| Footer pages for terms, privacy and returns are missing | Publish after the review | [PROD-073](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-073) |
| Delivery price is the same for 1 and 10 kg | Watch the cost | [PROD-092](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-092) |
| Personalised products have no price or payment in the shop | Send a quote by hand, or hide the page | [PROD-099](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-099) |
| A quote email that fails is not repeated | The quote is visible at `/quotes` | [PROD-097](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-097) |
| No deletion of the account | By hand, see [data privacy](../14-compliance/DATA_PRIVACY.md) | [PROD-091](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-091) |
| Return period counts from the last change of the order | Check the delivery date yourself | [PROD-100](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-100) |

## Staff notice

| Issue | Meanwhile | ID |
| --- | --- | --- |
| Most roles see no screens in Django admin | Superuser, or permissions for the person | [PROD-080](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-080) |
| No screen to answer tickets or upload previews | API, or email outside the system | [PROD-081](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-081) |
| Excluded categories of a coupon still get the discount | Do not use exclusions | [PROD-083](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-083) |
| Price lists, tiers and shipping rates change nothing at the checkout | Change the price of the variant | [PROD-093](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-093) |
| Company orders take no stock | Adjust the stock by hand | [PROD-048](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-048) |
| Supplier orders cannot be marked as received | Stock adjustment | [PROD-050](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-050) |
| An order with several prints can ship after the first check | Look at all jobs | [PROD-094](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-094) |
| Statuses of quotes and shipments can be typed in | Do not; use the actions | [PROD-085](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-085) |
| A requested return cannot be declined before the goods arrive | Write to the customer | — |
| Return parcels are not tracked | Courier's panel | — |

## Developers notice

| Issue | Meanwhile | ID |
| --- | --- | --- |
| Custom print does not work in Docker Compose | Run the worker outside | [PROD-012](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-012) |
| iPad purchase test fails now and then on Windows | Trust CI | [PROD-101](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-101) |
| Tests time out on a busy computer | `DB_CONNECT_TIMEOUT=120` | — |

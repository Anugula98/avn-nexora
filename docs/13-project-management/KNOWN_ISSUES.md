# Known issues

What does not work as people expect, and what to do meanwhile. Details, evidence and owners are in the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md), which also decide the priority.

## Customers notice

| Issue | Meanwhile | ID |
| --- | --- | --- |
| Footer pages for terms, privacy and returns are missing | Publish after the review | [PROD-073](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-073) |
| Delivery price is the same for 3 and 10 kg | Fill in product weights; watch the cost | [PROD-112](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-112) |
| Personalised products have no price or payment in the shop | Send a quote by hand, or hide the page | [PROD-099](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-099) |

## Staff notice

| Issue | Meanwhile | ID |
| --- | --- | --- |
| Price lists, tiers and shipping rates change nothing at the checkout | Change the price of the variant | [PROD-093](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-093) |
| A bank payment of a company order cannot be refunded in the system | Pay back by bank; mark the difference solved | [PROD-114](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-114) |
| Supplier orders cannot be marked as received | Stock adjustment | [PROD-050](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-050) |
| A requested return cannot be declined before the goods arrive | Write to the customer | — |
| Return parcels are not tracked | Courier's panel | — |

## Developers notice

| Issue | Meanwhile | ID |
| --- | --- | --- |
| Custom print does not work in Docker Compose | Run the worker outside | [PROD-012](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-012) |
| iPad purchase test fails now and then on Windows | Trust CI | [PROD-101](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-101) |
| Tests time out on a busy computer | `DB_CONNECT_TIMEOUT=120` | — |

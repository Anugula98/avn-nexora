# Performance testing

Targets, what was measured, and how to measure. No measurement on a server like production exists yet ([PROD-013](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-013)).

## Targets

For 95% of requests, with fewer than 1% errors:

| Flow | Calls | Target |
| --- | --- | --- |
| Browsing, search | `GET /api/v1/catalog/categories/`, `GET /api/v1/catalog/products/` | 300 ms |
| Cart | `GET /api/v1/cart/`, `POST /api/v1/cart/items/` | 400 ms |
| Checkout | `POST /api/v1/checkout/sessions/` | 500 ms |

Pages on a phone: Lighthouse performance at least 85.

## Measured

| Date | Where | Result |
| --- | --- | --- |
| 2026-12-11 | Windows PC, development server, 20 users, 2 minutes | No errors, 10.7 requests a second, half of the API calls within 0.9 s |
| 2026-12-14 | Same kind of PC, Lighthouse, phone | Home 90, category 85, product 90 |
| 2026-12-14 | Same, desktop | Home 87, category 99, product 100 |

A development server on a PC says nothing about production. Raw files are in `docs/f3_baseline/`.

## How to measure

```sh
locust -f scripts/load/locustfile.py --host <staging address> --headless -u 20 -r 5 -t 2m
node scripts/lighthouse.mjs <address> out.json     # in frontend/
```

`scripts/load/locustfile.py` is the current script. `scripts/loadtest_k6.js` and `scripts/locustfile.py` are older.

Never run a load test against production with customers, or against Razorpay and the couriers.

## What keeps it fast

- Indexes for the product lists and for orders by customer and status
- The category tree is cached for 5 minutes; catalogue pages of the shop for up to 60 seconds
- Slow work goes to the worker
- Outside calls end after 10 seconds

## Known limits

- The API works on a fixed number of requests at once: 12 in the production plan. Slow uploads keep one busy.
- Checking a 3D file takes much memory, so files end at 10 MB.

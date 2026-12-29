# Performance testing

Targets, what was measured, and how to measure. Browsing and the cart were measured on the live server on 2026-12-29; checkout there is still open ([PROD-013](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-013)).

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
| 2026-12-27 | Windows PC with 4 cores that also ran the database and the visitors; API only, 3 processes with 4 threads; cart, checkout, fake payment | 25 visitors: 1 of 68 orders failed. 60: 8 of 165. 120: 34 of 234. Cause: database deadlocks between carts with several products (`commit_reservation` in cart order). Carts with one product, 60 visitors: no deadlock; 95% within 0.64 s for adding to the cart, 0.65 s for checkout |
| 2026-12-27 | Same, 60 buyers at once for the last 20 pieces | Exactly 20 orders, nothing oversold. Every buyer was first told "out of stock" while holding a piece |
| 2026-12-28 | Same PC, after the fix (one lock order for stock; a cart's own hold counts as in stock) | 25, 60 and 120 visitors: 368 orders, none failed, no deadlock. 60 buyers for 20 pieces: 20 orders at the first click. Old and new code side by side with 40 visitors: about the same speed. The PC was short of memory, so its times are not a measure of the shop |
| 2026-12-29 | Live Oracle server (2 cores) at `36b0612`, ordering paused, from a home connection; 50 visitors for 2 minutes, pages, product list and cart with printed products | 4,635 requests, no errors. 95% within: home 223 ms, product page 216 ms, cart 382 ms. **Over the target:** product list 455 ms (target 300), add to cart 550 ms (target 400). The start, with all visitors arriving within 10 seconds, is included |
| 2026-12-29 | Same server and test, 25 visitors, the number the owner expects on a busy day | 2,465 requests, no errors, every target met. 95% within: product list 134 ms, cart 122 ms, add to cart 170 ms, home 118 ms, product page 110 ms. The processor was 26 to 52% busy |
| 2026-12-29 | Same server and test at `e51a92e`, 50 visitors | 4,405 requests, no errors. 95% within: home 243 ms, product page 208 ms. **Over the target or slower than before:** product list 918 ms, cart 649 ms, add to cart 790 ms. Both cores were 98% busy. One request at a time on the quiet server: product list 81 ms, cart with 15 items 47 ms, an almost empty answer 17 ms. A run just before is not counted, because the PC that sent the requests was overloaded |
| 2026-12-29 | Same server and test at `c32f220`, with the product list kept for 30 seconds; 25 and then 50 visitors | 2,487 and 4,804 requests, no errors, **every target met**. 95% within, at 25 and 50 visitors: product list 47 and 71 ms, cart 96 and 201 ms, add to cart 134 and 308 ms, home 100 and 267 ms, product page 191 and 231 ms. The processor was 38% and 70% busy |

A development server on a PC says nothing about production. Raw files are in `docs/f3_baseline/`.

## How to measure

```sh
locust -f scripts/load/locustfile.py --host <staging address> --headless -u 20 -r 5 -t 2m
node scripts/lighthouse.mjs <address> out.json     # in frontend/
```

`scripts/load/locustfile.py` is the current script for pages and API together. `scripts/load/checkout_load.py` tests only cart, checkout and payment, against local `checkout_server.py` processes with demo data. `scripts/loadtest_k6.js` and `scripts/locustfile.py` are older.

Never run a load test against production with customers, or against Razorpay and the couriers.

## What keeps it fast

- Indexes for the product lists and for orders by customer and status
- The category tree is cached for 5 minutes; catalogue pages of the shop for up to 60 seconds
- Slow work goes to the worker
- Outside calls end after 10 seconds

## Known limits

- The API works on a fixed number of requests at once: 12 in the production plan. Slow uploads keep one busy.
- Checking a 3D file takes much memory, so files end at 10 MB.

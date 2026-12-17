> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# AVN Nexora Performance & Reliability (Phase 6C)

## Agreed SLO Targets

| Flow | Endpoint(s) | p95 Target | Error Rate Target |
| --- | --- | --- | --- |
| **Browsing** | `GET /api/v1/categories/`, `GET /api/v1/products/` | `< 300 ms` | `< 1%` |
| **Search** | `GET /api/v1/products/?q=...` | `< 300 ms` | `< 1%` |
| **Cart** | `GET /api/v1/cart/`, `POST /api/v1/cart/items/` | `< 400 ms` | `< 1%` |
| **Checkout** | `GET /api/v1/checkout/serviceability/`, `POST /api/v1/checkout/sessions/` | `< 500 ms` | `< 1%` |

## Database Indexes & Hot-Read Caching

- Added composite indexes:
  - `catalog.Product`: `cat_prod_active_type_idx` (`is_active`, `product_type`, `-created_at`) and `cat_prod_cat_active_idx` (`category`, `is_active`).
  - `orders.Order`: `ord_user_created_idx` (`user_id`, `-created_at`) and `ord_status_created_idx` (`status`, `-created_at`).
- Hot-read caching in Redis (`catalog:active_categories:v1`, 300s TTL) with automatic invalidation on category creation (`catalog/services.py`).

## Celery Reliability & Dead-Letter Queue

- `common.tasks.ReliableTask`: exponential backoff retries (`max_retries=3`, `retry_backoff=True`, `acks_late=True`).
- `common.models.DeadLetterTask`: records exhausted/failed Celery tasks via `task_failure` signal in `config/celery.py`.

## Graceful Degradation Matrix

| Dependency | Outbound Timeout | Behaviour When Down |
| --- | --- | --- |
| **Mail server** | `10s` (`EMAIL_TIMEOUT`, production) | Sign-up answers `503` and creates no account; password reset answers as usual and logs the error; order emails are retried by the worker. |
| **Delhivery / Shiprocket** | `10s` (`integrations/shipping.py`) | Checkout falls back to configured flat-rate shipping; shipment creation returns retryable error without duplicating shipments. |
| **Razorpay** | `10s` (`integrations/payment.py`) | `POST /api/v1/payments/orders/<order_number>/initiate/` catches `TimeoutError`/`OSError` and returns `503 Service Unavailable` with retry message; order & stock remain intact. |
| **Object / File Storage** | Cloudinary / storage client timeout | `GET /api/v1/invoices/download/` catches `OSError` and returns `503 Service Unavailable` with retry message. |

## Load Testing

- Scripts provided: `scripts/loadtest_k6.js` (k6) and `scripts/locustfile.py` (Locust).
- Full multi-user staging load-test execution against PostgreSQL + Redis is marked pending a live staging environment (`Externally blocked` in `IMPLEMENTATION_TRACKER.md` until staging is provisioned).

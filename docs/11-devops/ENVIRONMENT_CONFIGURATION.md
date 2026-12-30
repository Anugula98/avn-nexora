# Environment configuration

Every setting the code reads from the environment. `.env.example` is the template. Values for production, with the place to enter them, are in [production on Render](PRODUCTION_RENDER.md#3-fill-in-the-environment-group-avn-prod-shared).

Never commit a value that is secret, and never put one into a `NEXT_PUBLIC_` variable: those end up in the browser.

## Settings modules

| Module | For |
| --- | --- |
| `config.settings.development` | Own computer |
| `config.settings.production` | Staging and production |
| `config.settings.ci`, `test`, `test_postgres`, `test_sqlite`, `e2e` | Tests |

## Core

| Variable | Default | Meaning |
| --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | development | Which settings to use |
| `DJANGO_SECRET_KEY` | — | **Secret.** Production does not start without it |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Host names of the API |
| `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS` | local addresses | Address of the shop |
| `SECURE_SSL_REDIRECT` | True in production | Redirect to HTTPS |
| `SESSION_COOKIE_SAMESITE`, `CSRF_COOKIE_SAMESITE` | `Lax` | Cookie rule for other sites. `None` only if the shop calls the API on another site, which it should not |
| `API_DOCS_ENABLED` | off in production | Show `/api/docs/` and `/api/schema/` |
| `PUBLIC_API_ORIGIN` | Render's address | Where browsers send 3D files |
| `WAGTAILADMIN_BASE_URL` | `http://localhost:8000` | Links in Wagtail mails |
| `LOG_LEVEL` | `INFO` | Detail of the log |

## Database, queue, limits

| Variable | Default | Meaning |
| --- | --- | --- |
| `DATABASE_URL` or `POSTGRES_*` | compose values | **Secret.** Database |
| `DATABASE_URL_DIRECT` | — | Address without pooler, for migrations |
| `DB_CONN_MAX_AGE` | 600 | Seconds a connection is kept |
| `DB_CONNECT_TIMEOUT` | 5 | Seconds to wait for a connection |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | compose values | Cache and queue |
| `CLIENT_IP_HEADER` | — | Header with the visitor's address |
| `SHOP_PROXY_SECRET` | — | **Secret.** Same on API and shop |

## Label printing

Only read while the `label_management` flag is on ([labelprint](../04-modules/modules/labelprint.md)).

| Variable | Default | Meaning |
| --- | --- | --- |
| `LABEL_JOB_SIGNING_KEY` | — | **Secret.** 32 random bytes in base64, made by `python manage.py make_label_signing_key`. Signs every thermal print order; without a valid key every order is refused (`avn.W007`). Changing it means every print agent must be given the new public key |
| `LABEL_TASK_TTL_SECONDS` | 600 | Seconds a print order may wait for the agent before it expires |
| `DELIVERY_PRICE_PER_EXTRA_KG` | 40 | Delivery price in rupees for every started kilogram above 3 kg (PROD-112) |
| `STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT` | 10 | Units above which a stock adjustment needs a second person to approve it (PROD-104) |
| `SHOW_UNCONNECTED_PRICE_SCREENS` | false | Show price lists, tiers and tax mappings in the admin menu; the checkout does not use them (PROD-093) |
| `PERSONALISED_PRODUCTS_ENABLED` | false | Take new personalised-product requests; off until they have a price and payment (PROD-099). Also add the shop's menu links back |
| `RETENTION_GUEST_CART_DAYS`, `RETENTION_CHECKOUT_SESSION_DAYS`, `RETENTION_PAYMENT_EVENT_DAYS` | 30, 30, 90 | Days before the daily clean-up deletes guest carts, checkout sessions and handled payment webhooks (PROD-095) |
| `PRODUCT_LIST_CACHE_SECONDS` | 30 | How long all visitors who are not signed in get the same finished product list (PROD-013); 0 builds it for every request. The cart and the checkout always use the current price and stock |
| `RETENTION_CUSTOMER_FILE_DAYS` | 180 | Days after the end of the case before the daily clean-up deletes return photos, ticket files and personalised pictures |
| `LABEL_SCRIPT_RETENTION_DAYS` | 30 | Days a finished print order keeps its ZPL script; hash, state and audit stay (`purge_label_print_data`, daily) |

## Outside systems

| Variable | Meaning |
| --- | --- |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | **Secret.** Payments |
| `DELHIVERY_API_KEY`, `DELHIVERY_PICKUP_LOCATION` | **Secret** key; exact name of the pickup place |
| `DELHIVERY_TEST_MODE` | Delhivery's test system. Never in production |
| `SHIPROCKET_EMAIL`, `SHIPROCKET_PASSWORD`, `SHIPROCKET_PICKUP_LOCATION`, `SHIPROCKET_WEBHOOK_TOKEN` | **Secret.** Only after a switch to Shiprocket |
| `DELIVERY_PROVIDER` | Overrides the courier flags. Empty in production |
| `CLOUDINARY_URL`, or `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | **Secret.** Pictures and private files |
| `CLOUDINARY_FOLDER_PREFIX`, `CLOUDINARY_ALLOWED_DOMAINS` | Folder per environment; allowed picture hosts |
| `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Mail. The password is **secret** |
| `SUPPORT_INBOUND_WEBHOOK_SECRET` | **Secret.** Incoming support mail |
| `CLAMAV_ENABLED`, `CLAMAV_HOST`, `CLAMAV_PORT`, `CLAMAV_TIMEOUT_SECONDS` | Virus scanner |
| `SENTRY_DSN`, `SENTRY_ENVIRONMENT`, `SENTRY_TRACES_SAMPLE_RATE` | Error reports. Docker Compose also builds `SENTRY_DSN` into the shop, as `NEXT_PUBLIC_SENTRY_DSN`; elsewhere set that one too |
| `METRICS_TOKEN` | **Secret.** Opens `/metrics` |

## Limits for files

| Variable | Default | Meaning |
| --- | --- | --- |
| `ANALYSIS_SOFT_TIME_LIMIT_SECONDS`, `ANALYSIS_TIME_LIMIT_SECONDS` | 60, 90 | Time for checking a 3D file |
| `MODEL_3MF_MAX_ENTRIES`, `MODEL_3MF_MAX_EXPANDED_BYTES`, `MODEL_3MF_MAX_COMPRESSION_RATIO` | 256, 200 MB, 100 | Protection against packed bombs |
| `CSV_IMPORT_BATCH_SIZE` | 20 | Rows per step in admin imports |

## Shop, read when it is built

| Variable | Meaning |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | API address for the browser: **the shop's own address** plus `/api/v1` |
| `NEXT_PUBLIC_SITE_URL` | Address of the shop. Also needed on the API and worker for links in mails |
| `INTERNAL_API_URL` | API address for the shop's server |
| `NEXT_PUBLIC_CONTACT_*`, `NEXT_PUBLIC_GSTIN` | Details shown on the pages; empty ones are left out. Social media pages are set in Django admin only |
| `NEXT_PUBLIC_FREE_SHIPPING_THRESHOLD` | Only shows a text on the home page. The real amount is in the admin: Delivery Settings. Keep both the same |

A change needs a new build, not just a restart.

## Switches for staging only

`ALLOW_FAKE_COURIER`, `ALLOW_UNSCANNED_UPLOADS`, `ALLOW_LOCAL_FILE_STORAGE`, `ALLOW_DEMO_SEED`. Never in production.

## Start-up checks

`python manage.py check --deploy` names a missing setting with a code (`avn.E001` to `avn.W006`). The codes are explained in [production on Render](PRODUCTION_RENDER.md#4-first-deploy).

Many business settings are not here but in Django admin: feature flags, seller, delivery areas, return policy, print prices.

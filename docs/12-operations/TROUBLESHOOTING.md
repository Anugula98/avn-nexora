# Troubleshooting

Sorted by what you see. Alerts with their first step are in [monitoring](../11-devops/MONITORING_AND_LOGGING.md).

## The server does not start

Read the last lines of the log.

| Message | Cause | Do |
| --- | --- | --- |
| `DJANGO_SECRET_KEY must be set` | Setting missing | Set it |
| `avn.E001` | Scanner off | Set `CLAMAV_ENABLED=True` and its host |
| `avn.E002` | Cloudinary only partly set | Set the full `CLOUDINARY_URL` |
| `avn.E003` | Courier login missing | Set the key and pickup place. Staging: `ALLOW_FAKE_COURIER=true` |
| `avn.E004` | Mail server or shop address missing | Set them. Staging: console mail backend |
| Cannot connect to the database | Address, password, or Neon still waking up | Check `DATABASE_URL` |

## Sign-in

| You see | Cause | Do |
| --- | --- | --- |
| Signed out again at once (Safari, Firefox) | The shop was built with the API's address | `NEXT_PUBLIC_API_URL` must be the shop's address. Build again |
| 403 "CSRF" | Shop address not trusted | `CSRF_TRUSTED_ORIGINS` |
| Every thermal print order is refused: "cannot be signed" | `LABEL_JOB_SIGNING_KEY` missing or wrong (`avn.W007`) | Set it as in [environment configuration](../11-devops/ENVIRONMENT_CONFIGURATION.md#label-printing) and restart |
| "Too many requests" for everybody | Visitors cannot be told apart (`avn.W006`) | Set `CLIENT_IP_HEADER` and `SHOP_PROXY_SECRET` on both services |
| Code refused | Used already, or the phone's clock is wrong | Wait for the next code; set the clock to automatic |
| A staff member sees no screens | Role without table permissions | [Screens per role](../08-ui-ux/ROLE_BASED_SCREENS.md) |

## Money

| You see | Cause | Do |
| --- | --- | --- |
| Customer paid, order not paid | Message from Razorpay missing or refused | Wait 5 minutes. Then check the webhook and its secret, and that the worker runs |
| Paid order without invoice | Worker stopped | Start the worker; the invoice follows within minutes |
| Difference *refund due* or *refund failed* | Razorpay refused the refund, often too little balance | Add balance, then *Refund cancelled order in full (retry)* |
| Difference *credit note missing* | Refund of an order without an invoice | Ask the accountant; tell engineering |
| GST is charged but should not be | The seller has a GSTIN, maybe the sample one | Choose *Not registered* under *Sellers* and enter the PAN |

## Parcels

| You see | Cause | Do |
| --- | --- | --- |
| Tracking number starts with `AWB-` | Fake courier | Production: stop and check the settings |
| "suspicious order/consignee" | Delhivery does not believe the address or phone | Check with the customer |
| Value from INR 50,000 refused | E-way bill needed | Book it in Delhivery's panel |
| Status does not change | Worker stopped, or pickup not done | Check the worker, then the courier's site |
| Checkout never shows less than INR 149 for delivery | Courier does not answer | Look in the log |

## Files and pictures

| You see | Cause | Do |
| --- | --- | --- |
| 3D check stays on *pending* | No worker, or the scanner is down | Start them; the customer uploads again |
| Files are gone after a deploy | No Cloudinary | Set `CLOUDINARY_URL` |
| Pictures do not load | Cloudinary or an address not allowed | Check `CLOUDINARY_ALLOWED_DOMAINS` |

## Content

| You see | Cause | Do |
| --- | --- | --- |
| Home page shows the built-in texts | No published home page | Publish it in Wagtail |
| Page not found under `/legal/…` | Not published | Publish it |
| A change does not show | Cache | Wait a minute |

## On your own computer

| You see | Do |
| --- | --- |
| Celery stops on Windows | Use `python ../scripts/ops/local_worker.py` |
| Tests: "connection timeout expired" | The computer is busy. Run fewer things, set `DB_CONNECT_TIMEOUT=120` |
| Test about Sentry fails | `pip install -e "./backend[dev]"` again |
| `check --deploy` shows `avn.W005` | Test keys in `.env`; expected |

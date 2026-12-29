# Integration architecture

Every outside service: how it is connected, what was tested and what it still needs.

```mermaid
flowchart LR
    subgraph Our system
        P[payments] --> AP[integrations/payment.py]
        S[shipping, checkout, returns] --> AS[integrations/shipping.py]
        F[printing, media_master] --> AC[cloudinary_storage.py]
        N[notifications, accounts] --> AM[Django mail]
        U[printing/scanner.py]
    end
    AP -->|create, read, refund| RZ[Razorpay]
    RZ -->|signed message| P
    AS --> DL[Delhivery]
    AS --> SR[Shiprocket]
    SR -->|message with token| S
    AC --> CL[Cloudinary]
    AM --> SM[Mail server]
    U --> AV[ClamAV]
```

Every adapter has a time limit, and tests use a stand-in.

## Status

Single source of truth for every third-party service. Checked against the code on 2026-12-11 (F4), summary updated 2026-12-15. How to enter each value in production: [PRODUCTION_RENDER.md](../11-devops/PRODUCTION_RENDER.md).

Status words:

- **Implemented**: code exists and is wired in.
- **Tested (fake)**: automated tests ran in F4 against a stand-in, such as a fake provider, a mocked HTTP layer, a mock socket server or Django's in-memory mail backend. The database was PostgreSQL 17.4 locally; CI uses PostgreSQL 16.
- **Tested (live)**: a test called the real service. **None are tested live.**
- **Externally blocked**: needs credentials or infrastructure this environment does not have.
- **Not implemented**: no working code.

Owners and dates for blocked items are in [PRODUCTION_LAUNCH_BLOCKERS.md](../PRODUCTION_LAUNCH_BLOCKERS.md). They are role names and proposed dates until the project owner confirms them.

### Summary

Razorpay, shipping, Cloudinary, email, SMS, ClamAV and storage rows checked in session A5 (2026-12-14). "Fake" tests ran
in that session on PostgreSQL 17.4.

| Integration | Implemented | Tested with a fake | Tested live | Status and what is needed |
| --- | --- | --- | --- | --- |
| Razorpay (payments, refunds) | Yes | Yes | Test mode only: order, card payment and partial refund (2026-12-11); a webhook on staging (2026-12-13). **No real money yet** | **Externally blocked** ([PROD-001](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-001), [PROD-002](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-002)): live keys, webhook address and its own secret. Replace the published test key ([PROD-024](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-024)) |
| Shiprocket (shipping) | Yes, repaired 2026-12-15 ([PROD-056](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-056)) | Yes: every request, against a stand-in built from Shiprocket's reference | No | **Externally blocked** ([PROD-003](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-003), [PROD-022](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-022)): account, saved pickup location, webhook token |
| Delhivery (shipping, **used first**) | Yes, built 2026-12-15 ([PROD-056](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-056)) | Yes: every request, against a stand-in built from Delhivery's reference | No | **Externally blocked** ([PROD-003](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-003), [PROD-022](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-022)): live key, then one real shipment |
| Cloudinary (pictures, private customer files) | Yes | Yes (A3) | No | **Externally blocked** ([PROD-005](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-005)): account. Check its file size limit ([PROD-051](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-051)) |
| Email out (SMTP) | Yes | Yes (also real SMTP to a local mail catcher, 2026-12-15) | No | **Externally blocked** ([PROD-004](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-004), [PROD-027](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-027)): mail provider, SPF/DKIM/DMARC for the domain |
| Email in (support replies) | Yes | Yes | No | **Externally blocked** ([PROD-017](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-017)): mail provider's inbound routing and a shared secret |
| SMS | **No**, sends nothing (`NullSMSProvider`) | n/a | n/a | Decision [PROD-018](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-018). If needed: provider, DLT registration, then the code |
| ClamAV (virus scan of uploads) | Yes | Yes (a stand-in scanner and the EICAR test file) | Yes (2026-12-26) | Runs on the Oracle server ([PROD-023](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-023)). Production refuses to start without it |
| Object storage | No S3-type store. Private files go to Cloudinary when set up, otherwise to the local disk | Yes (both, A3) | Yes (local disk, 2026-12-26) | Docker volumes on the Oracle server, in the nightly backup ([PROD-005](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-005)) |
| Bambu Lab printers | **Manual only** (`ManualPrinterConnector`); no network connector | Yes (operator workflow tests) | n/a | Only if an automated connector is wanted (licence and terms) |
| Sentry (errors) | Yes (`config/sentry.py`; no customer data is sent). Before A4 the package was missing, so it never worked | Yes (A4, with a stand-in) | No | Sentry DSN |
| Prometheus `/metrics` | Yes; F4 added token auth and queue depth | Yes (F4 tests and fault drill) | n/a | A Prometheus scraper with `METRICS_TOKEN`; alert rules |

## Detail

### Razorpay — `backend/integrations/payment.py` (`RazorpayPaymentProvider`)

- **Code:** the REST API through `urllib` (no SDK). It covers order creation, checkout signature checks (HMAC-SHA256 of `order_id|payment_id` with the key secret), webhook signature checks (HMAC-SHA256 of the raw body with the webhook secret), refunds and payment lookup.
- **Selection:** `get_checkout_provider()` uses Razorpay when both keys are set and the fake provider otherwise. `production.py` sets `REQUIRE_RAZORPAY = True`, so production refuses to take payments without keys.
- **Tested (fake):**
  - The payment flows run against `FakePaymentProvider`: tampered signature, duplicate webhooks, a verify/webhook race, failure and retry, expiry, reconciliation, and refunds through returns (`payments/tests`, `returns/tests`, `common/tests/test_f1_schema_integrity.py`).
  - The Razorpay class runs against a fake HTTP layer (`integrations/tests/test_razorpay_contract.py`, added in F4). This covers the signature schemes and the requests for orders, refunds and lookups.
  - The e2e journeys run checkout with the e2e fake checkout.
- **Tested against the Razorpay sandbox (test mode), 2026-12-11:** `integrations/tests/test_razorpay_sandbox.py` (3 tests) and `payments/tests/test_payments.py::test_razorpay_test_mode_order_creation`, 4/4 passed: authentication, order creation and read-back, wrong secret refused with 401, unknown payment reported as an error. Opt-in: set `RAZORPAY_SANDBOX_KEY_ID` and `RAZORPAY_SANDBOX_KEY_SECRET` (the ordinary `RAZORPAY_*` variables are removed by the test settings so normal runs never call Razorpay; before F4 this meant the sandbox test could never run). **Not tested:** capturing a payment through the hosted checkout, webhooks from Razorpay, and refunds; all need a checkout session and, for webhooks, a public URL.
- **Needs:**
  - `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`: test-mode first, then live.
  - `RAZORPAY_WEBHOOK_SECRET`.
  - The webhook URL `https://<site>/api/v1/payments/webhook/` registered in the Razorpay dashboard.
- **Note:** without `RAZORPAY_WEBHOOK_SECRET` every webhook is refused. The start-up check names it: an error with live keys (`avn.E005`), a warning with test keys (`avn.W008`). It is not the key secret.

### Choosing the courier

- **Django admin > Feature flags:** `courier_delhivery` (on) and `courier_shiprocket` (off). A change works at once, and the page says which courier is used now and whether its login is missing.
- **To switch to Shiprocket:** turn `courier_shiprocket` on and `courier_delhivery` off. While both are on, Delhivery is used. With both off, nothing ships.
- **Parcels already booked stay with their courier.** Each shipment remembers it, and tracking keeps asking that one. Keep the old courier's login on the server until those parcels are delivered.
- **Before retrying a failed shipment after a switch**, check that the first courier did not book it after all.
- **`DELIVERY_PROVIDER`** on the server overrides the flags. Development uses `fake`; leave it unset in production.

### Shiprocket — `backend/integrations/shipping.py` (`ShiprocketShippingProvider`)

- **Reference:** <https://apidocs.shiprocket.in>, read 2026-12-15.
- **A shipment** is several calls: look for an earlier attempt, create the order, assign a tracking number, book the pickup, make the label. The order is marked shipped only once there is a real tracking number.
- **After an error or a lost answer**, run *Create shipment* again. It continues with the order Shiprocket already has, so nothing is booked twice. An order cancelled inside Shiprocket cannot be reused: book that parcel in Shiprocket.
- **If only the pickup booking fails**, the shipment keeps its number and Django admin shows "Book the pickup in Shiprocket".
- **Returns** are collected from the customer's address and go to the pickup location. If the courier refuses, the return stays *Requested* and can be approved again. Follow the return parcel in Shiprocket; the app does not track it.
- **Weight:** what staff enter, else the products' weights from the catalogue, else 1 kg. A size or colour with its own weight counts with that. Box size: what staff enter, else the catalogue's boxes stacked flat (stocked products only: printed products have the size of the item there), else 20x20x20 cm. A wrong weight can cost extra at the courier, so fill in product weights.
- **Set in production:**
  - `SHIPROCKET_EMAIL`, `SHIPROCKET_PASSWORD`: an API user, made in Shiprocket under Settings > API.
  - `SHIPROCKET_PICKUP_LOCATION`: the exact name of a saved pickup location. **All** parcels leave from this one place, whichever warehouse holds the stock.
  - `SHIPROCKET_WEBHOOK_TOKEN`: the same value as the webhook's security token. The webhook address is `https://<site>/api/v1/shipping/webhook/`.
- **Without these**, the start-up check fails (`avn.E003`), shipments are refused, and checkout charges the flat shipping price. `ALLOW_FAKE_COURIER=true` is for staging only (`avn.W003`).
- **Tested (stand-in):** `shipping/tests/test_shiprocket.py`. The stand-in refuses a request without a required field.
- **Only a real shipment can show:** that Shiprocket accepts our order numbers (they contain letters, which it advises against), how it shows a discounted order's value, and that its search finds an order straight after a lost answer.

### Delhivery — `backend/integrations/shipping.py` (`DelhiveryShippingProvider`)

- **Reference:** <https://delhivery-express-api-doc.readme.io>, and the newer guide in Delhivery One (Developer Portal, B2C documentation, needs a login), both read 2026-12-15.
- **A shipment:** check the PIN code, look for an earlier attempt, create the parcel (this gives the tracking number), then ask for a pickup. *Create shipment* can be run again after any error without booking twice.
- **Pickup:** one request per day, for 14:00: today if before noon, otherwise the next day, never Sunday. It tells Delhivery to expect 1 parcel, so for more, ask your account manager for an automatic daily pickup. If the request fails, the shipment keeps its number and Django admin says so.
- **Returns** are collected from the customer and go to the registered pickup location. Delhivery schedules these itself. Follow them in Delhivery; the app does not track returns.
- **Labels are printed in Delhivery's panel.** Its API gives data for a label, not a document.
- **From ₹50,000** a parcel needs an e-way bill, which the app cannot send. It refuses; book that parcel in Delhivery.
- **Tracking** is read by the background worker ([PROD-030](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-030)). Delhivery's push service is not connected.
- **GSTIN:** Delhivery requires the seller's. It comes from Django admin > Sellers, which still holds a placeholder ([PROD-006](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-006)).
- **Set in production:**
  - `DELHIVERY_API_KEY`: the live key from your account manager.
  - `DELHIVERY_PICKUP_LOCATION`: the exact registered name; capital letters count.
- **Decision (owner, 2026-12-15):** Delhivery gives no test key for our own server. Staging keeps the fake courier, and the first real call is one controlled order in production, before the shop opens.
- **If a test key becomes available:** set Delhivery's **test** key and `DELHIVERY_TEST_MODE=true` on a development computer, with `DELIVERY_PROVIDER` empty. Nothing is collected. Production settings refuse test mode, except on staging with `ALLOW_FAKE_COURIER=true`.
- **Tested (stand-in):** `shipping/tests/test_delhivery.py`.
- **Tried on Delhivery's test system, 2026-12-15**, by hand in their developer portal, not from the app:
  - The PIN code answer has the expected format, and the pickup location "AVN Nexora" exists there.
  - A PIN code with the remark "Embargo" is refused at booking even when it says prepaid "Y". The app now treats it as not serviceable.
  - **A booking succeeded** (tracking number 86849310000011) and could be tracked. Our order number format, with hyphens, is accepted. Both answers are now in the tests.
  - Made-up customer details were refused as "suspicious order/consignee" (ER0005). Use real contact details when testing.
  - Not tried: a return, a pickup request, the label, finding a parcel by order number, and anything sent by the app itself (first done in production).
- **Only Delhivery's test system or a real parcel can show:** that it accepts the app's own encoding, that tracking accepts the key in the request header, and that its search finds a parcel straight after a lost answer.

### Cloudinary — `backend/common/cloudinary_storage.py`, `common/media_service.py`, `printing/storage.py`, `media_master`

- **Code:** product and CMS media. It also stores private 3D files when `is_cloudinary_configured()` is true (Cloudinary `private_download_url`; local files use expiring signed download links). `repair_cloudinary_urls` fixes stored URLs.
- **Tested (fake):** 10 test files patch the SDK or use local storage (common, media_master, printing, manufacturing, quotations).
- **Needs:**
  - `CLOUDINARY_URL`, or all of `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY` and `CLOUDINARY_API_SECRET`.
  - `CLOUDINARY_FOLDER_PREFIX` and `CLOUDINARY_ALLOWED_DOMAINS`.
- Setup: [uploaded files and Cloudinary](../11-devops/DEPLOYMENT_GUIDE.md#uploaded-files-and-cloudinary).

### Email (outbound) — Django SMTP backend, configured in `production.py`

- **Tested (fake):** 8 test files assert on `django.core.mail.outbox`: accounts, inventory alerts, manufacturing, notifications, quotations and support. `common/tests/test_mail_settings.py` covers missing settings and a mail server that is down.
- **Tested with real SMTP, locally (2026-12-15):** production settings, port with STARTTLS and login, a mail catcher on the same computer. Verification, password reset, payment and invoice mails arrived. No mail left the computer.
- **Start-up check:** production does not start without a mail server or without the shop's `https://` address for the links (`avn.E004`). Before 2026-12-15 it started, and the links pointed to `http://localhost`.
- **Port 465 is not supported** (no setting for it); use 587. Render blocks port 25.
- **Needs:** `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` and `NEXT_PUBLIC_SITE_URL`, on the API and the worker. Also SPF/DKIM/DMARC for the sending domain, and a test that a real message reaches an inbox.

### Email (inbound support replies) — `/api/v1/support/inbound-email/`

- **Access:** a signed-in support agent, or a mail provider sending `X-Support-Webhook-Secret`.
- **F4 defect fixed:** no settings file read `SUPPORT_INBOUND_WEBHOOK_SECRET`, so setting it had no effect and the webhook refused every provider. It now comes from the environment (`support/tests/test_inbound_secret_setting.py`).
- **Needs:** `SUPPORT_INBOUND_WEBHOOK_SECRET`, plus inbound routing at the mail provider.

### SMS — `backend/integrations/sms.py`

- **Not implemented:** only `NullSMSProvider`, which sends nothing.
- **Needs:** a decision on whether SMS is needed for launch. If it is, a provider (for example MSG91 or Twilio), DLT registration for Indian sender IDs and templates, then the code.

### ClamAV — `backend/printing/scanner.py`

- **Code:** sends each uploaded 3D file to clamd using its INSTREAM command (`CLAMAV_ENABLED`, `CLAMAV_HOST`, `CLAMAV_PORT`, `CLAMAV_TIMEOUT_SECONDS`). Infected files are quarantined.
- **Tested (fake):** `printing/tests/test_printing_analysis.py::test_eicar_and_clamd_quarantine` runs against a mock clamd socket server.
- **Not done in F4:** a scan against a real clamd. `docker-compose.yml` defines `clamav` (clamav/clamav 1.4), but the compose stack was not started in this environment. For production, `render.production.yaml` defines it as a private service with 4 GB; [PRODUCTION_RENDER.md](../11-devops/PRODUCTION_RENDER.md#7-prove-it-works-before-customers-arrive) has the command that proves it works. Uploading the EICAR file does not prove it: the app refuses that file by itself.

### Object storage

- **Current state:**
  - Static files use WhiteNoise.
  - `STORAGES["default"]` is `FileSystemStorage` (`MEDIA_ROOT`).
  - Private 3D files go to Cloudinary when configured, otherwise to `PRIVATE_STORAGE_ROOT` on local disk.
- **Launch risk:** on a host with an ephemeral disk, local media and private files are lost on every redeploy. Before launch, either configure Cloudinary for both, or mount a persistent volume and back it up. The `backups/` drill covers only the database.

### Bambu Lab

- **Current state:** only `ManualPrinterConnector`. Operators start, pause, complete and fail jobs by hand in the staff UI. There is no network connection to printers.
- **Rules for a later connector** (not checked again since they were written): use Bambu Connect or Farm Manager within the maker's terms, or LAN Developer Mode on a separate local network. No cloud interface without written permission. It stays behind the flag `bambu_lab_connector`, which is off.
- **Needs:** nothing for launch, unless automated dispatch is a launch requirement.

### Monitoring

- **Sentry:** set `SENTRY_DSN` (and optionally `SENTRY_ENVIRONMENT`, `SENTRY_TRACES_SAMPLE_RATE`). Live since 2026-12-26. The shop reports its errors too: its browser code loads Sentry only when something breaks.
- **Prometheus `/metrics`:**
  - Requires `METRICS_TOKEN`. Prometheus must send `Authorization: Bearer <token>`. The endpoint answers 404 when no token is set; before F4 it was open to anyone.
  - Reports orders, failed payments, failed payment attempts (new), dead-letter tasks, print queue depth, SLA breaches, Celery broker reachability (new) and queue depth per Celery queue (new).
  - 15 alert rules, listed under [monitoring](../11-devops/MONITORING_AND_LOGGING.md) and tested in CI. The scrape configuration is `infrastructure/observability/prometheus.yml`. **No Alertmanager routing is in the repository**; Sentry mails outages of the API ([PROD-011](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-011)).

### Razorpay local end-to-end run (2026-12-11)

Real Razorpay test-mode checkout from the storefront on localhost: order paid with a test card,
captured at Razorpay, invoice issued; a ₹500 partial refund through returns created a refund at
Razorpay and a credit note. A full refund was refused by Razorpay ("invalid request sent"; likely
the test account balance) and now fails with a clear 400 instead of a 500. Webhooks not covered
(localhost). Details: [F4_REPORT.md](../archive/2026-12-17/F4_REPORT.md) section 11.

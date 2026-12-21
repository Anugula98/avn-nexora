# Production on Render + Neon

**Launch status: NO-GO.** This page is how to build production and prove that it works. It does not decide the launch: see the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md).

Written 2026-12-15. The file that creates production is [`render.production.yaml`](../../render.production.yaml). It passes Render's published Blueprint rules (checked 2026-12-15). **Render has not built anything from it yet.** Staging stays as it is: [STAGING_RENDER.md](STAGING_RENDER.md).

Never paste a key or password into a chat, a ticket or a file in this repository.

A cheaper alternative, with security updates and backups in your own hands: [production on one VPS](PRODUCTION_VPS.md).

## What gets created

| Render service | Plan | Why |
| --- | --- | --- |
| `avn-prod-web` | starter | The shop. Customers use this address |
| `avn-prod-api` | standard (2 GB) | API and Django admin. Never sleeps. Holds an uploaded 3D file (up to 10 MB) in memory while checking it |
| `avn-prod-worker` | standard (2 GB) | Invoices, emails, payment catch-up, courier tracking, 3D file checks, scheduled jobs. **Exactly one instance** |
| `avn-prod-clamav` | pro (4 GB) | Virus scanner for customer uploads. Not reachable from the internet. ClamAV's manual asks for 4 GB |
| `avn-prod-redis` | starter | Job queue and cache. Paid, because the free one forgets queued jobs when it restarts |

The database is on Neon. Pictures and customer files are on Cloudinary. Look up today's prices on Render before you create anything; `avn-prod-clamav` is the biggest machine.

Production **does not deploy by itself**. A push to `main` goes to staging; you press *Deploy* in Render for production.

## 1. Accounts to have ready (owner)

- [ ] **Render:** a workspace with a payment method.
- [ ] **Neon:** a separate production project in AWS `ap-southeast-1` (Singapore), PostgreSQL 17, database `avn_nexora`. Choose a plan whose point-in-time restore covers at least 7 days ([PROD-008](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)).
- [ ] **Email provider** with SMTP on port 587. Render blocks port 25 everywhere.
- [ ] **Cloudinary:** production keys. Compare its limit for raw files with our 10 MB for 3D files ([PROD-051](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-051)).
- [ ] **Razorpay:** live mode activated.
- [ ] **Delhivery:** live key, registered pickup location with its full address, money in the wallet if prepaid.
- [ ] **Domain name** and access to its DNS.
- [ ] **Sentry** project (optional, but without it nobody is told about errors).

## 2. Create the services

1. Render: *New > Blueprint*, choose the repository, branch `main`, **Blueprint Path** `render.production.yaml`.
2. Render asks for three values of `avn-prod-web`. Use your own shop address from the start if you have it:

   | Key | Value |
   | --- | --- |
   | `INTERNAL_API_URL` | `https://<address of avn-prod-api>/api/v1` |
   | `NEXT_PUBLIC_API_URL` | `https://<shop address>/api/v1` (the **shop's** address; with the API's address, Safari and Firefox cannot sign in, [PROD-031](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-031)) |
   | `NEXT_PUBLIC_SITE_URL` | `https://<shop address>` |

   They are read while the shop is built. After changing one, deploy `avn-prod-web` again.
3. The first deploy of the API and worker **fails**, because the settings below are still missing. That is expected.

## 3. Fill in the environment group `avn-prod-shared`

Render > *Env Groups* > `avn-prod-shared`. The API and worker both read it.

| Key | Value | Needed |
| --- | --- | --- |
| `DATABASE_URL` | Neon **pooled** address (contains `-pooler`), ending in `?sslmode=require` | Yes |
| `DATABASE_URL_DIRECT` | Neon **direct** address; used for migrations only | Yes |
| `NEXT_PUBLIC_SITE_URL` | `https://<shop address>`. The links in emails use it | Yes, or the server does not start (`avn.E004`) |
| `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS` | `https://<shop address>` | Yes, or nobody can sign in or upload a 3D file |
| `PUBLIC_API_ORIGIN` | `https://<address of avn-prod-api>`, without `/api/v1`. Customers' browsers send 3D files straight there, not through the shop ([PROD-062](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-062)). Leave it out to use the address Render gives the API | Only if you turn off the API's `onrender.com` address |
| `WAGTAILADMIN_BASE_URL` | `https://<address of avn-prod-api>` | Yes |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | **Live** keys. Test keys let customers "pay" with a test card (`avn.W005`) | Yes |
| `RAZORPAY_WEBHOOK_SECRET` | A long random value of its own, not the key secret | Yes |
| `DELHIVERY_API_KEY`, `DELHIVERY_PICKUP_LOCATION` | Live key; the registered name, exactly (`AVN Nexora`) | Yes, or the server does not start (`avn.E003`) |
| `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | From the email provider | Yes, or the server does not start (`avn.E004`) |
| `DEFAULT_FROM_EMAIL` | The sender, on a domain the provider has verified | Yes |
| `CLOUDINARY_URL` | Production account or keys | Yes: Render empties its disks at every deploy |
| `SENTRY_DSN` | From Sentry | Recommended |
| `SUPPORT_INBOUND_WEBHOOK_SECRET` | Long random value; only for support by email ([PROD-017](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-017)) | Later |
| `SHIPROCKET_*` | Only if you switch to Shiprocket | Later |

Render fills in two settings on `avn-prod-api` and `avn-prod-web` by itself. They tell customers apart, for the limits on sign-in and sign-up and for the audit log ([PROD-061](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-061)):

| Key | Value | Needed |
| --- | --- | --- |
| `CLIENT_IP_HEADER` | `CF-Connecting-IP` on both. Never `X-Forwarded-For`: a visitor can write it | Yes (`avn.W006`) |
| `SHOP_PROXY_SECRET` | Made by Render on the API and copied to the shop. Both must have the same value. After changing it, restart both | Yes (`avn.W006`) |

Label printing needs one more secret, but only once the `label_management` flag is switched on. The Blueprint asks for it on `avn-prod-api` (only the API signs print orders; the worker does not need it). Leave it empty until you switch label printing on, then enter it under `avn-prod-api` > Environment:

| Key | Value | Needed |
| --- | --- | --- |
| `LABEL_JOB_SIGNING_KEY` | The output of `python manage.py make_label_signing_key` (32 random bytes in base64). Keep it secret. After changing it, restart and give every print agent the new public key | Only with `label_management` on (`avn.W007`) |
| `LABEL_TASK_TTL_SECONDS`, `LABEL_SCRIPT_RETENTION_DAYS` | Leave the defaults (600 seconds, 30 days) unless you have a reason | No |

`EMAIL_PORT` (587) and `EMAIL_USE_TLS` are already filled in. The app cannot use port 465 (it has no setting for that kind of encryption).

**Never set on production:** `ALLOW_FAKE_COURIER`, `ALLOW_UNSCANNED_UPLOADS`, `ALLOW_LOCAL_FILE_STORAGE`, `DELHIVERY_TEST_MODE`, `DELIVERY_PROVIDER`, `EMAIL_BACKEND`, `ALLOW_DEMO_SEED`. They belong to staging or tests.

## 4. First deploy

1. Wait until `avn-prod-clamav` is live. It downloads virus signatures first, which takes some minutes.
2. Deploy `avn-prod-api`. It updates the database, runs the start-up checks, then starts. If it stops, the log names the problem:

   | Code | Meaning |
   | --- | --- |
   | `avn.E001` | Virus scanner is off |
   | `avn.E002` | Cloudinary is only partly set, or `CLOUDINARY_URL` cannot be read |
   | `avn.E003` | Courier login or pickup location missing, or a test setting is on |
   | `avn.E004` | Mail server missing, or the shop address for email links is missing or not `https://` |
   | `avn.W001`, `W003`, `W004` | Allowed on staging only. **On production, stop and fix** |
   | `avn.W002` | Either no Cloudinary (uploads disappear at the next deploy: **fix now**), or the seller still has placeholder details (step 5) |
   | `avn.W005` | Razorpay **test** keys. **Fix before any customer** |
   | `avn.W006` | Customers cannot be told apart and share one limit on sign-up. **Fix before any customer** |

3. Deploy `avn-prod-worker`, then `avn-prod-web`.
4. Check:
   - `https://<API address>/readyz` answers 200.
   - Worker log shows `ready`, and `Scheduler: Sending due task` within five minutes.
   - The shop opens on its own address.

Custom addresses: Render > service > *Settings > Custom Domains*, then the DNS records Render shows. If the API gets one too, add it to `DJANGO_ALLOWED_HOSTS` on `avn-prod-api`. **Our servers tell browsers to use HTTPS for the domain and all its subdomains for a year**, so every subdomain needs HTTPS.

## 5. Fill in the shop

A new database has roles, warehouses, flags and GST basics, and no products. Do not run the demo seed commands.

1. Render > `avn-prod-api` > *Shell*: `python manage.py createsuperuser`. Sign in at `/admin/`; it makes you set up two-step sign-in.
2. *Checkout > Sellers*: legal name, PAN, address and bank. Invoices print them. **Leave the GSTIN empty until you are registered** ([PROD-075](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-075)): a new database has a sample GSTIN, and with any GSTIN the shop charges GST. Agree the invoice number format with the accountant first ([PROD-047](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-047)).
3. Catalogue: follow the [import guide](../12-operations/CATALOGUE_IMPORT_GUIDE.md). Fill in product **weights**; without them every parcel is declared as 1 kg.
4. Prices, GST rates, stock, pictures.
5. Print materials, colours, layer heights, infill, finishes and delivery options, if you offer custom printing.
6. Pages: import the filled-in policy file as drafts (terms, privacy, shipping, returns, warranty); publish them after the lawyer's review ([PROD-006](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-006)). Importing the file again replaces the pages and hides them until you publish. No page may still show text in [brackets].
7. *Feature flags*: `courier_delhivery` on, `courier_shiprocket` off.
8. Staff accounts, each with a role. Nobody shares the superuser.

## 6. Connect the outside services

- **Razorpay (live mode) > Webhooks:** `https://<API address>/api/v1/payments/webhook/`, the secret from step 3, events `payment.captured`, `payment.failed`, `refund.processed`, `refund.failed`.
- **Email DNS:** the SPF, DKIM and DMARC records your provider shows. Without them mails land in spam.
- **Delhivery:** ask for an automatic daily pickup. Tracking needs no webhook; the worker asks every 15 minutes.
- **Alerts:** Sentry alerts to a person, and a check of `/readyz` from outside every minute ([PROD-011](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-011)).

## 7. Prove it works before customers arrive

Keep stock at zero for everything except one test product. Write the evidence (order number, date, name) into the finding in the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md).

- [ ] **Email:** sign up with your own address. The mail arrives, not in spam, and its link opens the shop and confirms the account. Also press *Send the email again* once, and request a password reset.
- [ ] **Visitor addresses** ([PROD-061](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-061)). Look up your own public address ("what is my IP"). Sign in once in the shop and once at `https://<API address>/admin/` with a wrong two-step code. Both newest entries in Django admin > *Audit logs* must show that address. If one shows another address, Render does not pass `CF-Connecting-IP` on as its article says: do not launch, tell engineering. Repeat from a phone on mobile data.
- [ ] **Virus scanner** ([PROD-023](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-023), [PROD-026](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-026)). In the API shell:

  ```sh
  python manage.py shell -c "from django.conf import settings as s; from printing.scanner import EICAR_SIGNATURE as e, _scan_via_clamd as c; print(c(e, host=s.CLAMAV_HOST, port=s.CLAMAV_PORT, timeout=15)); print(c(b'hello', host=s.CLAMAV_HOST, port=s.CLAMAV_PORT, timeout=15))"
  ```

  First line `clean=False`, second `clean=True`. Uploading the EICAR test file in the shop proves nothing: the app refuses that file by itself.
- [ ] **Files** ([PROD-005](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-005)): upload a product picture and a 3D model, deploy again, open both.
- [ ] **Large 3D file** ([PROD-062](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-062), [PROD-051](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-051), [PROD-063](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-063)): in the shop, *Custom print*, upload a model just under 10 MB (the limit), then two of those at the same time. One of 11 MB must be refused with a clear message. All must end with *Analysis: ok* or *warning*. In the browser's developer tools (*Network*), the `direct-upload` request must go to the **API's** address. Watch the memory of `avn-prod-api` and `avn-prod-worker` in Render > *Metrics*. If a file fails, lower the limit in Django admin before launch. Repeat once from a phone on mobile data.
- [ ] **Payment** ([PROD-001](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-001)): one small real order. Paid, invoice, email.
- [ ] **Parcel** ([PROD-003](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-003), [PROD-022](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-022)): send that order to your own address. This is the app's first real call to Delhivery.
- [ ] **Return and refund** ([PROD-002](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-002)): return it; money back and a credit note.
- [ ] **Worker:** in the API shell, `python manage.py shell -c "from payments.services import reconcile_payments; print(reconcile_payments())"` prints `0` before the refund.
- [ ] **Restore** ([PROD-008](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)): restore the Neon project to a branch from an hour ago and compare it with [DEPLOYMENT_GUIDE.md](BACKUP_AND_RECOVERY.md).
- [ ] **Roll back** once ([PROD-010](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-010)): Render > `avn-prod-api` > *Rollback*, then forward again.

## 8. The owner's checks in detail

### Live payment and refund

- [ ] Put the live Razorpay keys in the production environment only. Create a **live-mode** webhook to `https://<site>/api/v1/payments/webhook/` with its own secret and these events: `payment.captured`, `payment.failed`, `refund.processed`, `refund.failed`.
- [ ] Place one small real order per payment method you offer (UPI, card, netbanking).
- [ ] For each: order is **Paid**; one `payment.captured` under Payment events; invoice number and GST split are right (CGST + SGST in your state, IGST outside); confirmation email arrived.
- [ ] Run the payment check **before refunding** (it only compares payments that are not refunded). In the production shell: `python manage.py shell -c "from payments.services import reconcile_payments; print(reconcile_payments())"`. Expect `0`.
- [ ] **Full refund:** cancel one paid order before it ships.
- [ ] **Part refund:** for a delivered order, request a return in the shop, then Django admin → Return requests → *Approve return*, then *Inspect and refund / reject*. Tick restock if the item goes back on sale.
- [ ] For both: credit note issued, refund shown in the Razorpay dashboard and the bank, stock back, order status right.

### Live shipment

- [ ] Delhivery: the live key (Delhivery One > Settings > API Setup), the full pickup address, and an automatic daily pickup. A prepaid account needs money in its wallet.
- [ ] **Before the shop opens to customers**, because the app's own connection cannot be tried on staging: send one real order to your own address, and then return it.
- [ ] In production: set `DELHIVERY_API_KEY` and `DELHIVERY_PICKUP_LOCATION` (`AVN Nexora`). Do not set `DELHIVERY_TEST_MODE`, `ALLOW_FAKE_COURIER` or `DELIVERY_PROVIDER`. In Django admin > Feature flags, `courier_delhivery` is on.
- [ ] Fill in product weights in the catalogue. Without them every parcel is declared as 1 kg.
- [ ] Orders → *Create shipment* for one real order. The tracking number must exist on the courier's own site. One starting with `AWB-` comes from the fake courier: stop.
- [ ] In Delhivery, the address, phone, items, weight and order value are right, and a pickup is booked.
- [ ] Label printed from Delhivery's panel; tracking updates in the shop; the order becomes **Delivered** by itself.
- [ ] One return parcel is picked up. Follow it in Delhivery; the app does not track returns.

### Soft launch

- [ ] Invite few people; publish a small catalogue. To limit delivery to chosen PIN codes, add them in Django admin, *Delivery Areas* ([PROD-057](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-057)).
- [ ] Keep off in Django admin → Feature flags: `multi_vendor`, `digital_marketplace`, `image_to_3d`, `slicer_auto_quote`. POS and other sales channels are not built, so they have no flags.
- [ ] Every day for two weeks, note: payment mismatches, stock mismatches, failed webhooks, queue depth, error rate, support tickets.

Gate G-A then needs 4 to 6 weeks of soft launch without an unexplained mismatch or an open critical or high defect, and a written usage summary.

## 9. Every later release

1. Push to `main`. Wait for CI to be green and staging to work.
2. In Neon, create a branch as a backup.
3. Render: deploy the API, then the worker, then the shop.
4. Open the shop, sign in, look at the worker log and Sentry.
5. If it is bad: *Rollback* on all three. Rolling back does not undo database changes; see the rollback steps in [DEPLOYMENT_GUIDE.md](BACKUP_AND_RECOVERY.md).

## Known limits

- **Emails queued while Redis is down** are sent by the worker within minutes after it is back ([PROD-052](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-052)).
- **Delivery to chosen PIN codes only:** Django admin, *Delivery Areas* ([PROD-057](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-057)). Empty means everywhere the courier goes.
- **Large 3D files.** An upload keeps one of the API's 12 threads busy until it has arrived (10 MB at 10 Mbit/s: about 8 seconds), and checking the file is heavy for the worker ([PROD-063](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-063)).
- **Capacity is not measured** ([PROD-013](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-013)). The API runs 3 processes with 4 threads each; load-test staging before a campaign.
- `/api/docs/` and `/api/schema/` answer 404. `API_DOCS_ENABLED=true` on the API shows them ([PROD-021](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-021)).

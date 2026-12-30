# Production launch blockers

**Recommendation: NO-GO** (2026-12-30). The shop is public at avnnexora.com with ordering paused; no live payment or parcel has been proven, and 1 P0 and 9 P1 findings are open.

This is the only list of launch blockers. Do not keep another one. Numbers PROD-001 to PROD-079 are the former items L-01 to L-79; PROD-064 to PROD-069 were never used. PROD-080 and later were found in the review of 2026-12-17.

## Summary

| | Number |
| --- | --- |
| Findings in total | 113 |
| Open | 15 |
| Open P0 | 1 |
| Open P1 | 9 |
| Open P2 | 2 |
| Open P3 | 3 |
| Open, confirmed blockers | 9 |
| Open, potential blockers that need a check | 1 |
| Open, non-blocking improvements | 5 |
| Resolved | 98 |
| Readiness areas not verified | 1 of 19 |
| Readiness | 79% (15 of 19 areas pass) |

The percentage only shows progress. It never allows a launch: one open P0 or P1 is enough for NO-GO.

### Why NO-GO

1. The shop runs on its own domain, but it still uses test keys for payment and courier ([PROD-001](#prod-001), [PROD-022](#prod-022)). Ordering is paused with the flag `ordering_paused` since 2026-12-28.
2. No real payment, refund or parcel has gone through the system; a test order did on 2026-12-29, with test keys ([PROD-001](#prod-001), [PROD-003](#prod-003)). By the owner's order of work, test keys stay until the open findings are fixed; then comes one full test, and the live keys last ([every step](11-devops/FINAL_TEST_AND_LAUNCH.md)).
3. The published policy pages have no professional review, and the accountant has not said whether the shop may sell to other states before GST registration ([PROD-006](#prod-006)).

### What has to happen first

```mermaid
flowchart LR
    A[Accounts: mail, Cloudinary, courier, Razorpay live] --> B[Production on Oracle Cloud: done]
    B --> C[Worker, scanner, storage, mail]
    C --> D[Seller, stock, policy pages]
    D --> E[Live payment, parcel, refund]
    B --> F[Backups and alerts]
    G[Accountant and lawyer] --> D
    E --> H{Owner decides}
    F --> H
```

The launch becomes possible when no P0 or P1 is open **and** the owner has personally checked the live payment (PROD-001), the live refund (PROD-002) and the restore (PROD-008).

## What the words mean

| Priority | Meaning |
| --- | --- |
| P0 | Launch is impossible |
| P1 | Must be solved before launch |
| P2 | Solve soon after launch, or before the feature is used |
| P3 | Improvement |

**Confirmed blocker:** seen in the code, in a test or on staging. **Potential blocker requiring verification:** solved or likely fine, but it must be seen in production. **Non-blocking improvement:** does not stop the launch. **Resolved blocker:** fixed, with evidence; kept for the history.

**Blocked** means that we wait for an account, a server or an outside professional. **Open** means that work can start.

## Readiness checklist

| Area | Result | Evidence |
| --- | --- | --- |
| Application functionality | PASS | Main journeys work in tests; upload of a 3D file seen in a browser on the live shop 2026-12-28 ([PROD-117](#prod-117)); staff workflows ([PROD-081](#prod-081)) and role permissions ([PROD-080](#prod-080)) resolved on 2026-12-18 |
| Security | PASS | Tests for rights and access pass. The test secret in the public history has expired since 2026-12-30 ([PROD-024](#prod-024)) |
| Database integrity | PASS | Constraints, triggers and locks tested on PostgreSQL; `makemigrations --check` clean on 2026-12-17 |
| API reliability | PASS | Tests and local drills pass. Sentry checks the live API every minute; stopped and started again on 2026-12-29, it was back after 14 seconds without errors ([PROD-011](#prod-011)) |
| Frontend reliability | PASS | 271 unit tests, types and lint pass (2026-12-17). Browser journeys pass in CI in Chromium, Firefox and WebKit (2026-12-17); sign-in on the real address works in Safari on an iPhone and in Firefox (2026-12-30, [PROD-031](#prod-031)) |
| Authentication | PASS | Sign-in, two-step login and reset are covered by tests. Checked live in Safari and Firefox on 2026-12-30 ([PROD-031](#prod-031)) |
| Authorization | PASS | The API refuses by default, tested for every route. Django admin roles tested per role without superuser ([PROD-080](#prod-080)) on 2026-12-18 |
| Infrastructure | PASS | Checked 2026-12-29: all 9 services of the Oracle server run at avnnexora.com and api.avnnexora.com, `/readyz` answers 200. The live keys count under third-party integrations |
| Deployment | PASS | 2026-12-29 on the Oracle server: deploy, rollback and deploy again each took under 3 minutes, last `a8be5f6` ([PROD-010](#prod-010)). Going back over a changed database is not rehearsed there |
| Performance | NOT VERIFIED | Pages, the product list and the cart meet every target at 25 and at 50 visitors on the live server (2026-12-29); checkout under load not tested ([PROD-013](#prod-013)) |
| Monitoring | PASS | Sentry mails errors since 2026-12-26 and outages of the API since 2026-12-29 ([PROD-011](#prod-011)). Outages of a worker, the database, the queue and the payments are reported too, each seen on the live server by 2026-12-30 ([PROD-009](#prod-009)) |
| Logging | PASS | JSON logs without secrets, scanned on 2026-12-14 |
| Backup and disaster recovery | PASS | Backups every 4 hours since 2026-12-30 (before: nightly), restored and compared 2026-12-26; copies off the server since 2026-12-28, one restored from there; the owner keeps a copy of the server's `.env` since 2026-12-30. The owner read the result of the restore ([PROD-008](#prod-008)) |
| Data privacy | FAIL | Export and deletion workflow implemented ([PROD-091](#prod-091)); data-protection review still open ([PROD-007](#prod-007)) |
| Testing | PASS | All 11 CI jobs passed on commit `ef56d7a` on 2026-12-17 (run [50052152547](https://github.com/Anugula98/avn-nexora/actions/runs/50052152547)): backend, shop, browsers, build and scans. Load and live tests count under their own areas |
| Operational readiness | FAIL | Guides exist; no named people. The stock count matches the shelf since 2026-12-30 ([PROD-072](#prod-072)) |
| Domain, SSL, DNS | PASS | Checked from outside 2026-12-28: avnnexora.com and api.avnnexora.com answer over HTTPS, http redirects, HSTS is on |
| Email and notifications | PASS | Sign-up and password reset mails, and the 8 mails of the test order from payment to refund, arrived in real inboxes (2026-12-29, [PROD-004](#prod-004)) |
| Third-party integrations | FAIL | Test keys only: a test order was paid, sent and refunded on 2026-12-29; no live call to Razorpay or Delhivery by the app ([PROD-001](#prod-001), [PROD-003](#prod-003)) |

## Open findings

Sorted by priority. The responsible roles are proposals until the owner names people.

### P0: Launch is impossible

| ID | Finding | Classification | Status | Responsible |
| --- | --- | --- | --- | --- |
| [PROD-001](#prod-001) | No real payment has been taken | Confirmed blocker | Blocked | Owner |

### P1: Must be solved before launch

| ID | Finding | Classification | Status | Responsible |
| --- | --- | --- | --- | --- |
| [PROD-002](#prod-002) | No real refund has been made | Confirmed blocker | Blocked | Owner |
| [PROD-003](#prod-003) | The app has never booked a real parcel | Confirmed blocker | Blocked | Operations lead |
| [PROD-006](#prod-006) | No accountant or lawyer has checked the shop | Confirmed blocker | Blocked | Owner |
| [PROD-007](#prod-007) | No data-protection review | Confirmed blocker | Blocked | Owner |
| [PROD-013](#prod-013) | Capacity is unknown | Confirmed blocker | Open | Engineering lead |
| [PROD-014](#prod-014) | Nobody has used the shop with a keyboard or screen reader | Confirmed blocker | Open | QA lead |
| [PROD-022](#prod-022) | No live courier account | Confirmed blocker | Blocked | Operations lead |
| [PROD-037](#prod-037) | The live webhook must point to the right address | Potential blocker requiring verification | Open | Owner |
| [PROD-118](#prod-118) | Product pages do not name origin or manufacturer (filled in 2026-12-29; lawyer's yes pending) | Confirmed blocker | Open | Owner, lawyer |

### P2: Solve soon after launch, or before the feature is used

| ID | Finding | Classification | Status | Responsible |
| --- | --- | --- | --- | --- |
| [PROD-025](#prod-025) | Staging is incomplete (after the launch) | Non-blocking improvement | Open | Owner, engineering |
| [PROD-119](#prod-119) | Filaments have no photos | Non-blocking improvement | Open | Owner |

### P3: Improvement

| ID | Finding | Classification | Status | Responsible |
| --- | --- | --- | --- | --- |
| [PROD-018](#prod-018) | SMS is not built | Non-blocking improvement | Open | Product owner |
| [PROD-101](#prod-101) | Purchase test on WebKit iPad is unreliable on Windows | Non-blocking improvement | Open | Engineering |
| [PROD-116](#prod-116) | CI ignores a Pillow advisory that has no fix yet | Non-blocking improvement | Open | Engineering |

## Resolved findings

| ID | Finding | Priority | Note |
| --- | --- | --- | --- |
| [PROD-004](#prod-004) | No production email | P0 | Fixed 2026-12-29 |
| [PROD-005](#prod-005) | No production file storage | P0 | Fixed 2026-12-26 |
| [PROD-008](#prod-008) | No backups and no restore of real size | P1 | Fixed 2026-12-30 |
| [PROD-009](#prod-009) | Outages were not rehearsed on a server | P1 | Fixed 2026-12-30 |
| [PROD-010](#prod-010) | Rollback was not rehearsed on the server | P1 | Fixed 2026-12-29 |
| [PROD-011](#prod-011) | Alerts reach nobody | P1 | Fixed 2026-12-29 |
| [PROD-012](#prod-012) | Docker Compose cannot check 3D files | P2 | Fixed 2026-12-21 |
| [PROD-015](#prod-015) | One-time codes could be used twice | P2 | Fixed 2026-12-14 |
| [PROD-016](#prod-016) | Where do staff work? | P2 | What is still missing is [PROD-081](#prod-081) |
| [PROD-017](#prod-017) | Support by email is not connected | P2 | Decided 2026-12-29 |
| [PROD-019](#prod-019) | A test database was in git | P3 | Done 2026-12-11 |
| [PROD-020](#prod-020) | Two open choices for page speed | P3 | Decided 2026-12-29 |
| [PROD-021](#prod-021) | List of API routes was public | P3 | Fixed 2026-12-16 |
| [PROD-023](#prod-023) | The virus scanner was never tried for real | P1 | Fixed 2026-12-26 |
| [PROD-024](#prod-024) | A Razorpay test key is in the public git history | P1 | Fixed 2026-12-30 |
| [PROD-026](#prod-026) | No virus scanner service | P0 | Fixed 2026-12-26 |
| [PROD-027](#prod-027) | Mail provider not chosen | P0 | Fixed 2026-12-28 |
| [PROD-028](#prod-028) | Order emails were never sent | P1 | Fixed 2026-12-11 |
| [PROD-029](#prod-029) | Part refund closes the order as refunded | P2 | Fixed 2026-12-21 |
| [PROD-030](#prod-030) | No background worker | P0 | Fixed 2026-12-29 |
| [PROD-031](#prod-031) | Login in Safari and Firefox on the real address | P1 | Fixed 2026-12-30 |
| [PROD-032](#prod-032) | The API sleeps on the free plan | P1 | Fixed 2026-12-26 |
| [PROD-034](#prod-034) | Staff could type order and payment statuses | P1 | Fixed 2026-12-12. Other records: [PROD-085](#prod-085) |
| [PROD-033](#prod-033) | GST on delivery charges | P2 | Fixed 2026-12-30 |
| [PROD-035](#prod-035) | Which document for a refund without an invoice? | P2 | Fixed 2026-12-29 |
| [PROD-036](#prod-036) | A repeated refund could pay twice | P0 | Fixed 2026-12-13 |
| [PROD-038](#prod-038) | Cancelling did not refund | P0 | Fixed 2026-12-13 |
| [PROD-039](#prod-039) | Refund form looked failed after it had worked | P3 | Fixed 2026-12-13 |
| [PROD-040](#prod-040) | Cancelling did not stop the print | P1 | Fixed 2026-12-13 |
| [PROD-041](#prod-041) | A late message could undo a refund's status | P1 | Fixed 2026-12-13 |
| [PROD-042](#prod-042) | Any staff member could become a superuser | P0 | Fixed 2026-12-13. Merging tags is [PROD-106](#prod-106) |
| [PROD-043](#prod-043) | A payment message could be lost | P0 | Fixed 2026-12-13 |
| [PROD-044](#prod-044) | Gaps in invoice numbers | P1 | Fixed 2026-12-13 |
| [PROD-045](#prod-045) | Django version needs a yes | P3 | Decided 2026-12-21 |
| [PROD-046](#prod-046) | Financial year used world time | P2 | Fixed 2026-12-13 |
| [PROD-047](#prod-047) | Invoice numbers are too long for GST | P1 | Fixed 2026-12-26 |
| [PROD-048](#prod-048) | Company orders take no stock | P2 | Fixed 2026-12-21 |
| [PROD-049](#prod-049) | Stock in a blocked bin was sold | P2 | Fixed 2026-12-16 |
| [PROD-050](#prod-050) | No screen to receive supplier goods | P2 | Fixed 2026-12-21 |
| [PROD-051](#prod-051) | File limit of the production Cloudinary account | P1 | Fixed 2026-12-28 |
| [PROD-052](#prod-052) | Order emails were lost with Redis | P1 | Fixed 2026-12-16. Other mails: [PROD-097](#prod-097) |
| [PROD-053](#prod-053) | Company admins cannot add members | P3 | Decided 2026-12-21 |
| [PROD-054](#prod-054) | Invoice before payment | P2 | Fixed 2026-12-29 |
| [PROD-055](#prod-055) | Admin login skipped two-step login | P0 | Fixed 2026-12-14 |
| [PROD-056](#prod-056) | Courier requests were incomplete | P1 | Fixed 2026-12-15. The real proof is [PROD-003](#prod-003) |
| [PROD-057](#prod-057) | Choose where to deliver | P3 | Decided 2026-12-21 |
| [PROD-058](#prod-058) | No second confirmation email | P2 | Fixed 2026-12-15 |
| [PROD-059](#prod-059) | Production could start without email | P1 | Fixed 2026-12-15 |
| [PROD-060](#prod-060) | Production does not exist | P0 | Fixed 2026-12-29 |
| [PROD-061](#prod-061) | Visitor addresses in production | P1 | Fixed 2026-12-30 |
| [PROD-062](#prod-062) | Large 3D files in production | P1 | Fixed 2026-12-28 |
| [PROD-063](#prod-063) | Memory for checking 3D files | P1 | Measured on the production server 2026-12-22: 69% of the limit with two checks at once |
| [PROD-070](#prod-070) | Prices without GST in production | P1 | Fixed 2026-12-29 |
| [PROD-071](#prod-071) | Sample data in the shop | P2 | Fixed 2026-12-29 |
| [PROD-072](#prod-072) | Stock has not been counted | P1 | Fixed 2026-12-30 |
| [PROD-073](#prod-073) | Policy pages are missing | P1 | Fixed 2026-12-28 |
| [PROD-074](#prod-074) | Cloudinary address in production | P1 | Fixed 2026-12-28 |
| [PROD-075](#prod-075) | Seller details are placeholders | P0 | Fixed 2026-12-29 |
| [PROD-076](#prod-076) | Customer 3D files were never deleted | P1 | Fixed 2026-12-16. Needs the worker. Other files: [PROD-095](#prod-095) |
| [PROD-077](#prod-077) | Allowed returns were refused | P2 | Fixed 2026-12-16 |
| [PROD-078](#prod-078) | Who pays shipping for a warranty claim | P3 | Built 2026-12-16 |
| [PROD-079](#prod-079) | Policy pages could be imported only once | P2 | Fixed 2026-12-16. Content: [PROD-073](#prod-073) |
| [PROD-080](#prod-080) | Most roles cannot open their Django admin screens | P1 | Fixed 2026-12-18; narrowed 2026-12-20 |
| [PROD-081](#prod-081) | No screens for some staff and customer tasks | P1 | Fixed 2026-12-18 |
| [PROD-082](#prod-082) | Total of a converted company order lacks GST | P2 | Fixed 2026-12-21 |
| [PROD-083](#prod-083) | Exclusions of a coupon do nothing | P2 | Fixed 2026-12-20 |
| [PROD-084](#prod-084) | Missed ticket deadlines are not noticed | P2 | Fixed 2026-12-21 |
| [PROD-085](#prod-085) | Some statuses can be edited by hand | P2 | Fixed 2026-12-21 |
| [PROD-086](#prod-086) | Compose runs migrations at each start | P3 | Fixed 2026-12-21 |
| [PROD-087](#prod-087) | Guest token compared in a simple way | P3 | Fixed 2026-12-21 |
| [PROD-088](#prod-088) | Webhook secret has a fallback | P3 | Fixed 2026-12-21 |
| [PROD-089](#prod-089) | Unknown product address answers 200 | P2 | Checked 2026-12-21 |
| [PROD-090](#prod-090) | No lock file for Python | P2 | Fixed 2026-12-21 |
| [PROD-091](#prod-091) | Customers cannot delete or download their data | P1 | Fixed 2026-12-18 |
| [PROD-092](#prod-092) | Delivery price ignores the weight | P2 | Fixed 2026-12-20. The price steps and the unused table: [PROD-112](#prod-112) |
| [PROD-093](#prod-093) | Price lists, tiers and tax mappings do not reach the checkout | P2 | Fixed 2026-12-21 |
| [PROD-094](#prod-094) | Shipping opens after the first checked print | P2 | Fixed 2026-12-20 |
| [PROD-095](#prod-095) | Old data is never removed | P2 | Fixed 2026-12-29 |
| [PROD-096](#prod-096) | Compose for staging does not fit the code | P3 | Fixed 2026-12-21 |
| [PROD-097](#prod-097) | Some emails can be lost | P2 | Fixed 2026-12-21 |
| [PROD-098](#prod-098) | Files and lists that are out of date | P3 | Fixed 2026-12-21 |
| [PROD-099](#prod-099) | Personalised products have no price or payment | P2 | Fixed 2026-12-21 |
| [PROD-100](#prod-100) | Return period counts from the wrong day | P2 | Fixed 2026-12-20 |
| [PROD-102](#prod-102) | Cookies allow other sites in production | P3 | Fixed 2026-12-21 |
| [PROD-103](#prod-103) | No content security policy | P3 | Fixed 2026-12-22 |
| [PROD-104](#prod-104) | One person can create and approve a stock change | P3 | Fixed 2026-12-21 |
| [PROD-105](#prod-105) | Sender of a support email is not checked | P3 | Fixed 2026-12-21 |
| [PROD-106](#prod-106) | Any staff member may merge product tags | P3 | Fixed 2026-12-21 |
| [PROD-107](#prod-107) | 47 findings in the base images need a yes | P2 | Decided 2026-12-21 |
| [PROD-108](#prod-108) | Two flags are not in the list | P3 | Fixed 2026-12-21 |
| [PROD-109](#prod-109) | Old restore script is dangerous | P3 | Fixed 2026-12-21 |
| [PROD-110](#prod-110) | Warranty claim cannot point to a ticket | P3 | Fixed 2026-12-21 |
| [PROD-111](#prod-111) | Planned pages do not appear by themselves | P3 | Fixed 2026-12-21 |
| [PROD-112](#prod-112) | Delivery prices stop rising at 2 kg | P1 | Fixed 2026-12-22 |
| [PROD-113](#prod-113) | Company orders are cancelled after 30 minutes | P2 | Fixed 2026-12-21 |
| [PROD-114](#prod-114) | Bank payments are refunded outside the system | P3 | Fixed 2026-12-21 |
| [PROD-115](#prod-115) | Company invoice may leave out the GSTIN | P2 | Fixed 2026-12-21 |
| [PROD-117](#prod-117) | Browsers block the upload of 3D files | P1 | Fixed 2026-12-28 |

## Details

### PROD-001

| | |
| --- | --- |
| Title | No real payment has been taken |
| Priority | P0 |
| Category | Payments |
| Classification | Confirmed blocker |
| Description | The shop has only used Razorpay's test mode. Nobody has paid a live order. |
| Business impact | The shop may be unable to take money on the first day |
| Technical impact | Live keys, webhook address and secret are untested |
| Evidence | Test mode: 4 sandbox tests and one card payment on 2026-12-11; webhook on staging 2026-12-13 |
| Affected module | payments |
| Affected file paths | `backend/integrations/payment.py`, `backend/payments/services.py` |
| Root cause | Live mode is not activated |
| Recommended resolution | Enter live keys, create the live webhook with its own secret, pay one small order per payment method |
| Dependencies | [PROD-060](#prod-060), [PROD-030](#prod-030) |
| Required testing | [TC-101](10-testing/TEST_CASES.md) |
| Acceptance criteria | A live order is paid, has an invoice and an email, and the daily comparison shows no difference |
| Responsible role | Owner |
| Status | Blocked |
| Resolution notes | The owner checks this personally 2026-12-28: the production server still has Razorpay test keys (`avn.W005`). |

### PROD-002

| | |
| --- | --- |
| Title | No real refund has been made |
| Priority | P1 |
| Category | Payments |
| Classification | Confirmed blocker |
| Description | Refunds ran with the fake provider and in test mode only. |
| Business impact | Customers may wait for their money |
| Technical impact | A refund can fail for reasons of the live account, such as too little balance |
| Evidence | Part refund in test mode 2026-12-11; full refund on staging 2026-12-13 (test mode) |
| Affected module | payments, returns |
| Affected file paths | `backend/payments/services.py`, `backend/returns/services.py` |
| Root cause | Needs a live payment first |
| Recommended resolution | Cancel one paid order; return another with a part refund |
| Dependencies | [PROD-001](#prod-001), [PROD-003](#prod-003) |
| Required testing | [TC-102](10-testing/TEST_CASES.md) |
| Acceptance criteria | Money arrives at the bank, both credit notes exist, stock and order status are right |
| Responsible role | Owner |
| Status | Blocked |
| Resolution notes | The owner checks this personally |

### PROD-003

| | |
| --- | --- |
| Title | The app has never booked a real parcel |
| Priority | P1 |
| Category | Shipping |
| Classification | Confirmed blocker |
| Description | Delhivery requests were tested only against a stand-in. One booking was made by hand in Delhivery's portal. |
| Business impact | Orders cannot be sent if the first real call fails |
| Technical impact | Address format, key and lookup after a lost answer are unproved |
| Evidence | `shipping/tests/test_delhivery.py`; portal booking 2026-12-15; Delhivery staging pin-code check (`HTTP 200`) & Vercel/Render checkout session E2E (`201`) 2026-12-18 |
| Affected module | shipping |
| Affected file paths | `backend/integrations/shipping.py` |
| Root cause | Delhivery gives no test key for our server |
| Recommended resolution | Set the live key and pickup name, then send one order to your own address and return it, before the shop opens |
| Dependencies | [PROD-060](#prod-060), [PROD-022](#prod-022) |
| Required testing | [TC-103](10-testing/TEST_CASES.md) |
| Acceptance criteria | The tracking number exists at Delhivery, the order becomes delivered by itself, the return is collected |
| Responsible role | Operations lead |
| Status | Blocked |
| Resolution notes | 2026-12-18: Delhivery test (staging) API (`DELHIVERY_TEST_MODE=true`, pickup `AVNNEXORAB2C-B2C`) configured in `.env` and verified against `staging-express.delhivery.com` (`HTTP 200`). Live E2E storefront (`https://avn-nexora-vo5q.vercel.app/`) -> PDP -> Cart -> Checkout (`POST /api/v1/checkout/sessions/` `201`, shipping ₹99 / 3 days) passed in Chrome against `https://avn-nexora-backend.onrender.com` (paused before Razorpay payment). Live parcel booking still requires live courier key/wallet (`PROD-022`). 2026-12-29, test order on the live shop with Delhivery's staging: the app booked a parcel and got a tracking number, with the box and weight of the products (21x21x15 cm, 1,657 g). *Delivered* was set by hand. Staging refused the return pickup (*Package type Pickup not serviceable*), so the return was approved in a one-off run with the stand-in courier. Since then staff can approve a return that the customer sends back. Still open: a real parcel with the live key, *delivered* by itself, and a real return pickup. |

### PROD-004

| | |
| --- | --- |
| Title | No production email |
| Priority | P0 |
| Category | Email |
| Classification | Resolved blocker |
| Description | No mail provider is set up, and the domain has no SPF, DKIM or DMARC for it. |
| Business impact | Nobody can confirm an account or gets an invoice |
| Technical impact | Production does not start without a mail server (`avn.E004`) |
| Evidence | Local mail catcher 2026-12-15; Gmail login accepted mails 2026-12-16 |
| Affected module | notifications, accounts |
| Affected file paths | `backend/config/settings/production.py`, `backend/common/checks.py` |
| Root cause | Provider not chosen |
| Recommended resolution | Choose a provider with port 587, set the six mail settings on API and worker, add the DNS records |
| Dependencies | [PROD-027](#prod-027) |
| Required testing | Sign up, reset the password and pay an order with a real address |
| Acceptance criteria | Sign-up, reset, payment and invoice mails arrive in a real inbox, not in spam |
| Responsible role | Infrastructure lead |
| Status | Resolved |
| Resolution notes | The owner arranges this (2026-12-15) 2026-12-28: MX, SPF, DKIM and DMARC of avnnexora.com are in public DNS (Hostinger). Still open: proof that the mails arrive. The server uses this mailbox since 2026-12-28 (`smtp.hostinger.com`, port 587). 2026-12-29: the DNS records answer as expected; the sign-up and password reset mails arrived in the owner's inbox. Still open: the payment and invoice mails, with the test order. 2026-12-29: for the test order, all 8 mails from payment to refund, the invoice mail included, were accepted by the mail server, and the owner confirmed the same day that they arrived. Whether any was in spam was not said. |

### PROD-005

| | |
| --- | --- |
| Title | No production file storage |
| Priority | P0 |
| Category | Infrastructure |
| Classification | Resolved blocker |
| Description | Render empties its disks at every deploy. Without Cloudinary all uploads disappear. |
| Business impact | Lost customer files and pictures |
| Technical impact | Private files and pictures go to the local disk |
| Evidence | Default storage in `backend/config/settings/base.py`; staging uses Cloudinary since 2026-12-16 |
| Affected module | media_master, printing, invoices |
| Affected file paths | `backend/common/cloudinary_storage.py`, `backend/printing/storage.py` |
| Root cause | No production account |
| Recommended resolution | Create the account and own keys; set `CLOUDINARY_URL` and a folder prefix |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | Upload a picture and a 3D model, deploy again, open both |
| Acceptance criteria | Both files open after the second deploy |
| Responsible role | Infrastructure lead |
| Status | Resolved |
| Resolution notes | 2026-12-26, Oracle server: uploads are on Docker volumes, not on a disk that a deploy empties, and are in the nightly backup. The two 3D files uploaded on 2026-12-22 have the same checksums after 9 deploys. Cloudinary is only needed again if the shop moves to Render |

### PROD-006

| | |
| --- | --- |
| Title | No accountant or lawyer has checked the shop |
| Priority | P1 |
| Category | Legal |
| Classification | Confirmed blocker |
| Description | Tax setup, invoice layout and policy pages were written without a professional review. |
| Business impact | Fines, void terms, wrong tax |
| Technical impact | Changes may be needed in the invoice and the checkout |
| Evidence | No signed review exists |
| Affected module | invoices, tax, cms |
| Affected file paths | `backend/invoices/`, `data/avn_nexora_policy_pages.csv` |
| Root cause | Work for outside professionals |
| Recommended resolution | Give both the [compliance checklist](14-compliance/COMPLIANCE_CHECKLIST.md) |
| Dependencies | [PROD-075](#prod-075), [PROD-073](#prod-073) |
| Required testing | Review of real documents from staging |
| Acceptance criteria | Both checklists are signed with name and date |
| Responsible role | Owner |
| Status | Blocked |
| Resolution notes | 2026-12-29: the owner sells with the PAN until there is a GSTIN. 2026-12-29, decision of the owner: GST registration follows after the launch and is no condition for it; until then the invoice shows the PAN. The accountant advises on the timing, also for sales to other states. 2026-12-30: the owner published the 2027 texts of terms, privacy, shipping, returns and warranty after a check by Claude against the code and published summaries of the rules, which is no legal advice. The E-Commerce Rules as amended also ask every shop, from 1 January 2027, for a yearly self-audit on dark patterns with a certificate on show, and for partnership with the National Consumer Helpline; both are missing, and the *Fair Shopping Declaration* stays a draft until then. Still open: a review of the policy pages and the invoice by professionals. 2026-12-30: questions for the accountant and the lawyer and the application to the helpline are written and with the owner; no answer yet. **First question to the accountant:** section 24 of the CGST Act generally asks for registration before selling taxable goods to other states, whatever the turnover. If that applies, the owner registers before the launch or sells inside Karnataka only until then; this may change the decision of 2026-12-29 |

### PROD-007

| | |
| --- | --- |
| Title | No data-protection review |
| Priority | P1 |
| Category | Data privacy |
| Classification | Confirmed blocker |
| Description | Notice, retention, providers and requests of customers were not reviewed under the DPDP Act 2023. |
| Business impact | Legal risk |
| Technical impact | Deletion and export are missing ([PROD-091](#prod-091)) |
| Evidence | No review exists |
| Affected module | accounts |
| Affected file paths | [Data privacy](14-compliance/DATA_PRIVACY.md) |
| Root cause | Work for a lawyer |
| Recommended resolution | Review, decide the periods, then build what is missing |
| Dependencies | [PROD-091](#prod-091), [PROD-095](#prod-095) |
| Required testing | Review |
| Acceptance criteria | Periods and privacy page are approved |
| Responsible role | Owner |
| Status | Blocked |
| Resolution notes | — |

### PROD-008

| | |
| --- | --- |
| Title | No backups and no restore of real size |
| Priority | P1 |
| Category | Backup |
| Classification | Resolved blocker |
| Description | No scheduled backup exists for production. |
| Business impact | All orders could be lost |
| Technical impact | Target is 15 minutes of data loss and 1 hour to restore; nothing provides it |
| Evidence | Local drill PASS 2026-12-14 with demo data: `docs/a4_evidence/restore_drill_report.json` |
| Affected module | database |
| Affected file paths | `scripts/ops/restore_drill.py` |
| Root cause | Production database does not exist |
| Recommended resolution | Choose a Neon plan with point-in-time restore for at least 7 days; restore once and compare |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | [TC-109](10-testing/TEST_CASES.md) |
| Acceptance criteria | A restore from an hour ago was compared and the owner read the result |
| Responsible role | Infrastructure lead |
| Status | Resolved |
| Resolution notes | The owner checks this personally. 2026-12-26, Oracle server: the newest nightly backup was restored into a throwaway database in 16 s; all 223 tables had the same row counts as the live one. 2026-12-28: backups run nightly and before each deploy, and are copied to a private Oracle bucket ([runbook, section 9](11-devops/ORACLE_SERVER_RUNBOOK.md)); the first copy was downloaded and equals the original. 2026-12-29: the copy `db-20261228T173851Z` was downloaded from the bucket and restored into a throwaway database in 10 s without errors. 2026-12-30: the owner stored a copy of the server's `.env` in their password manager; it must be renewed after every change, also with the live keys. Same day: the owner read the result of the restore and chose a backup every 4 hours instead of once a night. Changed on the live server at 07:17 UTC; the test run succeeded and its copy is in the bucket. So up to 4 hours of data can be lost, not the 15 minutes first aimed at. 2026-12-29: Sentry is to mail when no backup has succeeded for 30 hours (`9481e42`); 2026-12-30: that message could not reach Sentry, see [PROD-009](#prod-009) |

### PROD-009

| | |
| --- | --- |
| Title | Outages were not rehearsed on a server |
| Priority | P1 |
| Category | Reliability |
| Classification | Resolved blocker |
| Description | Drills ran only on a developer PC. |
| Business impact | Longer outages |
| Technical impact | Alerts and recovery on Render are unproved |
| Evidence | Local drills PASS: `docs/a4_evidence/outage_drill_report.json` |
| Affected module | all |
| Affected file paths | `scripts/ops/drill_stack.py` |
| Root cause | Staging has no worker and no alerts |
| Recommended resolution | Repeat the drills on staging |
| Dependencies | [PROD-030](#prod-030), [PROD-011](#prod-011) |
| Required testing | Drills for database, payment and queue |
| Acceptance criteria | Each outage raised an alert that reached a person, and the shop recovered |
| Responsible role | Infrastructure lead |
| Status | Resolved |
| Resolution notes | 2026-12-29: a stop of the backend was rehearsed on the live server ([PROD-011](#prod-011)). Still open: the database, the queue and the payments. Sentry's check sees only the API, the database and the cache, so the scheduler and both workers now give a sign of life every 5 minutes, and Sentry mails when it stops (`common/tests/test_workers_alive.py`). 2026-12-29, live server: the main worker was stopped at 13:59:49 UTC, Sentry reported it at 14:09, the worker ran again at 14:12:53 and finished all waiting jobs within 40 seconds without an error; both emails reached the owner, and the shop stayed open. Found while preparing the payment outage: when Razorpay did not answer or refused the keys, and when webhooks were refused, only the Prometheus counters knew, and the server has no Prometheus. Now Sentry is told (`payments/tests/test_payment_alarms.py`), with the next deploy. 2026-12-29, live server, database stopped from 17:17:38 to 17:22:37 UTC: the shop said that it is not available right now, each request got its answer within 0.3 s, Sentry reported it in the third minute, and the API was ready 2 s after the start. Queue stopped from 17:24:16 to 17:29:17 UTC: browsing and adding to the cart went on at normal speed, the API was ready at once, and both workers were connected again within 30 s. In both cases all jobs ran again by themselves, and the owner received all four emails (two outages, two recoveries). 2026-12-30, live server, Razorpay unreachable for the API from 20:05:19 to 20:07:28 UTC (2026-12-29): the customer read *The order was saved. Retry to reopen payment*, at once, and Razorpay was in use again without a restart. **But the alarm stood only in the server's log.** Version 3 of the Sentry package reports no log errors unless told to, so none of the shop's own alarms (payments, webhooks, courier, missing backup, refunds) could reach anybody; the uptime check, the worker monitor and crashes did. It also copied ordinary log lines to Sentry. Both are corrected (`common/tests/test_outages.py`). 2026-12-30, live server with the correction (`51e717e`), Razorpay unreachable from 06:04:32 to 06:07:09 UTC: the customer read the same message, the alarm was in Sentry within a minute and its email reached the owner; then the same order was paid without a restart, with invoice and three emails. All outages are rehearsed: API, worker, database, queue and payments |

### PROD-010

| | |
| --- | --- |
| Title | Rollback was not rehearsed on the server |
| Priority | P1 |
| Category | Deployment |
| Classification | Resolved blocker |
| Description | Rolling back ran only locally until 2026-12-29. |
| Business impact | A bad release stays online longer |
| Technical impact | — |
| Evidence | Oracle server: workflow run [52473159468](https://github.com/Anugula98/avn-nexora/actions/runs/52473159468). Local rehearsal PASS in 17 s: `docs/a4_evidence/rollback_rehearsal.json` |
| Affected module | all |
| Affected file paths | `scripts/ops/rollback_rehearsal.py` |
| Root cause | Not tried before |
| Recommended resolution | Deploy, roll back and go forward once |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | [TC-108](10-testing/TEST_CASES.md) |
| Acceptance criteria | Rollback and return worked within 10 minutes |
| Responsible role | Infrastructure lead |
| Status | Resolved |
| Resolution notes | 2026-12-29, Oracle server, with ordering paused: *Deploy* put `fc3e835` live in 2 min 20 s, then *Rollback* with an empty box brought back `36b0612` in 1 min 7 s. Afterwards all 9 services ran, `/readyz` answered 200, and the main shop pages, the product list and the admin login opened. There were no migrations between the two versions, so going back over a changed database is not covered. Then *Deploy* put `a8be5f6` live in 1 min 29 s, with the same checks passing ([run](https://github.com/Anugula98/avn-nexora/actions/runs/52476754118)) |

### PROD-011

| | |
| --- | --- |
| Title | Alerts reach nobody |
| Priority | P1 |
| Category | Monitoring |
| Classification | Resolved blocker |
| Description | 15 alert rules exist, but no Prometheus, no routing and no Sentry project. |
| Business impact | Failures are noticed by customers first |
| Technical impact | Errors are only in the log |
| Evidence | `infrastructure/observability/` has no routing; `SENTRY_DSN` is empty |
| Affected module | common |
| Affected file paths | `infrastructure/observability/prometheus-alerts.yml`, `backend/config/sentry.py` |
| Root cause | No monitoring host and no on-call person |
| Recommended resolution | Create a Sentry project with mail alerts and an outside check of `/readyz` every minute; later Prometheus |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | Cause a test error and stop the API |
| Acceptance criteria | A person got both messages within 5 minutes |
| Responsible role | Infrastructure lead |
| Status | Resolved |
| Resolution notes | 2026-12-26: `SENTRY_DSN` is set on the Oracle server; a test error from the API reached Sentry and the owner's inbox, without customer data. The shop reports errors from the visitor's browser and from its own server since the same day (`frontend/src/lib/reportError.ts`). The 3D file checker has no way out to the internet, so its errors stay in the server's logs. 2026-12-29: Sentry checks `https://api.avnnexora.com/readyz` every minute and mails the owner after 3 failed checks in a row, on every new outage, and when it works again; a test notification reached the owner's inbox. Same day, with the owner's yes: the backend was stopped at 09:46:57 UTC, Sentry reported the outage about 2.5 minutes later, the backend was started at 09:50:18 and answered again after 14 seconds; both mails, down and working again, reached the owner in time. Not covered: a stopped worker or queue ([PROD-009](#prod-009)) |

### PROD-012

| | |
| --- | --- |
| Title | Docker Compose cannot check 3D files |
| Priority | P2 |
| Category | Infrastructure |
| Classification | Resolved blocker |
| Description | The analysis worker has no access to uploaded files, neither on disk nor at Cloudinary. The API has no volume for uploads. |
| Business impact | None on Render; custom print fails for anyone who runs Compose |
| Technical impact | No shared volume; isolated network |
| Evidence | Read in `docker-compose.yml`; not run |
| Affected module | printing |
| Affected file paths | `docker-compose.yml` |
| Root cause | The design isolated the worker but gave it no file access |
| Recommended resolution | Shared read-only volume, or allow access to Cloudinary only |
| Dependencies | — |
| Required testing | Upload a file in Compose |
| Acceptance criteria | Check ends with *ok*, and files survive a new container |
| Responsible role | Engineering lead |
| Status | Resolved |
| Resolution notes | 2026-12-21: checked in Docker Compose on the working PC. A 20 mm test cube uploaded through the API was checked by the analysis worker from the shared volume (*ok*, 8,000 mm³); after the API container was recreated the same file downloaded whole (684 bytes). The analysis worker cannot reach the internet (network unreachable) or the API, and cannot write to the uploads (read-only file system). |

### PROD-013

| | |
| --- | --- |
| Title | Capacity is unknown |
| Priority | P1 |
| Category | Performance |
| Classification | Confirmed blocker |
| Description | No load test ran on a server like production. |
| Business impact | The shop may be slow or down in a campaign |
| Technical impact | 12 requests at once in the production plan |
| Evidence | F3 figures come from a Windows PC: `docs/f3_baseline/` |
| Affected module | all |
| Affected file paths | `render.production.yaml`, `scripts/load/locustfile.py` |
| Root cause | No suitable environment |
| Recommended resolution | Load test on staging with the production plan |
| Dependencies | [PROD-030](#prod-030), [PROD-032](#prod-032) |
| Required testing | [Performance testing](10-testing/PERFORMANCE_TESTING.md) |
| Acceptance criteria | 95% under the targets at the expected number of visitors, under 1% errors |
| Responsible role | Engineering lead |
| Status | Open |
| Resolution notes | 2026-12-26, Oracle server (2 cores), from a home connection, reading pages and the public API: first run, 919 requests: no errors, 95% within 0.8 s for pages and 1.2 s for the API at 25 visitors. Second run the same day, where each visitor kept the connection open as a browser does, 703 requests: no errors, 95% within 0.17 s at 25 visitors, inside the target of 300 ms ([NFR-001](02-product/NON_FUNCTIONAL_REQUIREMENTS.md)). 2026-12-27, cart and checkout on a Windows PC: stock, orders and invoices stayed correct, but carts with several products block each other in the database and up to 15% of orders failed at 120 visitors; the buyer of the last piece is told it is out of stock ([figures](10-testing/PERFORMANCE_TESTING.md#measured)). 2026-12-28: both fixed, and the same test ran without a failed order (`backend/checkout/tests/test_checkout_under_load.py`). 2026-12-29, live server, 50 visitors for 2 minutes: 4,635 requests without an error; pages and the cart inside the targets, the product list (455 ms) and adding to the cart (550 ms) over them ([figures](10-testing/PERFORMANCE_TESTING.md#measured)). The owner expects about 25 visitors at once: with 25, 2,465 requests without an error and every target met (product list 134 ms, add to cart 170 ms). Still open: checkout under load on the server, as part of the final end-to-end test. 2026-12-29: the cart, the order and the product page asked the database again for every item or colour; now they ask once (`cart/tests/test_query_count.py`). Measured again at 50 visitors with that change live: no errors, but the processor was full and the product list (918 ms), the cart (649 ms) and adding to it (790 ms) were slower than before; the reason for the difference is not known. The product list is now kept for 30 seconds for visitors who are not signed in (`catalog/tests/test_product_list_cache.py`). Measured with that live (`c32f220`), 2026-12-29: at 25 visitors product list 47 ms, cart 96 ms, add to cart 134 ms; at 50 visitors 71, 201 and 308 ms, no errors in 7,291 requests, every target met. The checkout was then read closely: customers waited up to 30 seconds for a silent courier, and twelve of them would have stopped the shop for everyone. Now it is about 8 seconds for the first and nothing for those after (`shipping/tests/test_delhivery.py`), and the summary asks the database no more often for five products than for one (`checkout/tests/test_checkout_query_count.py`). Only the checkout under load is left, as part of the final test |

### PROD-014

| | |
| --- | --- |
| Title | Nobody has used the shop with a keyboard or screen reader |
| Priority | P1 |
| Category | Accessibility |
| Classification | Confirmed blocker |
| Description | Only automatic checks ran. |
| Business impact | Customers may be unable to buy |
| Technical impact | Tools find only a part of the problems |
| Evidence | axe: 0 findings; Lighthouse 100 (2026-12-14) |
| Affected module | storefront |
| Affected file paths | `frontend/src/` |
| Root cause | Not done yet |
| Recommended resolution | Keyboard and NVDA or TalkBack through a full purchase |
| Dependencies | — |
| Required testing | [TC-106](10-testing/TEST_CASES.md) |
| Acceptance criteria | A purchase works with both; serious problems are fixed |
| Responsible role | QA lead |
| Status | Open |
| Resolution notes | 2026-12-26: a script pressed Tab through 12 live pages, on a desktop and a phone size, up to 110 stops a page, and ran axe. Fixed: on phones the buy bar hid *Notify me*; products and tabs in rows that scroll sideways stayed partly off the screen; the text of sold-out colours ran together. 2026-12-29: the live product page and cart were used with the keyboard only. Fixed: *Add to cart* and other working buttons lost the focus, and messages read out the SKU instead of the product. A browser test now buys as a guest with the keyboard alone, up to the test payment (`frontend/e2e/keyboard_purchase.spec.ts`). Still open: a person buys something with the keyboard, then with NVDA or TalkBack (needs ordering switched on) |

### PROD-015

| | |
| --- | --- |
| Title | One-time codes could be used twice |
| Priority | P2 |
| Category | Security |
| Classification | Resolved blocker |
| Description | A code worked again for about 90 seconds. |
| Business impact | Misuse of a seen code |
| Technical impact | No record of used codes |
| Evidence | `accounts/tests/test_totp_single_use.py` |
| Affected module | accounts |
| Affected file paths | `backend/accounts/two_step.py` |
| Root cause | Last step was not stored |
| Recommended resolution | Each code works once |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Second use is refused |
| Responsible role | Engineering lead |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-14 |

### PROD-016

| | |
| --- | --- |
| Title | Where do staff work? |
| Priority | P2 |
| Category | Product |
| Classification | Resolved blocker |
| Description | Staff had no screens for several tasks. |
| Business impact | — |
| Technical impact | — |
| Evidence | Owner decision 2026-12-12 |
| Affected module | returns, support, b2b |
| Affected file paths | `backend/returns/admin.py` |
| Root cause | Open decision |
| Recommended resolution | Staff work in Django admin |
| Dependencies | — |
| Required testing | — |
| Acceptance criteria | Decision is written down |
| Responsible role | Product owner |
| Status | Resolved |
| Resolution notes | What is still missing is [PROD-081](#prod-081) |

### PROD-017

| | |
| --- | --- |
| Title | Support by email is not connected |
| Priority | P2 |
| Category | Email |
| Classification | Resolved blocker |
| Description | Replies to ticket mails go nowhere. |
| Business impact | Customers believe they answered |
| Technical impact | Provider routing and the shared secret are missing |
| Evidence | API tested: `support/tests/test_inbound_secret_setting.py` |
| Affected module | support |
| Affected file paths | `backend/support/views.py` |
| Root cause | Needs the mail provider |
| Recommended resolution | Set the secret and route incoming mail |
| Dependencies | [PROD-004](#prod-004) |
| Required testing | Reply to a ticket mail |
| Acceptance criteria | The reply appears in the ticket |
| Responsible role | Support lead |
| Status | Resolved |
| Resolution notes | Until then, mails must not invite replies. 2026-12-29, decision of the owner: replies go to the mailbox info@avnnexora.com and staff answer from there. Every mail to a customer, ticket mails too, carries that address as its reply address (`notifications/services.py`, `send_email`); the live shop shows the same address. The way into the ticket itself stays built and unused |

### PROD-018

| | |
| --- | --- |
| Title | SMS is not built |
| Priority | P3 |
| Category | Product |
| Classification | Non-blocking improvement |
| Description | Only a class that sends nothing exists. |
| Business impact | No SMS about parcels |
| Technical impact | `NullSMSProvider` |
| Evidence | `backend/integrations/sms.py` |
| Affected module | notifications |
| Affected file paths | `backend/integrations/sms.py` |
| Root cause | No decision |
| Recommended resolution | Decide; in India it needs DLT registration |
| Dependencies | — |
| Required testing | — |
| Acceptance criteria | A decision is written down |
| Responsible role | Product owner |
| Status | Open |
| Resolution notes | Not needed for launch. 2026-12-29, owner: launch with email only; SMS may follow after the launch and stays in this list |

### PROD-019

| | |
| --- | --- |
| Title | A test database was in git |
| Priority | P3 |
| Category | Repository |
| Classification | Resolved blocker |
| Description | `db_manual_test.sqlite3` was tracked. |
| Business impact | — |
| Technical impact | Test data only |
| Evidence | F4 security pass |
| Affected module | — |
| Affected file paths | `.gitignore` |
| Root cause | Committed by mistake |
| Recommended resolution | Removed; `*.sqlite3` is ignored |
| Dependencies | — |
| Required testing | — |
| Acceptance criteria | File is gone |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | Done 2026-12-11 |

### PROD-020

| | |
| --- | --- |
| Title | Two open choices for page speed |
| Priority | P3 |
| Category | Performance |
| Classification | Resolved blocker |
| Description | Keep `experimental.inlineCss`? Cache product pages longer? |
| Business impact | Small |
| Technical impact | — |
| Evidence | F3 report |
| Affected module | storefront |
| Affected file paths | `frontend/next.config.ts` |
| Root cause | Not decided |
| Recommended resolution | Decide after the load test |
| Dependencies | [PROD-013](#prod-013) |
| Required testing | Lighthouse |
| Acceptance criteria | A decision is written down |
| Responsible role | Engineering lead |
| Status | Resolved |
| Resolution notes | 2026-12-29, decided after the load test: both stay as they are. At 25 and 50 visitors the product page answered 95% of requests within 110 and 216 ms, so a longer cache would only make prices and stock older; `inlineCss` stays, because it removed the request that held up the first view on phones (`docs/F3_REPORT.md`) |

### PROD-021

| | |
| --- | --- |
| Title | List of API routes was public |
| Priority | P3 |
| Category | Security |
| Classification | Resolved blocker |
| Description | `/api/docs/` and `/api/schema/` were open. |
| Business impact | — |
| Technical impact | Helps attackers a little |
| Evidence | `common/tests/test_api_docs_setting.py` |
| Affected module | common |
| Affected file paths | `backend/config/settings/production.py` |
| Root cause | Default was on |
| Recommended resolution | Production answers 404 |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | 404 in production |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-16 |

### PROD-022

| | |
| --- | --- |
| Title | No live courier account |
| Priority | P1 |
| Category | Shipping |
| Classification | Confirmed blocker |
| Description | Delhivery was chosen (2026-12-15), but the live key is missing. |
| Business impact | Nothing can be sent |
| Technical impact | Production does not start without it (`avn.E003`) |
| Evidence | Start-up check |
| Affected module | shipping |
| Affected file paths | `backend/common/checks.py` |
| Root cause | Account work |
| Recommended resolution | Get the live key, register the pickup address, ask for a daily pickup, top up the wallet |
| Dependencies | — |
| Required testing | `check --deploy` |
| Acceptance criteria | No `avn.E003` |
| Responsible role | Operations lead |
| Status | Blocked |
| Resolution notes | 2026-12-28: the production server still uses the fake courier (`avn.W003`) and Delhivery's test mode. 2026-12-29: Delhivery's test system refused 5 of 18 tried PIN codes, all large cities (560001, 110001, 500001, 122001, 682001). Check these again with the live key before launch |

### PROD-023

| | |
| --- | --- |
| Title | The virus scanner was never tried for real |
| Priority | P1 |
| Category | Security |
| Classification | Resolved blocker |
| Description | Tests use a stand-in. |
| Business impact | Harmful files could reach staff |
| Technical impact | Unknown behaviour of the real scanner |
| Evidence | `printing/tests/test_printing_analysis.py` |
| Affected module | printing |
| Affected file paths | `backend/printing/scanner.py` |
| Root cause | No scanner is running |
| Recommended resolution | Run the test command of [production on Render](11-devops/PRODUCTION_RENDER.md) |
| Dependencies | [PROD-026](#prod-026) |
| Required testing | Command with the EICAR pattern |
| Acceptance criteria | First line `clean=False`, second `clean=True` |
| Responsible role | Infrastructure lead |
| Status | Resolved |
| Resolution notes | 2026-12-26, Oracle server, from the analysis worker: the EICAR text gives `clean=False` (`Eicar-Test-Signature`), a harmless text `clean=True`. An STL carrying EICAR was quarantined on 2026-12-22 ([PROD-062](#prod-062)) |

### PROD-024

| | |
| --- | --- |
| Title | A Razorpay test key is in the public git history |
| Priority | P1 |
| Category | Security |
| Classification | Resolved blocker |
| Description | The test key and its secret were committed before F4 and removed from the files later. |
| Business impact | Strangers can use the test account |
| Technical impact | No live key was exposed |
| Evidence | [Security findings](09-security/SECURITY_FINDINGS.md), S-F4-15 and S-A5-05 |
| Affected module | payments |
| Affected file paths | git history |
| Root cause | Keys were written into settings |
| Recommended resolution | Regenerate the secret in Razorpay's test mode; update `.env` and staging |
| Dependencies | — |
| Required testing | Old key is refused |
| Acceptance criteria | The old secret no longer works |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | The value is not repeated here. 2026-12-30: the owner rotated the secret of the key ending in `qaFt`; Razorpay lists the old one as expired, and the server runs with the new one ([steps](11-devops/RAZORPAY_STEPS.md)). The second key in the history, ending in `3pVA`, stood only in an old document (2026-12-08). The owner has no other Razorpay account, and this one lists `qaFt` as its only key, so there is nothing left to rotate. Whether `3pVA` was ever a working key is not known. The same night a test order on the live shop was paid with the new secret: payment confirmed, all three webhooks accepted, invoice made and three emails sent within 7 s, no errors |

### PROD-025

| | |
| --- | --- |
| Title | Staging is incomplete |
| Priority | P2 |
| Category | Infrastructure |
| Classification | Non-blocking improvement |
| Description | The shop and API run on Render, but without worker, real mail, scanner and courier. |
| Business impact | Problems show up only in production |
| Technical impact | Jobs never run there |
| Evidence | Checks from outside 2026-12-11 to 2026-12-16 |
| Affected module | all |
| Affected file paths | `render.yaml` |
| Root cause | Services were created by hand |
| Recommended resolution | Add the worker; align the settings with `render.yaml` |
| Dependencies | [PROD-030](#prod-030) |
| Required testing | Walkthrough in [staging on Render](11-devops/STAGING_RENDER.md) |
| Acceptance criteria | An order on staging gets its invoice by itself |
| Responsible role | Owner, engineering |
| Status | Open |
| Resolution notes | 2026-12-18: Full staging E2E passed in Chrome (`https://avn-nexora-vo5q.vercel.app/` → `https://avn-nexora-backend.onrender.com`): Storefront → PDP → Cart → Checkout (`POST /api/v1/checkout/sessions/` `201`) → Confirm (`200`, after initial >30s warmup timeouts) → Razorpay test payment (`pay_UDRX9JFigSTc3h`) → Order `AVN-20261218-C640B2FB` (`Paid`, `₹1,297`) visible on `/tracking` and `/orders/AVN-20261218-C640B2FB`. Delhivery test API configured (`AVNNEXORAB2C-B2C`). Still open for background worker (invoice generation), virus scanner, and mail on staging. 2026-12-29: production runs on the Oracle server, so this copy is only a test copy. It is still public, takes test payments, and names its own address as the official one to search engines, so customers can land there. 2026-12-29, decision of the owner: the copies stay, with a new job: branch `release/dev` on Render for development, `release/staging` on Vercel for staging, `main` on the Oracle server for production; more security and branch rules follow once the open findings are fixed. Both branches exist since 2026-12-30, made from `main`; no host builds from them yet. So that nobody takes a copy for the shop, a shop on an address of Render or Vercel now says that it is a test shop, links to avnnexora.com, and asks search engines to leave it out (`frontend/src/__tests__/test_site.test.tsx`). Seen on 2026-12-30: the shop on Render shows the notice and sends `X-Robots-Tag: noindex, nofollow`; the Vercel address only forwards to it. Still open: point each host at its branch, and give staging what the next sentence says. Vercel can only serve the shop itself: staging also needs an API with a database and worker of its own 2026-12-30, decision of the owner: the full staging setup follows after the launch, so P1 became P2. The full test before the launch runs on the Oracle server with test keys and does not need staging |

### PROD-026

| | |
| --- | --- |
| Title | No virus scanner service |
| Priority | P0 |
| Category | Security |
| Classification | Resolved blocker |
| Description | Production refuses to start without one (`avn.E001`). |
| Business impact | No launch, or no custom print |
| Technical impact | Defined in `render.production.yaml`, not created |
| Evidence | `common/tests/`, start-up check |
| Affected module | printing |
| Affected file paths | `render.production.yaml` |
| Root cause | Production does not exist |
| Recommended resolution | Create `avn-prod-clamav` first |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | [PROD-023](#prod-023) |
| Acceptance criteria | The scanner is live before the API |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-26: ClamAV runs on the Oracle server; its signatures were built on 2026-12-24, so the daily update works |

### PROD-027

| | |
| --- | --- |
| Title | Mail provider not chosen |
| Priority | P0 |
| Category | Email |
| Classification | Resolved blocker |
| Description | Decision behind [PROD-004](#prod-004). |
| Business impact | As [PROD-004](#prod-004) |
| Technical impact | — |
| Evidence | Owner arranges it (2026-12-15) |
| Affected module | notifications |
| Affected file paths | — |
| Root cause | Open decision |
| Recommended resolution | Choose a provider with SMTP on port 587 and incoming mail |
| Dependencies | — |
| Required testing | — |
| Acceptance criteria | Account exists and the domain is verified |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-28: Hostinger, mailbox info@avnnexora.com (SMTP on port 587). Seen in public DNS the same day: MX, SPF, DKIM and DMARC of avnnexora.com. That mails really arrive is still [PROD-004](#prod-004); support by incoming mail is [PROD-017](#prod-017) |

### PROD-028

| | |
| --- | --- |
| Title | Order emails were never sent |
| Priority | P1 |
| Category | Email |
| Classification | Resolved blocker |
| Description | Code existed but nothing called it. |
| Business impact | Customers heard nothing |
| Technical impact | — |
| Evidence | `notifications/tests/` |
| Affected module | notifications |
| Affected file paths | `backend/notifications/events.py` |
| Root cause | Missing calls |
| Recommended resolution | Emails follow each order step |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Emails are sent |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-11 |

### PROD-029

| | |
| --- | --- |
| Title | Part refund closes the order as refunded |
| Priority | P2 |
| Category | Payments |
| Classification | Resolved blocker |
| Description | The order becomes *refunded* after a part refund too. |
| Business impact | Reports count such orders as fully refunded |
| Technical impact | No status for a part refund |
| Evidence | `backend/returns/services.py` |
| Affected module | payments, orders |
| Affected file paths | `backend/orders/services.py` |
| Root cause | Business decision open |
| Recommended resolution | Decide; also subscribe the live webhook to `refund.processed` and `refund.failed` |
| Dependencies | [PROD-001](#prod-001) |
| Required testing | Part refund |
| Acceptance criteria | Decision is written down; both events arrive |
| Responsible role | Owner, finance |
| Status | Resolved |
| Resolution notes | 2026-12-21, owner: a part refund leaves the order *returned*; its payment shows *partially refunded*. Only when nothing paid is left does the order become *refunded*. Tested in `b2b/tests/test_company_order_payment.py` and `orders/tests/test_staff_admin.py`. The live Razorpay webhook must also send `refund.processed` and `refund.failed`: part of [PROD-037](#prod-037). |

### PROD-030

| | |
| --- | --- |
| Title | No background worker |
| Priority | P0 |
| Category | Infrastructure |
| Classification | Resolved blocker |
| Description | Staging has none, and production does not exist. Without it there are no invoices, emails, tracking, file checks or comparisons. |
| Business impact | Orders are paid but nothing follows |
| Technical impact | Jobs wait in Redis |
| Evidence | Seen on staging 2026-12-12; works locally within 5 seconds |
| Affected module | all |
| Affected file paths | `render.production.yaml`, `render.yaml` |
| Root cause | Needs a paid service |
| Recommended resolution | Create the worker; exactly one instance |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | Pay an order |
| Acceptance criteria | Invoice and email follow within a minute; the scheduler logs every 5 minutes |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | The owner arranges it (2026-12-15). 2026-12-26: worker and scheduler run on the Oracle server and publish events every minute. Still open: a test order whose invoice and email follow by themselves 2026-12-28: worker and scheduler are running. 2026-12-29: in one hour the worker finished about 130 scheduled tasks without a failure, those due every 5 minutes each time. 2026-12-29, test order on the live shop: the invoice followed the payment within 3 seconds and its mail was sent at once, by themselves. It arrived ([PROD-004](#prod-004)). |

### PROD-031

| | |
| --- | --- |
| Title | Login in Safari and Firefox on the real address |
| Priority | P1 |
| Category | Frontend |
| Classification | Resolved blocker |
| Description | If the shop is built with the API's address, these browsers do not keep the session. |
| Business impact | Many phone customers cannot sign in |
| Technical impact | Cookies of another site are blocked |
| Evidence | Fixed on staging 2026-12-13, checked in Chromium only |
| Affected module | storefront |
| Affected file paths | `frontend/next.config.ts` |
| Root cause | Wrong build setting |
| Recommended resolution | Set `NEXT_PUBLIC_API_URL` to the shop's own address; test on an iPhone and in Firefox |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | [TC-104](10-testing/TEST_CASES.md) in both browsers |
| Acceptance criteria | Sign-in lasts over several pages |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-30, avnnexora.com, iPhone with Safari on mobile data: one wrong password was refused, the right one signed in, and the account, orders, invoices, returns and wishlist pages opened afterwards. Same day, Firefox 162 on Windows: one wrong password was refused, the right one signed in, and the account page stayed signed in over all six page loads in the next 40 seconds. A later load without a sign-in came from an empty browser storage (all files were fetched anew), such as a new private window |

### PROD-032

| | |
| --- | --- |
| Title | The API sleeps on the free plan |
| Priority | P1 |
| Category | Infrastructure |
| Classification | Resolved blocker |
| Description | After a pause the API needed 56 to 90 seconds. |
| Business impact | Visitors leave; payment messages time out |
| Technical impact | Plan of staging |
| Evidence | Measured 2026-12-12 |
| Affected module | all |
| Affected file paths | `render.production.yaml` |
| Root cause | Free plan |
| Recommended resolution | Use the plans in `render.production.yaml` |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | First request in the morning |
| Acceptance criteria | Answer within 2 seconds after an hour of rest |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-26: production is on an own server that never sleeps; `/readyz` answers in under 0.1 s |

### PROD-033

| | |
| --- | --- |
| Title | GST on delivery charges |
| Priority | P2 |
| Category | Tax |
| Classification | Resolved blocker |
| Description | Delivery is charged without GST. With goods it usually has the rate of the goods. |
| Business impact | Wrong tax after registration |
| Technical impact | The rule is fixed in the checkout |
| Evidence | `backend/checkout/services.py` |
| Affected module | checkout |
| Affected file paths | `backend/checkout/services.py` |
| Root cause | Tax question |
| Recommended resolution | Ask the accountant, then change the code |
| Dependencies | [PROD-006](#prod-006) |
| Required testing | Order in both states |
| Acceptance criteria | The accountant agrees with a sample invoice |
| Responsible role | Accountant |
| Status | Resolved |
| Resolution notes | Has no effect while there is no GSTIN. 2026-12-29, decision of the owner: no launch blocker. Settle it before a GSTIN is entered. 2026-12-30, built for the rules of 2027: delivery has the rate of the goods; with several rates it is split by value. The accountant confirms it with a sample invoice |

### PROD-034

| | |
| --- | --- |
| Title | Staff could type order and payment statuses |
| Priority | P1 |
| Category | Orders |
| Classification | Resolved blocker |
| Description | Records could be edited or imported past the rules. |
| Business impact | Wrong stock and money |
| Technical impact | — |
| Evidence | `orders/tests/`, `common/tests/` |
| Affected module | orders, payments |
| Affected file paths | `backend/common/admin_ops.py` |
| Root cause | Plain admin forms |
| Recommended resolution | Records are locked; actions call the services |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Fields are read only |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-12. Other records: [PROD-085](#prod-085) |

### PROD-035

| | |
| --- | --- |
| Title | Which document for a refund without an invoice? |
| Priority | P2 |
| Category | Finance |
| Classification | Resolved blocker |
| Description | The case is listed for finance, but the right document is not known. |
| Business impact | Gap in the books |
| Technical impact | Listed as `credit_note_missing` |
| Evidence | `payments/tests/test_cancel_refund.py` |
| Affected module | invoices, payments |
| Affected file paths | `backend/payments/services.py` |
| Root cause | Tax question |
| Recommended resolution | Ask the accountant |
| Dependencies | [PROD-006](#prod-006) |
| Required testing | — |
| Acceptance criteria | The answer is written into the operations guide |
| Responsible role | Accountant |
| Status | Resolved |
| Resolution notes | Detection fixed 2026-12-16. 2026-12-29, decision of the owner: a cancelled order that never got an invoice is refunded with an emailed refund receipt (order, amount, date, reference), not a credit note. With GST, or for returned goods without an invoice, it is still listed for finance as `credit_note_missing`; with GST a refund voucher is needed. Written into the [operations guide](12-operations/OPERATIONS_GUIDE.md#invoices-and-refunds). The accountant confirms it with the GST registration |

### PROD-036

| | |
| --- | --- |
| Title | A repeated refund could pay twice |
| Priority | P0 |
| Category | Payments |
| Classification | Resolved blocker |
| Description | A lost answer from Razorpay led to a second refund. |
| Business impact | Loss of money |
| Technical impact | — |
| Evidence | `payments/tests/` |
| Affected module | payments |
| Affected file paths | `backend/integrations/payment.py` |
| Root cause | No repeat key |
| Recommended resolution | Refunds carry a repeat key |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | One refund per request |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-13 |

### PROD-037

| | |
| --- | --- |
| Title | The live webhook must point to the right address |
| Priority | P1 |
| Category | Payments |
| Classification | Potential blocker requiring verification |
| Description | On staging it first pointed to a wrong address. |
| Business impact | Paid orders stay unpaid until the catch-up job |
| Technical impact | — |
| Evidence | Corrected and seen on staging 2026-12-13 |
| Affected module | payments |
| Affected file paths | Razorpay dashboard |
| Root cause | Typing error |
| Recommended resolution | Create the live webhook with the right address, secret and 4 events |
| Dependencies | [PROD-001](#prod-001) |
| Required testing | Live payment |
| Acceptance criteria | Razorpay shows delivered events |
| Responsible role | Owner |
| Status | Open |
| Resolution notes | — |

### PROD-038

| | |
| --- | --- |
| Title | Cancelling did not refund |
| Priority | P0 |
| Category | Payments |
| Classification | Resolved blocker |
| Description | A paid order was cancelled without a refund. |
| Business impact | Angry customers |
| Technical impact | — |
| Evidence | Staging 2026-12-13 in test mode |
| Affected module | orders, payments |
| Affected file paths | `backend/orders/services.py` |
| Root cause | Missing step |
| Recommended resolution | Cancelling refunds in full; a failure is listed |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Refund leaves at once |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-13 |

### PROD-039

| | |
| --- | --- |
| Title | Refund form looked failed after it had worked |
| Priority | P3 |
| Category | Returns |
| Classification | Resolved blocker |
| Description | A second click showed an error. |
| Business impact | Confusion |
| Technical impact | — |
| Evidence | `returns/tests/` |
| Affected module | returns |
| Affected file paths | `backend/returns/admin.py` |
| Root cause | Filtered list |
| Recommended resolution | Clear message; the button blocks a second click |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | One refund, clear message |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-13 |

### PROD-040

| | |
| --- | --- |
| Title | Cancelling did not stop the print |
| Priority | P1 |
| Category | Manufacturing |
| Classification | Resolved blocker |
| Description | Jobs of cancelled orders went on. |
| Business impact | Wasted material |
| Technical impact | — |
| Evidence | `manufacturing/tests/` |
| Affected module | manufacturing |
| Affected file paths | `backend/manufacturing/services.py` |
| Root cause | Missing link |
| Recommended resolution | Waiting jobs are cancelled; staff stop started ones |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | No print for a cancelled order |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-13 |

### PROD-041

| | |
| --- | --- |
| Title | A late message could undo a refund's status |
| Priority | P1 |
| Category | Payments |
| Classification | Resolved blocker |
| Description | The payment went back to *captured*. |
| Business impact | False list of open refunds |
| Technical impact | — |
| Evidence | `payments/tests/` |
| Affected module | payments |
| Affected file paths | `backend/payments/services.py` |
| Root cause | Order of messages |
| Recommended resolution | Late messages cannot go back |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Status stays |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-13 |

### PROD-042

| | |
| --- | --- |
| Title | Any staff member could become a superuser |
| Priority | P0 |
| Category | Security |
| Classification | Resolved blocker |
| Description | Imports only checked for staff. |
| Business impact | Full takeover from inside |
| Technical impact | — |
| Evidence | `common/tests/` |
| Affected module | accounts, common |
| Affected file paths | `backend/common/admin_mixins.py` |
| Root cause | Missing permission checks |
| Recommended resolution | Export, import and actions check permissions |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Limited staff cannot raise their rights |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-13. Merging tags is [PROD-106](#prod-106) |

### PROD-043

| | |
| --- | --- |
| Title | A payment message could be lost |
| Priority | P0 |
| Category | Payments |
| Classification | Resolved blocker |
| Description | A repeat was ignored although the first had failed. |
| Business impact | Paid order stays unpaid |
| Technical impact | — |
| Evidence | `payments/tests/test_webhook_idempotency.py` |
| Affected module | payments |
| Affected file paths | `backend/payments/services.py` |
| Root cause | Stored but not processed |
| Recommended resolution | A repeat processes a waiting event |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | No message is lost |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-13 |

### PROD-044

| | |
| --- | --- |
| Title | Gaps in invoice numbers |
| Priority | P1 |
| Category | Invoices |
| Classification | Resolved blocker |
| Description | A failed invoice used up a number. |
| Business impact | Problem in an audit |
| Technical impact | — |
| Evidence | `invoices/tests/` |
| Affected module | invoices |
| Affected file paths | `backend/invoices/services.py` |
| Root cause | Number and document were saved apart |
| Recommended resolution | Both are saved together |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | No gaps |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-13 |

### PROD-045

| | |
| --- | --- |
| Title | Django version needs a yes |
| Priority | P3 |
| Category | Infrastructure |
| Classification | Resolved blocker |
| Description | 6.1.4 is installed. An old commit text says 5.2. |
| Business impact | Shorter support time than a long-term version |
| Technical impact | — |
| Evidence | `backend/pyproject.toml`; CI runs on 6.1.4 |
| Affected module | all |
| Affected file paths | `backend/pyproject.toml` |
| Root cause | Commit text was wrong |
| Recommended resolution | Confirm 6.1.4 |
| Dependencies | — |
| Required testing | Full test run |
| Acceptance criteria | Confirmation is written down |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-21, owner: Django 6.1.4 is confirmed for launch; tests and CI run on it. The old commit text naming 5.2 is out of date. |

### PROD-046

| | |
| --- | --- |
| Title | Financial year used world time |
| Priority | P2 |
| Category | Invoices |
| Classification | Resolved blocker |
| Description | Invoices in the night of 1 April got the old year. |
| Business impact | Wrong number |
| Technical impact | — |
| Evidence | `invoices/tests/` |
| Affected module | invoices |
| Affected file paths | `backend/invoices/services.py` |
| Root cause | UTC date |
| Recommended resolution | Uses Indian time |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Right year |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-13 |

### PROD-047

| | |
| --- | --- |
| Title | Invoice numbers are too long for GST |
| Priority | P1 |
| Category | Tax |
| Classification | Resolved blocker |
| Description | `AVN-INV/2026-27/000001` has 22 characters; rule 46(b) allows 16. |
| Business impact | Invoices may be refused |
| Technical impact | The format is fixed in code |
| Evidence | `backend/invoices/services.py` |
| Affected module | invoices |
| Affected file paths | `backend/invoices/services.py` |
| Root cause | Format chosen early |
| Recommended resolution | Agree a format such as `AV/26-27/000001`, then change the code |
| Dependencies | [PROD-006](#prod-006) |
| Required testing | Invoice and credit note |
| Acceptance criteria | At most 16 characters |
| Responsible role | Accountant, engineering |
| Status | Resolved |
| Resolution notes | 2026-12-26: numbers are now `INV/26-27/000001` (16 characters) and `CN/26-27/000001`; a prefix has at most 3 characters. A series that started with a longer prefix keeps its format until the year ends. No invoice existed in production. Tested in `checkout/tests/test_seller.py`. The accountant can still change the prefix before the first invoice ([PROD-006](#prod-006)) |

### PROD-048

| | |
| --- | --- |
| Title | Company orders take no stock |
| Priority | P2 |
| Category | B2B |
| Classification | Resolved blocker |
| Description | Converting a purchase order does not reduce stock. |
| Business impact | The same goods are sold twice |
| Technical impact | No stock movement |
| Evidence | `backend/b2b/services.py` |
| Affected module | b2b, inventory |
| Affected file paths | `backend/b2b/services.py` |
| Root cause | Never built |
| Recommended resolution | Decide: refuse when stock is short, or allow made-to-order lines |
| Dependencies | — |
| Required testing | Convert with too little stock |
| Acceptance criteria | Stock and ledger match the order |
| Responsible role | Owner, engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: converting takes stock like the checkout, in a fixed order of products; with too little of one product nothing is converted. Lines without a product take none. Cancelling returns the stock. Tested in `b2b/tests/test_company_order_payment.py`. |

### PROD-049

| | |
| --- | --- |
| Title | Stock in a blocked bin was sold |
| Priority | P2 |
| Category | Inventory |
| Classification | Resolved blocker |
| Description | Bins marked as not sellable were counted. |
| Business impact | Sale of damaged goods |
| Technical impact | — |
| Evidence | `inventory/tests/test_unsellable_bins.py` |
| Affected module | inventory |
| Affected file paths | `backend/inventory/services.py` |
| Root cause | Missing filter |
| Recommended resolution | Such stock is not available |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Not sold |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-16 |

### PROD-050

| | |
| --- | --- |
| Title | No screen to receive supplier goods |
| Priority | P2 |
| Category | Inventory |
| Classification | Resolved blocker |
| Description | The service exists, but no screen calls it. |
| Business impact | Supplier orders never show as received |
| Technical impact | — |
| Evidence | `backend/inventory/admin.py` |
| Affected module | inventory |
| Affected file paths | `backend/inventory/wms_services.py` |
| Root cause | Never built |
| Recommended resolution | Decide whether to build it; until then use a stock adjustment |
| Dependencies | — |
| Required testing | Receive part, then the rest, of a supplier order in Django admin |
| Acceptance criteria | Received goods raise stock and close the order |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-21: *Supplier orders* → tick one → *Receive goods*. The form lists each product with what is still due; accepted units go into stock at the order's godown with a ledger movement, rejected units stay due. The order becomes *partially received*, then *received*. Only an approved order is received; a draft, received or cancelled one is refused, as are negative, too large or empty quantities. Received counts can no longer be typed in the order form. Tested in `inventory/tests/test_receive_goods.py`. |

### PROD-051

| | |
| --- | --- |
| Title | File limit of the production Cloudinary account |
| Priority | P1 |
| Category | Infrastructure |
| Classification | Resolved blocker |
| Description | Staging's account takes 10 MB; production's is unknown. |
| Business impact | Uploads fail |
| Technical impact | The limit of the shop is 10 MB |
| Evidence | Checked on staging 2026-12-16 |
| Affected module | printing |
| Affected file paths | `backend/printing/models.py` |
| Root cause | Depends on the plan |
| Recommended resolution | Upload a file just under 10 MB |
| Dependencies | [PROD-005](#prod-005) |
| Required testing | Step 7 of production on Render |
| Acceptance criteria | It ends with *ok* or *warning* |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | Limit lowered in code 2026-12-16 2026-12-28, production: an STL of 10,396,684 bytes (limit 10,485,760) sent to the API as a guest was stored, scanned and checked with *ok*. In a browser the upload is still blocked: [PROD-117](#prod-117) |

### PROD-052

| | |
| --- | --- |
| Title | Order emails were lost with Redis |
| Priority | P1 |
| Category | Email |
| Classification | Resolved blocker |
| Description | A lost job lost the email. |
| Business impact | Customers heard nothing |
| Technical impact | — |
| Evidence | `notifications/tests/test_email_outbox.py` |
| Affected module | notifications |
| Affected file paths | `backend/notifications/events.py` |
| Root cause | Emails were only in the queue |
| Recommended resolution | Saved with the order and sent later |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Sent after recovery |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-16. Other mails: [PROD-097](#prod-097) |

### PROD-053

| | |
| --- | --- |
| Title | Company admins cannot add members |
| Priority | P3 |
| Category | B2B |
| Classification | Resolved blocker |
| Description | Only staff can, for security. |
| Business impact | More work for staff |
| Technical impact | — |
| Evidence | [Security findings](09-security/SECURITY_FINDINGS.md), S-A5-01 |
| Affected module | b2b |
| Affected file paths | `backend/b2b/views.py` |
| Root cause | Closed a hole |
| Recommended resolution | Decide whether invitations are needed |
| Dependencies | — |
| Required testing | — |
| Acceptance criteria | A decision is written down |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-21, owner: no invitations for launch. A company asks by email and staff add the person in Django admin, as the security fix S-A5-01 requires. Invitations would be a new feature with its own security review. |

### PROD-054

| | |
| --- | --- |
| Title | Invoice before payment |
| Priority | P2 |
| Category | Tax |
| Classification | Resolved blocker |
| Description | A company member can get the invoice of an unpaid prepaid order. |
| Business impact | Tax due without money |
| Technical impact | — |
| Evidence | `b2b/tests/test_company_order_payment.py` |
| Affected module | invoices, b2b |
| Affected file paths | `backend/invoices/services.py` |
| Root cause | Needed for credit terms |
| Recommended resolution | Ask the accountant; perhaps only with credit terms |
| Dependencies | [PROD-006](#prod-006) |
| Required testing | — |
| Acceptance criteria | The rule is agreed and built |
| Responsible role | Accountant |
| Status | Resolved |
| Resolution notes | 2026-12-21: also decide when a company order on credit gets its invoice. Today it gets one when the payment is recorded, or when the company asks for it. Goods may leave before that. 2026-12-29, decision of the owner, built: a prepaid company order gets its invoice once it is paid; one on credit gets it when it ships at the latest, and the catch-up job issues a lost one; a cancelled order gets no first invoice. The accountant confirms it with the GST registration |

### PROD-055

| | |
| --- | --- |
| Title | Admin login skipped two-step login |
| Priority | P0 |
| Category | Security |
| Classification | Resolved blocker |
| Description | A password alone opened Django admin and Wagtail. |
| Business impact | Takeover with a stolen password |
| Technical impact | — |
| Evidence | `accounts/tests/test_two_step_staff.py` |
| Affected module | accounts |
| Affected file paths | `backend/accounts/two_step.py` |
| Root cause | Separate login pages |
| Recommended resolution | Both ask for the code |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | No access without a code |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-14 |

### PROD-056

| | |
| --- | --- |
| Title | Courier requests were incomplete |
| Priority | P1 |
| Category | Shipping |
| Classification | Resolved blocker |
| Description | Address, items and pickup place were missing. |
| Business impact | No parcel could be sent |
| Technical impact | — |
| Evidence | `shipping/tests/test_delhivery.py`, `shipping/tests/test_shiprocket.py` |
| Affected module | shipping |
| Affected file paths | `backend/integrations/shipping.py` |
| Root cause | Built without the references |
| Recommended resolution | Rebuilt after both references |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Stand-ins accept the requests |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-15. The real proof is [PROD-003](#prod-003) |

### PROD-057

| | |
| --- | --- |
| Title | Choose where to deliver |
| Priority | P3 |
| Category | Shipping |
| Classification | Resolved blocker |
| Description | Delivery can be limited to PIN codes. No list exists. |
| Business impact | Orders from places you do not want |
| Technical impact | An empty list means everywhere |
| Evidence | `shipping/tests/test_delivery_areas.py` |
| Affected module | shipping |
| Affected file paths | `backend/shipping/areas.py` |
| Root cause | Decision |
| Recommended resolution | Enter the areas for the soft launch, or decide for everywhere |
| Dependencies | — |
| Required testing | Checkout with a PIN code outside |
| Acceptance criteria | The decision is written down |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-21, owner: deliver to all of India, wherever the courier serves. No delivery area is entered, which means no limit of ours (`shipping/areas.py`). Areas can still be added in Django admin later. |

### PROD-058

| | |
| --- | --- |
| Title | No second confirmation email |
| Priority | P2 |
| Category | Accounts |
| Classification | Resolved blocker |
| Description | After 24 hours a customer was locked out. |
| Business impact | Lost customers |
| Technical impact | — |
| Evidence | `accounts/tests/test_resend_verification.py` |
| Affected module | accounts |
| Affected file paths | `backend/accounts/services.py` |
| Root cause | Never built |
| Recommended resolution | The email can be sent again |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | New link works |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-15 |

### PROD-059

| | |
| --- | --- |
| Title | Production could start without email |
| Priority | P1 |
| Category | Email |
| Classification | Resolved blocker |
| Description | Links in emails led to `localhost`. |
| Business impact | Nobody could sign up |
| Technical impact | — |
| Evidence | `common/tests/test_mail_settings.py` |
| Affected module | common |
| Affected file paths | `backend/common/checks.py` |
| Root cause | No check |
| Recommended resolution | `avn.E004` stops the start |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | No start without mail |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-15 |

### PROD-060

| | |
| --- | --- |
| Title | Production does not exist |
| Priority | P0 |
| Category | Infrastructure |
| Classification | Resolved blocker |
| Description | No service, database, domain or account of production has been created. |
| Business impact | No launch |
| Technical impact | Every production check is open |
| Evidence | `render.production.yaml` was never built by Render |
| Affected module | all |
| Affected file paths | `render.production.yaml` |
| Root cause | Waits for accounts and money |
| Recommended resolution | Follow [production on Render](11-devops/PRODUCTION_RENDER.md) from step 1 |
| Dependencies | — |
| Required testing | Steps 4 and 7 |
| Acceptance criteria | All services are live, `/readyz` answers 200 |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-22: production is on Oracle Cloud instead ([Oracle guide](PRODUCTION_ORACLE_CLOUD.md)). The server runs every service as a rehearsal at a free sslip.io address with Razorpay and Delhivery test keys and a test mailbox: certificate, first deploy, `/readyz` 200, nightly backups ([runbook](11-devops/ORACLE_SERVER_RUNBOOK.md)). Open until the domain, the live keys and the shop's mailbox are in 2026-12-28: live at avnnexora.com and api.avnnexora.com, `/readyz` 200. 2026-12-29: all 9 services run, `/readyz` answers 200. The live Razorpay and Delhivery keys are not in yet (`avn.W005`, `avn.W003`); they belong to [PROD-001](#prod-001) and [PROD-022](#prod-022). |

### PROD-061

| | |
| --- | --- |
| Title | Visitor addresses in production |
| Priority | P1 |
| Category | Security |
| Classification | Resolved blocker |
| Description | Limits and audit log need Render to pass on the real address. |
| Business impact | All customers share one limit, or limits can be avoided |
| Technical impact | Two settings, easy to get wrong without a message |
| Evidence | Staging 2026-12-16; production server 2026-12-22 (rehearsal address, one network); `common/tests/test_client_ip.py` |
| Affected module | common |
| Affected file paths | `backend/common/ratelimit.py`, `frontend/src/proxy.ts` |
| Root cause | Depends on the host |
| Recommended resolution | Compare the audit log with your own address from two networks |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | Step 7 |
| Acceptance criteria | Both entries show the right address |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | Fixed in code 2026-12-15. 2026-12-22 on the Oracle server: a failed login from a PC on home broadband is in the audit log with that PC's address, the same as nginx's access log; forged `X-Real-IP` and `X-Forwarded-For` headers were ignored (nginx overwrites them). 2026-12-30: the wrong and the right sign-in of an iPhone on mobile data reached nginx with another address than the home connection. Checked in the audit log the same day: both entries of the iPhone hold the address nginx saw, and the sign-ins from the home connection hold that one |

### PROD-062

| | |
| --- | --- |
| Title | Large 3D files in production |
| Priority | P1 |
| Category | API |
| Classification | Resolved blocker |
| Description | Files above 2.5 MB failed before. The browser now sends them straight to the API. |
| Business impact | Custom print fails |
| Technical impact | Needs the right API address |
| Evidence | Staging 2026-12-16: 1, 8.5 and 10 MB worked. Production server 2026-12-22, see the notes |
| Affected module | printing |
| Affected file paths | `backend/printing/services.py` |
| Root cause | Limits of two servers |
| Recommended resolution | Repeat with the production address, also on mobile data |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | Step 7 |
| Acceptance criteria | A file just under 10 MB works, 11 MB is refused clearly |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | Fixed in code 2026-12-15. 2026-12-22 on the Oracle server through its public HTTPS address (home broadband): a 10,399,984-byte STL (limit 10,485,760) uploaded in 2.9 s through nginx to the API and was scanned and analysed; an 11 MB file is refused at the start with *File exceeds maximum allowed size of 10 MB.*; a client that declares 9 MB and sends 11 MB is refused while sending (400, *Uploaded file exceeds maximum allowed size of 10 MB.*); a valid STL carrying the EICAR test string is quarantined (*File rejected by malware scan (EICAR-Test-File).*). Still to do: one upload from a phone on mobile data. 2026-12-28 at the new address: 10,396,684 bytes work and 11 MB is refused when sent by a script, but browsers block the upload ([PROD-117](#prod-117)). After the fix, live shop at `0fbac3e`: a 10,396,684-byte STL chosen on `/custom-print` in a browser was uploaded and checked (*Analysis: Ok*), with no browser error. Not tried on mobile data |

### PROD-063

| | |
| --- | --- |
| Title | Memory for checking 3D files |
| Priority | P1 |
| Category | Performance |
| Classification | Resolved blocker |
| Description | A 62 MB model needed 1 GB. The limit is now 10 MB. |
| Business impact | A large file could stop invoices and emails |
| Technical impact | One worker does everything |
| Evidence | Measured on the production server (Oracle A1, ARM) 2026-12-22; never on Render |
| Affected module | printing |
| Affected file paths | `backend/printing/analyzer.py` |
| Root cause | Heavy library |
| Recommended resolution | Upload two large files at once and watch the memory |
| Dependencies | [PROD-030](#prod-030) |
| Required testing | Step 7 |
| Acceptance criteria | The worker stays under 80% of its memory |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-22 on the Oracle server, inside the `analysis_worker` container (limit 1 GiB, one check at a time): idle 223 MiB; a broken 8 MB STL (repair step runs) 479 MiB (47%), 2.7 s; two broken 9.5 MB STLs checked at the same time, harder than the real worker, 706 MiB (69%), 6 s each, both finished. Invoices and emails run in the separate `celery_worker` container, so a large model cannot stop them |

### PROD-070

| | |
| --- | --- |
| Title | Prices without GST in production |
| Priority | P1 |
| Category | Pricing |
| Classification | Resolved blocker |
| Description | Prices exclude GST (owner, 2026-12-16). The price list must say so in production too. |
| Business impact | Customers see wrong prices |
| Technical impact | *Price includes tax* on `retail-inr` must be off |
| Evidence | Right on staging since 2026-12-16 |
| Affected module | pricing, catalog |
| Affected file paths | `backend/pricing/` |
| Root cause | New databases start with another value |
| Recommended resolution | Untick it in production |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | Open a product |
| Acceptance criteria | Product page, cart and checkout agree |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | Display fixed in code 2026-12-16. 2026-12-26: all 7 price lists in production exclude tax. 2026-12-28, live shop: 13 products of both kinds have the same price on the product page and in the cart, without GST, and the subtotal adds up. Still open: compare the checkout, which is closed while ordering is paused. 2026-12-29, test order on the live shop: two products (INR 999 and 599) were charged at their catalogue price, plus INR 99 for delivery and no GST, INR 1,697 in total. The seller is not registered for GST. |

### PROD-071

| | |
| --- | --- |
| Title | Sample data in the shop |
| Priority | P2 |
| Category | Catalogue |
| Classification | Resolved blocker |
| Description | Sample discounts and the sample finish *Matte* came with old templates. |
| Business impact | Wrong prices or facts in public |
| Technical impact | The public price API reads them |
| Evidence | Discounts off on staging 2026-12-16 |
| Affected module | pricing, catalog |
| Affected file paths | Django admin data |
| Root cause | Templates held sample rows |
| Recommended resolution | Do not import sample files in production; correct the finish |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | Look through every product |
| Acceptance criteria | No sample value is left |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-22: the import page in Django admin leaves out a row exactly equal to the template's example (stock recount `AVN-PLAP-001` = 12, finish *Matte*, sample tax and exchange-rate rows) and says so; tested in `common/tests/test_import_skips_template_example.py` (4 of 5 tests fail without the fix). Sample rows already imported are not removed: the owner still looks through every product, discount and finish. 2026-12-26: production has no coupons and no finish value. One discount rule is on (5% off from 5 spools) with two quantity prices for `000001-01`: the owner confirms them. 2026-12-29: the rule and both quantity prices are switched off, so every customer pays the normal price; there are no coupons, the only finish is *As printed*, and all 55 products on sale and 9 public pages have no sample text |

### PROD-072

| | |
| --- | --- |
| Title | Stock has not been counted |
| Priority | P1 |
| Category | Inventory |
| Classification | Resolved blocker |
| Description | Every quantity in the shop must come from a count. |
| Business impact | Sales of goods that are not there |
| Technical impact | A blank count is now skipped, not saved as 0 |
| Evidence | `data/avn_nexora_stock_count.csv` is still being filled in |
| Affected module | inventory |
| Affected file paths | `backend/inventory/management/commands/import_inventory_csv.py` |
| Root cause | Work to do |
| Recommended resolution | Count, import, compare |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | Compare 10 products |
| Acceptance criteria | Shop and shelf agree |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | The import fault was fixed 2026-12-16. 2026-12-29: the owner's count was imported (`count_ref` `2026-12-29-owner-count`: 17 options with 66 spools, 76 options with 0). The live shop shows the same: 17 filament options in stock, 76 sold out; printed products are printed to order. 2026-12-30: the owner compared 10 products with the shelf, all 10 matched |

### PROD-073

| | |
| --- | --- |
| Title | Policy pages are missing |
| Priority | P1 |
| Category | Legal |
| Classification | Resolved blocker |
| Description | Terms, privacy, shipping, returns and warranty are hidden drafts. |
| Business impact | Not legal to sell; customers do not know the rules |
| Technical impact | The footer links show "not found" |
| Evidence | Seen on staging 2026-12-16 |
| Affected module | cms |
| Affected file paths | `data/avn_nexora_policy_pages.csv` |
| Root cause | Drafts with open questions |
| Recommended resolution | Fill in every [bracket], have them reviewed, import, publish |
| Dependencies | [PROD-006](#prod-006) |
| Required testing | Open the 4 footer links |
| Acceptance criteria | All pages are public without brackets |
| Responsible role | Owner, lawyer |
| Status | Resolved |
| Resolution notes | 2026-12-28, production: terms, privacy, shipping, returns and warranty are public at avnnexora.com, each with text and without a [bracket]. The lawyer's review is still [PROD-006](#prod-006) |

### PROD-074

| | |
| --- | --- |
| Title | Cloudinary address in production |
| Priority | P1 |
| Category | Infrastructure |
| Classification | Resolved blocker |
| Description | On staging the address had no key, and every upload failed. |
| Business impact | Custom print fails |
| Technical impact | `avn.E002` now stops the start |
| Evidence | Corrected on staging 2026-12-16 |
| Affected module | printing |
| Affected file paths | `backend/common/checks.py` |
| Root cause | Typing error |
| Recommended resolution | Enter the full address; the check shows mistakes |
| Dependencies | [PROD-005](#prod-005) |
| Required testing | `check --deploy` and one upload |
| Acceptance criteria | No `avn.E002`; the upload works |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | Check added 2026-12-16. 2026-12-28, production: `check --deploy` shows no `avn.E002`, and uploads are stored and checked ([PROD-117](#prod-117)) |

### PROD-075

| | |
| --- | --- |
| Title | Seller details are placeholders |
| Priority | P0 |
| Category | Tax |
| Classification | Resolved blocker |
| Description | A new database has a sample seller with a sample GSTIN. With any GSTIN the shop charges GST, although the business is not registered. |
| Business impact | GST taken without the right to; invoices with a wrong name |
| Technical impact | The seller record decides |
| Evidence | `checkout/tests/test_seller_without_gst.py`; `avn.W002` |
| Affected module | checkout, invoices |
| Affected file paths | `backend/checkout/models.py` |
| Root cause | Placeholder from a migration |
| Recommended resolution | Before the first order: empty the GSTIN, enter legal name, PAN, address and bank |
| Dependencies | [PROD-060](#prod-060) |
| Required testing | [TC-101](10-testing/TEST_CASES.md) |
| Acceptance criteria | Invoice shows the real name and no GST |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-18: Removed sample GSTIN (`29AABCA0000A1Z5`) and placeholder defaults from `Seller` (`checkout/models.py`, `checkout/sellers.py`, `checkout/checks.py`, migration `0010`); `charges_gst()` now returns `False` when `gstin` is empty (`checkout/tests/test_seller_without_gst.py`, 8 passed). 2026-12-29: the owner entered legal name, PAN, full address and bank details in Django admin; the GSTIN is empty, and the policy pages and the footer show the new address. Decision of the owner: sell with the PAN until there is a GSTIN; a missing GSTIN is no launch blocker. The seller form asks for one of the two, and entering a GSTIN switches GST on. The invoice of the first real order is looked at in [PROD-001](#prod-001). Never enter an invented GSTIN. |

### PROD-076

| | |
| --- | --- |
| Title | Customer 3D files were never deleted |
| Priority | P1 |
| Category | Data privacy |
| Classification | Resolved blocker |
| Description | Uploads stayed for ever. |
| Business impact | Breaks the privacy promise |
| Technical impact | — |
| Evidence | `printing/tests/test_upload_retention.py` |
| Affected module | printing |
| Affected file paths | `backend/printing/services.py` |
| Root cause | Never built |
| Recommended resolution | Deleted after 30 days |
| Dependencies | [PROD-030](#prod-030) |
| Required testing | Automated |
| Acceptance criteria | Old files are gone |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-16. Needs the worker. Other files: [PROD-095](#prod-095) |

### PROD-077

| | |
| --- | --- |
| Title | Allowed returns were refused |
| Priority | P2 |
| Category | Returns |
| Classification | Resolved blocker |
| Description | Filament, resin and prints could not be returned, even if broken. |
| Business impact | Against our policy |
| Technical impact | — |
| Evidence | `returns/tests/test_warranty_shipping.py` |
| Affected module | returns |
| Affected file paths | `backend/returns/services.py` |
| Root cause | Fixed list in code |
| Recommended resolution | Types are a setting |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Allowed types work |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-16 |

### PROD-078

| | |
| --- | --- |
| Title | Who pays shipping for a warranty claim |
| Priority | P3 |
| Category | Returns |
| Classification | Resolved blocker |
| Description | There was no setting. |
| Business impact | Disputes |
| Technical impact | — |
| Evidence | `returns/tests/test_warranty_shipping.py` |
| Affected module | returns |
| Affected file paths | `backend/returns/models.py` |
| Root cause | Never built |
| Recommended resolution | Setting in Django admin, default 0 |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Claim keeps the charge |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Built 2026-12-16 |

### PROD-079

| | |
| --- | --- |
| Title | Policy pages could be imported only once |
| Priority | P2 |
| Category | Content |
| Classification | Resolved blocker |
| Description | A draft with brackets stayed public. |
| Business impact | Embarrassing public text |
| Technical impact | — |
| Evidence | `cms/tests/test_policy_page_drafts.py` |
| Affected module | cms |
| Affected file paths | `backend/cms/` |
| Root cause | Import refused existing pages |
| Recommended resolution | Import replaces the page and hides it |
| Dependencies | — |
| Required testing | Automated |
| Acceptance criteria | Second import works |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | Fixed 2026-12-16. Content: [PROD-073](#prod-073) |

### PROD-080

| | |
| --- | --- |
| Title | Most roles cannot open their Django admin screens |
| Priority | P1 |
| Category | Authorization |
| Classification | Resolved blocker |
| Description | Django admin asks for its own table permissions, and the roles hold only the named API permissions. Each customer registration also resets the roles, so permissions added by hand disappear. |
| Business impact | Staff cannot work, or everybody becomes a superuser |
| Technical impact | `ensure_rbac_groups()` sets the permissions of every role again at each registration |
| Evidence | Proved 2026-12-17 with a throwaway test: no view permission for Product, Inventory, Quotation Manager, Support Agent, Marketing, Content Editor and Admin; an added permission was gone after one registration |
| Affected module | accounts, common |
| Affected file paths | `backend/accounts/rbac.py`, `backend/common/admin_ops.py` |
| Root cause | Two permission systems; only some screens accept the named permission |
| Recommended resolution | Give each role its table permissions in `rbac.py`, or let every admin screen accept the named permission; do not reset roles at registration |
| Dependencies | — |
| Required testing | Sign in to Django admin once per role |
| Acceptance criteria | Each role can do its work without a superuser, and nothing more |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-20: Narrowed to "nothing more". `ROLE_ADMIN_ACCESS` in `backend/accounts/rbac.py` gives each role view, add and change per app (view only where its work only reads: Finance on tax, Support on returns, the Operator on print options); no role gets delete; `VIEW_ONLY_MODELS` keeps ledgers, temporary records and the invoice number counter view-only for every role. Tax moved to the Product Manager as in the API. `ensure_rbac_groups()` sets each group exactly again and runs after every `migrate` (`backend/accounts/apps.py`), so removed rights leave the groups; registration and user creation no longer call it. Tested in `accounts/tests/test_admin_rbac.py`, and every list and add page opened once per role without errors. 2026-12-18: Added `ROLE_ADMIN_APPS` model permissions and switched `ensure_rbac_groups()` to `permissions.add(...)` in `backend/accounts/rbac.py`; stopped `register_user()` from resetting staff roles in `backend/accounts/services.py`; expanded `StaffRBACMixin` in `backend/common/admin_ops.py`. Verified all 10 staff roles without superuser and registration preservation in `accounts/tests/test_admin_rbac.py` (11 passed). |

### PROD-081

| | |
| --- | --- |
| Title | No screens for some staff and customer tasks |
| Priority | P1 |
| Category | Product |
| Classification | Resolved blocker |
| Description | Only the API offers: answering tickets, uploading a preview and starting production of a personalised product, quotes and purchase orders of companies, registering a warranty. |
| Business impact | These services cannot be offered as they are |
| Technical impact | Services and tests exist; screens are missing |
| Evidence | No page in `frontend/src/app/` and no admin action calls these services |
| Affected module | support, printing, b2b, returns |
| Affected file paths | `backend/support/`, `backend/printing/`, `backend/b2b/`, `backend/returns/` |
| Root cause | Built API first; screens were left for Django admin |
| Recommended resolution | Build admin actions for ticket replies and previews first; hide services that cannot be handled |
| Dependencies | [PROD-080](#prod-080) |
| Required testing | One complete case of each kind without API tools |
| Acceptance criteria | Staff finish each case in Django admin |
| Responsible role | Owner, engineering |
| Status | Resolved |
| Resolution notes | 2026-12-18: Added Django admin actions and templates for support ticket replies (`support/admin.py`), personalised order previews and production start (`printing/admin.py`), B2B organisation approval, RFQ quoting, and PO conversion (`b2b/admin.py`), and warranty claim decisions (`returns/admin.py`). Verified in `support/tests/test_admin_workflows.py` (3 passed). |

### PROD-082

| | |
| --- | --- |
| Title | Total of a converted company order lacks GST |
| Priority | P2 |
| Category | Tax |
| Classification | Resolved blocker |
| Description | With a GSTIN set, the order has no GST, but its invoice adds it. The order also gets the phone number 0000000000. |
| Business impact | The company pays less than the invoice says |
| Technical impact | Two ways of calculating |
| Evidence | Proved 2026-12-17: order 1,000.00, invoice 1,180.00 |
| Affected module | b2b, invoices |
| Affected file paths | `backend/b2b/services.py` |
| Root cause | Conversion does not call the tax calculation |
| Recommended resolution | Calculate tax at conversion as the checkout does; ask for a phone number |
| Dependencies | — |
| Required testing | Convert a purchase order with a GSTIN |
| Acceptance criteria | Order, payment and invoice agree |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: the conversion uses the tax calculation of the checkout; order and invoice have the same total, with and without a GSTIN. Without a phone number it is refused. Tested in `b2b/tests/test_convert_gst.py`. |

### PROD-083

| | |
| --- | --- |
| Title | Exclusions of a coupon do nothing |
| Priority | P2 |
| Category | Promotions |
| Classification | Resolved blocker |
| Description | Excluded categories and brands are not given to the calculation at checkout. |
| Business impact | Discounts on goods that should have none |
| Technical impact | Checkout sends no category or brand |
| Evidence | Proved 2026-12-17: discount of 100.00 on an excluded product |
| Affected module | promotions, checkout |
| Affected file paths | `backend/promotions/services.py`, `backend/checkout/services.py` |
| Root cause | Missing data in the call |
| Recommended resolution | Pass category and brand of each line |
| Dependencies | — |
| Required testing | Coupon with an excluded category |
| Acceptance criteria | The excluded line gets no discount |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-20: the checkout passes the category, its main category and the brand of each line; excluding a main category covers its subcategories. The redemption at order time uses the same lines. Tested in `checkout/tests/test_weight_and_exclusions.py`. |

### PROD-084

| | |
| --- | --- |
| Title | Missed ticket deadlines are not noticed |
| Priority | P2 |
| Category | Support |
| Classification | Resolved blocker |
| Description | The check exists but is not in the schedule. |
| Business impact | Customers wait too long |
| Technical impact | Counted only when staff start it |
| Evidence | `CELERY_BEAT_SCHEDULE` has 12 jobs without it |
| Affected module | support |
| Affected file paths | `backend/support/tasks.py`, `backend/config/settings/base.py` |
| Root cause | Never scheduled |
| Recommended resolution | Add it to the schedule, every 15 minutes |
| Dependencies | [PROD-030](#prod-030) |
| Required testing | Ticket past its deadline |
| Acceptance criteria | It is marked and a person is told |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: a job every 15 minutes marks late tickets and emails the support agents, or the admins when there is no agent, once per missed deadline. Tested in `support/tests/test_deadlines.py`. Needs the worker ([PROD-030](#prod-030)). |

### PROD-085

| | |
| --- | --- |
| Title | Some statuses can be edited by hand |
| Priority | P2 |
| Category | Data integrity |
| Classification | Resolved blocker |
| Description | Quotes, shipments, companies and tickets are open forms in Django admin and can be imported from CSV. |
| Business impact | Records without history, email or stock change |
| Technical impact | The rules in the services are skipped |
| Evidence | The admin classes do not use `LockedRecordsMixin` |
| Affected module | quotations, shipping, b2b, support |
| Affected file paths | `backend/quotations/admin.py`, `backend/shipping/admin.py`, `backend/b2b/admin.py`, `backend/support/admin.py` |
| Root cause | Only money records were locked |
| Recommended resolution | Lock the fields and offer actions |
| Dependencies | [PROD-080](#prod-080) |
| Required testing | Try to edit a status |
| Acceptance criteria | Only allowed steps are possible |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: quotes, parcels, company requests, purchase orders and tickets are locked in Django admin, also for superusers and CSV import; the status of a company too. New actions: start review, send a price, reject (quotes); in progress, close (tickets); suspend (companies). Tested in `common/tests/test_locked_statuses.py`. |

### PROD-086

| | |
| --- | --- |
| Title | Compose runs migrations at each start |
| Priority | P3 |
| Category | Deployment |
| Classification | Resolved blocker |
| Description | Several copies of the API would start them together. |
| Business impact | None with one copy |
| Technical impact | Race between copies |
| Evidence | `docker-compose.yml`, earlier finding D-F4-14 |
| Affected module | all |
| Affected file paths | `docker-compose.yml`, `backend/Dockerfile` |
| Root cause | Simple start command |
| Recommended resolution | Run migrations as a separate step |
| Dependencies | — |
| Required testing | Start two copies |
| Acceptance criteria | Migrations run once |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: checked in Docker Compose on the working PC. `migrate` ran once and exited 0; the API, both workers and the scheduler started after it without migrating, and a second API copy started healthy without migrating either. |

### PROD-087

| | |
| --- | --- |
| Title | Guest token compared in a simple way |
| Priority | P3 |
| Category | Security |
| Classification | Resolved blocker |
| Description | The comparison takes slightly different times. |
| Business impact | Very small |
| Technical impact | 192 random bits make an attack impractical |
| Evidence | [Security findings](09-security/SECURITY_FINDINGS.md), S-F4-13 |
| Affected module | orders |
| Affected file paths | `backend/orders/services.py` |
| Root cause | Written before the review |
| Recommended resolution | Use `secrets.compare_digest` |
| Dependencies | — |
| Required testing | Existing tests |
| Acceptance criteria | Constant time |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: `secrets.compare_digest`. Tested in `orders/tests/test_guest_token.py`. |

### PROD-088

| | |
| --- | --- |
| Title | Webhook secret has a fallback |
| Priority | P3 |
| Category | Security |
| Classification | Resolved blocker |
| Description | If it is empty, the key secret is used. |
| Business impact | Messages are refused, not accepted |
| Technical impact | Hides a missing setting |
| Evidence | [Security findings](09-security/SECURITY_FINDINGS.md), S-F4-14 |
| Affected module | payments |
| Affected file paths | `backend/integrations/payment.py` |
| Root cause | Convenience |
| Recommended resolution | Remove the fallback and add a start-up check |
| Dependencies | — |
| Required testing | Start without the secret |
| Acceptance criteria | The check names it |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: no fallback: without the secret every message is refused. The start-up check names it: an error with live keys, a warning with test keys. Tested in `common/tests/test_webhook_secret_check.py` and `integrations/tests/test_razorpay_contract.py`. |

### PROD-089

| | |
| --- | --- |
| Title | Unknown product address answers 200 |
| Priority | P2 |
| Category | Frontend |
| Classification | Resolved blocker |
| Description | The page says "not found", but the status is 200. |
| Business impact | Search engines list dead pages |
| Technical impact | Wrong status |
| Evidence | F4 report, defect 34; `frontend/src/app/products/` |
| Affected module | storefront |
| Affected file paths | `frontend/src/app/products/` |
| Root cause | Streaming starts before the product is known |
| Recommended resolution | Decide the status before the page starts |
| Dependencies | — |
| Required testing | Request an unknown product |
| Acceptance criteria | Status 404 |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: no change needed now: on staging (commit `92ed7cf`) two made-up product addresses answered 404. |

### PROD-090

| | |
| --- | --- |
| Title | No lock file for Python |
| Priority | P2 |
| Category | Build |
| Classification | Resolved blocker |
| Description | Each build takes the newest allowed versions. |
| Business impact | A release can fail without a change of ours |
| Technical impact | Versions may differ from the tested ones |
| Evidence | `backend/pyproject.toml` has ranges; no lock file |
| Affected module | all |
| Affected file paths | `backend/pyproject.toml` |
| Root cause | Never added |
| Recommended resolution | Add a lock file and use it in images and CI |
| Dependencies | — |
| Required testing | Build twice |
| Acceptance criteria | Both images have the same versions |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: `backend/requirements.lock` added, used by both images and CI; CI fails when the installed versions differ (`backend/scripts/lock_dependencies.py`). Proved on main (`736172a`): CI job *docker-build* built both images with the lock file, and every backend job passed the version check. |

### PROD-091

| | |
| --- | --- |
| Title | Customers cannot delete or download their data |
| Priority | P1 |
| Category | Data privacy |
| Classification | Resolved blocker |
| Description | There is no function, and no written way for staff. |
| Business impact | Legal risk |
| Technical impact | Orders and invoices must stay, the rest could go |
| Evidence | No route in the [API catalogue](07-api/API_CATALOG.md) |
| Affected module | accounts |
| Affected file paths | `backend/accounts/services.py` |
| Root cause | Never built |
| Recommended resolution | First: a written way for staff. Then: a function that removes what the law does not need |
| Dependencies | [PROD-007](#prod-007) |
| Required testing | Ask for both as a test customer |
| Acceptance criteria | Both requests are done within the promised time |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-18: Implemented `export_user_data()` (`GET /api/v1/auth/me/export/`) and `request_account_deletion()` (`POST /api/v1/auth/me/delete/`) in `backend/accounts/services.py`, `views.py`, and `urls.py`, erasing profile/addresses/wishlist while preserving orders, invoices, and audit logs. Verified in `accounts/tests/test_privacy_export_delete.py` (1 passed). 2026-12-21: both are on the shop page `/account`, tested in `frontend/src/__tests__/privacy_card.test.tsx`. Quotes, support messages and 3D files are not erased by this step ([PROD-095](#prod-095)). |

### PROD-092

| | |
| --- | --- |
| Title | Delivery price ignores the weight |
| Priority | P2 |
| Category | Shipping |
| Classification | Resolved blocker |
| Description | The checkout asks for a price for 1 kg, whatever is in the cart. The table *Shipping rates* has no effect. |
| Business impact | Loss on heavy parcels |
| Technical impact | Weight is fixed; the table is not read |
| Evidence | Proved 2026-12-17: own rate of 1.00 ignored, 99.00 charged |
| Affected module | checkout, shipping |
| Affected file paths | `backend/checkout/services.py` |
| Root cause | Never connected |
| Recommended resolution | Add up the weights of the cart; use or remove the table |
| Dependencies | — |
| Required testing | Cart of 5 kg |
| Acceptance criteria | The price matches the courier's |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-20: the checkout adds up the weights of the cart and asks for that price; a product without a weight counts as a parcel of at least 1 kg. The delivery check on the product page sends the weight too. Tested in `checkout/tests/test_weight_and_exclusions.py`. What is left is [PROD-112](#prod-112). |

### PROD-093

| | |
| --- | --- |
| Title | Price lists, tiers and tax mappings do not reach the checkout |
| Priority | P2 |
| Category | Pricing |
| Classification | Resolved blocker |
| Description | The checkout uses the price and rate of the variant, and agreed company prices. |
| Business impact | Staff change a price list and nothing happens |
| Technical impact | Two price sources |
| Evidence | Read in `backend/cart/services.py`, `backend/checkout/services.py` |
| Affected module | pricing, checkout |
| Affected file paths | `backend/pricing/`, `backend/tax/` |
| Root cause | Both were built but not connected |
| Recommended resolution | Decide: connect them or hide the screens |
| Dependencies | — |
| Required testing | Change a tier price |
| Acceptance criteria | Product page and checkout agree |
| Responsible role | Owner, engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21, owner: hide them. Price lists, price list items, quantity tiers and product and variant tax mappings are off the Django admin menu and home page, so nobody sets prices or rates the shop never uses. Their rows stay and the screens open by address; `SHOW_UNCONNECTED_PRICE_SCREENS=true` shows them again. Connecting them to the checkout is later work. Tested in `common/tests/test_unconnected_price_screens.py`. |

### PROD-094

| | |
| --- | --- |
| Title | Shipping opens after the first checked print |
| Priority | P2 |
| Category | Manufacturing |
| Classification | Resolved blocker |
| Description | An order with several prints can ship when one passed the check. |
| Business impact | Incomplete or unchecked parcel |
| Technical impact | The gate looks for any passed job |
| Evidence | `backend/shipping/services.py` |
| Affected module | shipping, manufacturing |
| Affected file paths | `backend/shipping/services.py` |
| Root cause | Written for one job per order |
| Recommended resolution | Ask for all jobs of the order |
| Dependencies | — |
| Required testing | Order with two jobs |
| Acceptance criteria | Both must pass |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-20: every job of the order must have passed or be packed; cancelled jobs and failed ones that were printed again do not count. The message names the jobs that are still open. Tested in `manufacturing/tests/test_ship_gate.py`. |

### PROD-095

| | |
| --- | --- |
| Title | Old data is never removed |
| Priority | P2 |
| Category | Data privacy |
| Classification | Resolved blocker |
| Description | Guest carts, checkout sessions, processed events, return photos, personalised pictures and ticket files stay for ever. |
| Business impact | Privacy; growing cost |
| Technical impact | No cleanup job |
| Evidence | `CELERY_BEAT_SCHEDULE` |
| Affected module | cart, checkout, events, returns, printing, support |
| Affected file paths | `backend/config/settings/base.py` |
| Root cause | Never built |
| Recommended resolution | Decide the periods ([retention](14-compliance/RETENTION_POLICY.md)), then add jobs |
| Dependencies | [PROD-007](#prod-007) |
| Required testing | Old test data |
| Acceptance criteria | Data is gone after the period |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21, owner's yes to 30/30/90 days until the review ([PROD-007](#prod-007)) decides: daily jobs delete guest carts untouched for 30 days (their stock holds are released), checkout sessions unchanged for 30 days, and handled payment webhooks older than 90 days; waiting webhooks stay. Periods: `RETENTION_GUEST_CART_DAYS`, `RETENTION_CHECKOUT_SESSION_DAYS`, `RETENTION_PAYMENT_EVENT_DAYS`. Tested in `checkout/tests/test_retention.py`. 2026-12-29, owner's yes to 180 days until the review decides: daily jobs delete return photos, ticket files and personalised pictures 180 days after the case ended (`RETENTION_CUSTOMER_FILE_DAYS`); the return, ticket or order stays. Tested in `support/tests/test_file_retention.py`. Live since 2026-12-29 (`787d286`). Found after that deploy: every deploy started the 24-hour wait of all daily jobs again, so they hardly ever ran; they now have a fixed time at night (`common/tests/test_beat_schedule.py`), live with the next deploy |

### PROD-096

| | |
| --- | --- |
| Title | Compose for staging does not fit the code |
| Priority | P3 |
| Category | Deployment |
| Classification | Resolved blocker |
| Description | The scheduler gets production settings without the values they need, and nginx stops files above 10 MB. |
| Business impact | None; Render is used |
| Technical impact | Start would fail |
| Evidence | Read in `docker-compose.staging.yml`; not run |
| Affected module | all |
| Affected file paths | `docker-compose.staging.yml`, `infrastructure/nginx/default.conf` |
| Root cause | Settings grew, the file did not |
| Recommended resolution | Repair it or delete it |
| Dependencies | — |
| Required testing | Start the stack |
| Acceptance criteria | All services are healthy |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: checked on the working PC with a throwaway, git-ignored `.env.staging` (deleted afterwards). Every service ran with `config.settings.production`; the API turned healthy, the worker reported *ready*, the scheduler started without errors, the shop answered through nginx, and nginx passed an 11 MB upload on to Django instead of refusing it. Production's start-up check correctly refused to start while Delhivery was in test mode. |

### PROD-097

| | |
| --- | --- |
| Title | Some emails can be lost |
| Priority | P2 |
| Category | Email |
| Classification | Resolved blocker |
| Description | Quote, workshop and low stock emails are sent once. A failure is not repeated. |
| Business impact | A customer misses a quote, which expires |
| Technical impact | Not in the saved queue of order emails |
| Evidence | `backend/quotations/services.py` |
| Affected module | quotations, manufacturing, inventory, support |
| Affected file paths | `backend/quotations/services.py` |
| Root cause | Only order emails were changed |
| Recommended resolution | Send them through the same saved queue |
| Dependencies | [PROD-052](#prod-052) |
| Required testing | Stop the mail server, send a quote |
| Acceptance criteria | The email arrives later |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: quote, workshop and support emails use the saved queue of order emails. The low-stock and stock-difference emails do not: their jobs send them again while the problem lasts. Tested with a mail server that is down, in `notifications/tests/test_direct_emails.py`. |

### PROD-098

| | |
| --- | --- |
| Title | Files and lists that are out of date |
| Priority | P3 |
| Category | Repository |
| Classification | Resolved blocker |
| Description | Results of browser tests are tracked in git; packaging and coverage lists miss some modules. |
| Business impact | None |
| Technical impact | Coverage does not count tax, support, cms, media_master |
| Evidence | `backend/pyproject.toml`; `frontend/test-results/` |
| Affected module | — |
| Affected file paths | `backend/pyproject.toml`, `.gitignore` |
| Root cause | Grew over time |
| Recommended resolution | Remove the results from git; complete the lists |
| Dependencies | — |
| Required testing | CI |
| Acceptance criteria | Coverage counts all modules |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: packaging and coverage lists completed (`tax`, `media_master`, label and support apps). 2026-12-21: `frontend/test-results/` is no longer tracked and is in `.gitignore` (approved by the owner) |

### PROD-099

| | |
| --- | --- |
| Title | Personalised products have no price or payment |
| Priority | P2 |
| Category | Product |
| Classification | Resolved blocker |
| Description | The process ends with a print job, without an order. |
| Business impact | Money is collected outside; no invoice |
| Technical impact | No link to an order |
| Evidence | `backend/printing/services.py` |
| Affected module | printing |
| Affected file paths | `backend/printing/services.py` |
| Root cause | Never built |
| Recommended resolution | Price and order like a print quote; until then use a quote or hide the page |
| Dependencies | [PROD-081](#prod-081) |
| Required testing | Personalised product from design to invoice |
| Acceptance criteria | It has an order, payment and invoice |
| Responsible role | Owner, engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21, owner: hide the page until it has a price and payment. The shop no longer links to it; the page says it is not offered yet and points to a custom print quote; the API refuses new requests (404) unless `PERSONALISED_PRODUCTS_ENABLED=true`. Requests already made go on. A priced flow with order, payment and invoice is later work. Tested in `printing/tests/test_personalised_products.py`. |

### PROD-100

| | |
| --- | --- |
| Title | Return period counts from the wrong day |
| Priority | P2 |
| Category | Returns |
| Classification | Resolved blocker |
| Description | It counts from the last change of the order, not from delivery. *Received* and *inspected* are never set. |
| Business impact | Too long or disputed periods |
| Technical impact | Any change of the order moves the date |
| Evidence | `backend/returns/services.py` |
| Affected module | returns |
| Affected file paths | `backend/returns/services.py` |
| Root cause | Delivery date is not passed |
| Recommended resolution | Use the delivery time of the shipment |
| Dependencies | — |
| Required testing | Order delivered 8 days ago, changed today |
| Acceptance criteria | The return is refused |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-20: the period counts from the courier's delivery time, else from the first time the order became delivered; a later change or a rejected return does not move it. Tested in `returns/tests/test_return_period.py`. The statuses *Received* and *inspected* are still not set by any step; this does not change the period. |

### PROD-101

| | |
| --- | --- |
| Title | Purchase test on WebKit iPad is unreliable on Windows |
| Priority | P3 |
| Category | Testing |
| Classification | Non-blocking improvement |
| Description | It stops now and then at different steps. |
| Business impact | None known |
| Technical impact | Passes on Linux in CI |
| Evidence | [Test run history](10-testing/TEST_RUN_HISTORY.md) |
| Affected module | storefront |
| Affected file paths | `frontend/e2e/` |
| Root cause | Not known |
| Recommended resolution | Try on a real iPad |
| Dependencies | [PROD-031](#prod-031) |
| Required testing | — |
| Acceptance criteria | A purchase on an iPad works |
| Responsible role | Engineering |
| Status | Open |
| Resolution notes | 2026-12-29: CI buys on Linux in WebKit with the size of an iPad (`webkit-tablet`), for every change. Only the try on a real iPad is left |

### PROD-102

| | |
| --- | --- |
| Title | Cookies allow other sites in production |
| Priority | P3 |
| Category | Security |
| Classification | Resolved blocker |
| Description | `SameSite` is `None` by default, from the time when shop and API had different addresses. |
| Business impact | Small |
| Technical impact | Only the CSRF token protects |
| Evidence | `backend/config/settings/production.py` |
| Affected module | config |
| Affected file paths | `backend/config/settings/production.py` |
| Root cause | No longer needed since [PROD-031](#prod-031) |
| Recommended resolution | Set both to `Lax` by the environment, test sign-in, then change the default |
| Dependencies | [PROD-031](#prod-031) |
| Required testing | Sign-in and upload |
| Acceptance criteria | Everything works with `Lax` |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: the default in production is now `Lax` for both cookies; `None` can still be set through the environment. The shop passes `/api/v1` through its own address, so the browser only talks to one site; the local stack and the browser tests already ran this way with `Lax`. Tested in `common/tests/test_production_cookies.py`. Sign-in on the live shop after the next deploy is still to be checked by a person. |

### PROD-103

| | |
| --- | --- |
| Title | No content security policy |
| Priority | P3 |
| Category | Security |
| Classification | Resolved blocker |
| Description | Browsers get no list of allowed scripts. |
| Business impact | Injected script would run |
| Technical impact | Other security headers are set |
| Evidence | No match in `frontend/next.config.ts` |
| Affected module | storefront |
| Affected file paths | `frontend/next.config.ts` |
| Root cause | Never added |
| Recommended resolution | Start in report mode, allow Razorpay and Cloudinary |
| Dependencies | — |
| Required testing | Purchase with the policy on |
| Acceptance criteria | No blocked script |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-22: enforced. A Razorpay test payment on the live shop (order `AVN-20261221-A378C60A`, paid) produced no reports from shop page to payment, after the browser tests in all browsers had shown none. The shop now sends `Content-Security-Policy` (`frontend/src/lib/csp.ts`); the browser tests still fail on any violation. |

### PROD-104

| | |
| --- | --- |
| Title | One person can create and approve a stock change |
| Priority | P3 |
| Category | Authorization |
| Classification | Resolved blocker |
| Description | The approver is recorded but may be the creator. |
| Business impact | Theft is easier to hide |
| Technical impact | No comparison of both people |
| Evidence | `backend/inventory/wms_services.py` |
| Affected module | inventory |
| Affected file paths | `backend/inventory/wms_services.py` |
| Root cause | No such rule was asked for |
| Recommended resolution | Decide; refuse the same person above a limit |
| Dependencies | — |
| Required testing | Approve an own adjustment |
| Acceptance criteria | Behaviour matches the decision |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-21, owner: above a limit. A stock adjustment of more than `STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT` units (10) must be approved by someone other than the person who asked for it, superusers included; one without a known asker always needs a second person. Changes written by a stock count are exempt. 2026-12-27: the staff stock page and *Quick adjust warehouse stock* skipped the rule; larger changes from both now wait too. Tested in `inventory/tests/test_adjustment_second_person.py`. |

### PROD-105

| | |
| --- | --- |
| Title | Sender of a support email is not checked |
| Priority | P3 |
| Category | Security |
| Classification | Resolved blocker |
| Description | A mail with a ticket number is added as the customer's, whoever sent it. |
| Business impact | False messages in a ticket |
| Technical impact | Only the provider's secret is checked |
| Evidence | `backend/support/services.py` |
| Affected module | support |
| Affected file paths | `backend/support/services.py` |
| Root cause | Left out |
| Recommended resolution | Mark mails from another address |
| Dependencies | [PROD-017](#prod-017) |
| Required testing | Mail from another address |
| Acceptance criteria | Staff see a warning |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: a mail from another address than the ticket's is kept as an internal note for staff, marked with its sender, and is never shown as the customer's. Tested in `support/tests/test_inbound_sender.py`. |

### PROD-106

| | |
| --- | --- |
| Title | Any staff member may merge product tags |
| Priority | P3 |
| Category | Authorization |
| Classification | Resolved blocker |
| Description | The page of the tag library checks only for staff. |
| Business impact | Mixed-up tags |
| Technical impact | — |
| Evidence | Noted 2026-12-13; not checked again |
| Affected module | catalog |
| Affected file paths | `backend/catalog/admin.py` |
| Root cause | Page of a library |
| Recommended resolution | Remove or protect the action |
| Dependencies | [PROD-080](#prod-080) |
| Required testing | Limited staff account |
| Acceptance criteria | Refused |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: confirmed: a staff account with only the right to view tags could merge them. The merge now needs the rights to add and change tags. Tested in `common/tests/test_locked_statuses.py`. |

### PROD-107

| | |
| --- | --- |
| Title | 47 findings in the base images need a yes |
| Priority | P2 |
| Category | Security |
| Classification | Resolved blocker |
| Description | High findings in Debian packages without a fix. The app does not use them. |
| Business impact | Low |
| Technical impact | Nothing to install |
| Evidence | CI scan 2026-12-14; [written exception](09-security/SECURITY_FINDINGS.md) |
| Affected module | all |
| Affected file paths | `backend/Dockerfile` |
| Root cause | No fix exists |
| Recommended resolution | Read and approve the exception; look again each month |
| Dependencies | — |
| Required testing | CI scan |
| Acceptance criteria | Approval with name and date |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-21, owner: exception approved for the HIGH findings in Debian packages that have no fix; the app does not use those packages. Review monthly, next by 2027-01-21. CI still fails as soon as any finding has a fix ([written exception](09-security/SECURITY_FINDINGS.md#written-exceptions)). |

### PROD-108

| | |
| --- | --- |
| Title | Two flags are not in the list |
| Priority | P3 |
| Category | Configuration |
| Classification | Resolved blocker |
| Description | `sms_notifications` and `show_low_stock_count` are read but never created. |
| Business impact | Staff do not know them |
| Technical impact | A missing flag counts as off |
| Evidence | `backend/common/flags.py` |
| Affected module | common |
| Affected file paths | `backend/notifications/services.py`, `backend/inventory/services.py` |
| Root cause | Forgotten |
| Recommended resolution | Add them to the default list |
| Dependencies | — |
| Required testing | Open *Feature flags* |
| Acceptance criteria | Both are there |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: both are listed and created, switched off, and also `bambu_lab_connector`, which was listed but never created (migration `common.0007`). Tested in `common/tests/test_flag_list.py`, which compares the list with the code. |

### PROD-109

| | |
| --- | --- |
| Title | Old restore script is dangerous |
| Priority | P3 |
| Category | Backup |
| Classification | Resolved blocker |
| Description | It writes into the existing database and then fails or doubles rows. |
| Business impact | Damage in an emergency |
| Technical impact | — |
| Evidence | `scripts/restore.ps1`, read |
| Affected module | database |
| Affected file paths | `scripts/restore.ps1` |
| Root cause | Older than the drill script |
| Recommended resolution | Remove it, or refuse a database that is not empty |
| Dependencies | — |
| Required testing | — |
| Acceptance criteria | Only one way to restore |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: the script checks first and refuses a database that has tables, or one it cannot check. Tested with a stand-in for `docker`, not with a real backup. |

### PROD-110

| | |
| --- | --- |
| Title | Warranty claim cannot point to a ticket |
| Priority | P3 |
| Category | Data integrity |
| Classification | Resolved blocker |
| Description | The field holds a number, tickets have a UUID. |
| Business impact | None today; the field is unused |
| Technical impact | Wrong type |
| Evidence | `backend/returns/models.py` |
| Affected module | returns, support |
| Affected file paths | `backend/returns/models.py` |
| Root cause | Ticket IDs changed |
| Recommended resolution | Change the type when claims and tickets are connected |
| Dependencies | — |
| Required testing | — |
| Acceptance criteria | A claim opens its ticket |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21, owner's approval of the migration: the unused number column `support_ticket_id` is dropped (`returns/0009`; it stops instead if any claim holds a value). A ticket already names its claim (`warranty_claim_id`), and the claim screen now lists those tickets as links, in the list and on the claim. Tested in `returns/tests/test_warranty_ticket_link.py`. |

### PROD-111

| | |
| --- | --- |
| Title | Planned pages do not appear by themselves |
| Priority | P3 |
| Category | Content |
| Classification | Resolved blocker |
| Description | Wagtail's job for future dates is not scheduled. |
| Business impact | Late announcements |
| Technical impact | `publish_scheduled_pages` is not in the schedule |
| Evidence | `CELERY_BEAT_SCHEDULE` |
| Affected module | editorial |
| Affected file paths | `backend/config/settings/base.py` |
| Root cause | Never added |
| Recommended resolution | Add it to the schedule |
| Dependencies | [PROD-030](#prod-030) |
| Required testing | Page with a future date |
| Acceptance criteria | It appears on time |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: a job every 5 minutes runs Wagtail's `publish_scheduled`. Tested in `editorial/tests/test_scheduled_pages.py`. Needs the worker ([PROD-030](#prod-030)). |

### PROD-112

| | |
| --- | --- |
| Title | Delivery prices stop rising at 2 kg |
| Priority | P1 |
| Category | Shipping |
| Classification | Resolved blocker |
| Description | The price steps are fixed in the code. With Delhivery: 70.00 up to 500 g, 99.00 up to 2 kg, 149.00 for everything above. A parcel of 11 kg costs the customer the same as one of 3 kg. The table *Shipping rates* in Django admin still has no effect. |
| Business impact | Loss on heavy parcels, such as packs of 10 spools |
| Technical impact | Prices can only be changed by a developer |
| Evidence | `get_rates` in `backend/integrations/shipping.py`; nothing reads `ShippingRate` |
| Affected module | shipping, checkout |
| Affected file paths | `backend/integrations/shipping.py`, `backend/shipping/models.py` |
| Root cause | First prices were placeholders; the table was never connected |
| Recommended resolution | The owner decides the price per weight from the Delhivery contract; then put the steps into the table and read it, or remove the table |
| Dependencies | [PROD-022](#prod-022) |
| Required testing | Carts of 0.5, 2, 5 and 11 kg |
| Acceptance criteria | The price covers what the courier charges |
| Responsible role | Owner |
| Status | Resolved |
| Resolution notes | 2026-12-22, owner: a price per extra kilogram. 70 up to 500 g, 99 up to 2 kg, 149 up to 3 kg, then `DELIVERY_PRICE_PER_EXTRA_KG` (40) for every started kilogram above 3 kg: 11 kg costs 469. When the courier cannot be reached, checkout charges the same price, never less than 149. The *Shipping rates* table in Django admin still has no effect. Tested in `integrations/tests/test_delivery_price_by_weight.py`. Product weights must be filled in, or every parcel counts as 1 kg. |

### PROD-113

| | |
| --- | --- |
| Title | Company orders are cancelled after 30 minutes |
| Priority | P2 |
| Category | B2B |
| Classification | Resolved blocker |
| Description | An order made from a purchase order waits for payment like a shop order. The job for unpaid orders cancels it after 30 minutes, also when the company has credit terms of 30 days. The purchase order stays *converted* and cannot be converted again. |
| Business impact | Companies cannot buy on credit, and hardly by bank transfer |
| Technical impact | `expire_unpaid_orders` looks only at status and age |
| Evidence | Proved 2026-12-21: a purchase order with `net_30`, converted, 31 minutes old: order *cancelled*, purchase order *converted_to_order* |
| Affected module | payments, orders, b2b |
| Affected file paths | `backend/payments/services.py`, `backend/b2b/services.py` |
| Root cause | The job was written for the shop checkout |
| Recommended resolution | Do not expire orders from purchase orders; the owner decides when goods on credit may be shipped and who marks them as paid |
| Dependencies | [PROD-048](#prod-048), [PROD-054](#prod-054) |
| Required testing | Convert with and without credit terms; run the job after 31 minutes |
| Acceptance criteria | The order stays, and can be shipped by the agreed rule |
| Responsible role | Owner, engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: owner decision: a prepaid company order waits 7 days; one on credit is never cancelled for being unpaid and may be shipped first. Finance records the bank payment in Django admin (role finance), and the invoice then carries the company GSTIN. Tested in `b2b/tests/test_company_order_payment.py`. Open questions: [PROD-054](#prod-054) for when a credit order gets its invoice, [PROD-114](#prod-114), [PROD-115](#prod-115). |

### PROD-114

| | |
| --- | --- |
| Title | Bank payments are refunded outside the system |
| Priority | P3 |
| Category | Payments |
| Classification | Resolved blocker |
| Description | When a company order paid by bank transfer is cancelled or returned, the system cannot send the money back. It records the difference *refund due* for finance. |
| Business impact | Finance pays back by hand and no credit note is issued by itself |
| Technical impact | `issue_refund` refuses payments with the provider `bank_transfer` |
| Evidence | `b2b/tests/test_company_order_payment.py::test_refund_of_a_bank_payment_is_left_to_finance` |
| Affected module | payments |
| Affected file paths | `backend/payments/services.py` |
| Root cause | Bank payments were added on 2026-12-21 for company orders; refunds were left out |
| Recommended resolution | An action for finance that records a bank refund with its reference and issues the credit note |
| Dependencies | [PROD-035](#prod-035) |
| Required testing | Cancel and return a bank-paid order |
| Acceptance criteria | Refund and credit note recorded, difference closed |
| Responsible role | Finance, engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: finance pays back by bank, then records it with the bank reference (UTR): *Orders* → *Record bank refund of a cancelled company order*, or for a return, the bank reference field of *Inspect and refund / reject* (also `bank_reference` in the staff API). The refund is saved as processed, the credit note is issued and the *refund due* difference is closed; nothing is sent to Razorpay. A reference counts once, and only for bank payments. Without one, the refund is still refused. Tested in `b2b/tests/test_company_order_payment.py`. |

### PROD-115

| | |
| --- | --- |
| Title | Company invoice may leave out the GSTIN |
| Priority | P2 |
| Category | Invoices |
| Classification | Resolved blocker |
| Description | A company order paid online gets its invoice from the payment job, and a missing one is issued from the customer's invoice list; both issue it without the buyer's GSTIN. Only the company invoice request and the bank payment pass the GSTIN. Since an invoice never changes, the company cannot claim input tax on it. |
| Business impact | Companies need their GSTIN on the invoice |
| Technical impact | `issue_invoice_for_order_task(order.pk)` without GSTIN |
| Evidence | Seen in the code on 2026-12-21, not tested: `payments/services.py` `mark_payment_captured`, `invoices/services.py` `ensure_invoices_for_user` |
| Affected module | payments, invoices, b2b |
| Affected file paths | `backend/payments/services.py`, `backend/invoices/services.py` |
| Root cause | The invoice job was written for the shop |
| Recommended resolution | Pass the company GSTIN wherever a company order's invoice is issued; check with the accountant |
| Dependencies | [PROD-054](#prod-054) |
| Required testing | Pay a company order online; open the invoice list first |
| Acceptance criteria | Every company invoice has the GSTIN |
| Responsible role | Accountant, engineering |
| Status | Resolved |
| Resolution notes | 2026-12-21: confirmed: online payment, the catch-up job and the invoice list issued company invoices without the GSTIN (the new tests failed without the fix). Now the invoice looks up the company of the order when no GSTIN is given. Tested in `b2b/tests/test_company_invoice_gstin.py`. Approved by the owner; the accountant has not checked it yet. Invoices issued before cannot change |

### PROD-116

| | |
| --- | --- |
| Title | CI ignores a Pillow advisory that has no fix yet |
| Priority | P3 |
| Category | Security |
| Classification | Non-blocking improvement |
| Description | GHSA-rr9w-vmjp-9cg9 (medium, published 2026-12-22): in Pillow 13.0.0 and older, ImageMath's integer divide and modulo crash the process on `INT32_MIN / -1`, reachable with a crafted TIFF. Pillow has no fixed version yet. The backend audit in CI ignores this one ID so that it keeps catching every other advisory. |
| Business impact | None today: the shop never runs ImageMath |
| Technical impact | `pip-audit --ignore-vuln GHSA-rr9w-vmjp-9cg9` in `.github/workflows/ci.yml` |
| Evidence | Main's CI failed on 2026-12-22 at `0060b41` (`Security audit (pip-audit)`); `pip-audit -r requirements.lock` lists only this advisory; no `ImageMath` in `backend/` |
| Affected module | CI, all apps that read images |
| Affected file paths | `.github/workflows/ci.yml`, `backend/requirements.lock`, `backend/pyproject.toml` |
| Root cause | The advisory came out before the fix |
| Recommended resolution | When Pillow releases the fix: raise `pillow` in `requirements.lock` (and the lower bound in `pyproject.toml`), remove the `--ignore-vuln`, run both test suites |
| Dependencies | — |
| Required testing | CI's `Security audit (pip-audit)` passes without the ignore |
| Acceptance criteria | No ignored advisory in CI |
| Responsible role | Engineering |
| Status | Open |
| Resolution notes | 2026-12-22: ignore approved by the owner. Never ignore another ID this way without the owner's OK and an entry here. 2026-12-29: checked again, Pillow 13.0.0 is still the newest version and has no fix |

### PROD-117

| | |
| --- | --- |
| Title | Browsers block the upload of 3D files |
| Priority | P1 |
| Category | Frontend |
| Classification | Resolved blocker |
| Description | The shop's content security policy does not allow api.avnnexora.com, where the browser sends 3D files. |
| Business impact | No customer can order a custom print |
| Technical impact | The server's part works, so only a browser shows the fault |
| Evidence | Live shop 2026-12-28: `connect-src` has no API address, and a PUT to it from the page ends in a policy violation |
| Affected module | storefront, printing |
| Affected file paths | `frontend/next.config.ts`, `frontend/Dockerfile`, `docker-compose.yml` |
| Root cause | The policy used `INTERNAL_API_URL`, which the Docker build never gets. It did not show while shop and API shared one address |
| Recommended resolution | Give the build `PUBLIC_API_ORIGIN` and use it in the policy; deploy |
| Dependencies | — |
| Required testing | Upload a file in a browser on the live shop |
| Acceptance criteria | The upload ends with a checked file |
| Responsible role | Engineering |
| Status | Resolved |
| Resolution notes | 2026-12-28: fixed in code, tested in `frontend/src/__tests__/next_config_csp.test.ts`. 2026-12-28, live shop at `0fbac3e`: a 10,396,684-byte STL chosen on `/custom-print` in a browser was uploaded and checked (*Analysis: Ok*), with no browser error |

### PROD-118

| | |
| --- | --- |
| Title | Product pages do not name origin or manufacturer |
| Priority | P1 |
| Category | Legal |
| Classification | Confirmed blocker |
| Description | No product page shows the country of origin or the manufacturer, packer or importer. |
| Business impact | Indian rules for online shops generally ask for these details; the lawyer confirms which |
| Technical impact | Products have no field for them; only the label templates do |
| Evidence | All 55 product pages read on 2026-12-28 |
| Affected module | catalog, storefront |
| Affected file paths | `backend/catalog/models.py` |
| Root cause | Never built |
| Recommended resolution | Ask the lawyer which details are needed, add the fields, fill them in, show them on the page |
| Dependencies | [PROD-006](#prod-006) |
| Required testing | Open products of both kinds |
| Acceptance criteria | Every product on sale shows the agreed details |
| Responsible role | Owner, lawyer |
| Status | Open |
| Resolution notes | 2026-12-28: the fields are built and the product page shows them. 2026-12-29: the owner says that their own business makes all products, filaments too, in India; all 55 products on sale are of the brand AVN Nexora. The fields are live at `36b0612` and filled in: all 55 products on sale give India and the same manufacturer, no packer or importer. 2026-12-30: all 55 products on sale are marked *made by us*, so name, legal name and address follow the seller record; India as origin. The 110 printed variants on sale had no MRP and a stored GST rate of 0%; they now have 18% and the price plus 18% as MRP, compared before and after: no price changed. The texts of 11 products no longer sound like a toy. Still open: the accountant's yes to rates, HSN codes (`000044-01` has 9405) and rounding of the MRP; the lawyer's yes, also for the spool labels and boxes, and whether the Ganesha paint kit and figures sold with paints need a BIS licence |

### PROD-119

| | |
| --- | --- |
| Title | Filaments have no photos |
| Priority | P2 |
| Category | Content |
| Classification | Non-blocking improvement |
| Description | All 16 filament products show a drawn spool instead of a photo. |
| Business impact | Customers buy less without a real picture |
| Technical impact | The page says *Illustration, not the exact product* |
| Evidence | Live catalogue 2026-12-28: 39 printed products have a picture that loads, 16 filaments have none |
| Affected module | catalog |
| Affected file paths | — |
| Root cause | Photos have not been taken |
| Recommended resolution | Take photos and add them in Django admin |
| Dependencies | — |
| Required testing | Open each filament |
| Acceptance criteria | Every filament has a real photo |
| Responsible role | Owner |
| Status | Open |
| Resolution notes | — |

## Keeping this file up to date

- **New finding:** next free number, all fields, evidence that somebody else can repeat. Never use a number twice.
- **Solved:** set *Classification* to *Resolved blocker* and *Status* to *Resolved*; write date, commit and test into *Resolution notes*; move the row to the resolved table. Never delete a finding.
- **Change of priority:** write the reason into *Resolution notes*.
- **Summary and checklist:** count again after every change. `python scripts/validate_docs.py` in `backend` compares the numbers with the details.
- **PASS** needs evidence from production or, where the row says so, from CI. Without access, write NOT VERIFIED.
- **Who decides:** only the project owner changes the recommendation to GO. CONDITIONAL GO needs a written list of conditions, dates and people, and no open P0.

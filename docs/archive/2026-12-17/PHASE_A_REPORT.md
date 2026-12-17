> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Final report: priority fixes and Phase A (PF, A1 to A6)

2026-12-14, updated 2026-12-15 after the courier repair and the production setup. **Recommendation: NO-GO.** This is a recommendation only; the project owner decides, and the launch
status stays NO-GO until the live payment and refund check, the restore evidence and the professional review are complete.

Unless stated, tests ran on PostgreSQL 17.4 with **fake** payment, courier, email, Cloudinary and virus-scan services.

## 1. Defects found

Paths are under `backend/` unless they start with `frontend/`. Defects from before PF (numbers 1 to 37) are in
[`F1_REPORT.md`](F1_REPORT.md) to [`F4_REPORT.md`](F4_REPORT.md); L-36 to L-42 are in [`LAUNCH_GATE.md`](LAUNCH_GATE.md).

### Open

| Severity | Defect | File | Tracked |
| --- | --- | --- | --- |
| Medium | Razorpay test key and secret remain in public git history | git history | L-24 |
| Not rated | Company orders never take stock, so the shop can sell the same units | `b2b/services.py` | L-48 |
| Not rated | Stock in a "not sellable" bin is sold | `inventory/` | L-49 |
| Not rated | Emails queued while Redis is down are lost | `notifications/` | L-52 |
| Low | Company members can get a tax invoice before paying | `invoices/` | L-54 |
| Unknown | Guest purchase stops responding on WebKit iPad, on Windows only; passes in GitHub CI | not found | [`TESTING.md`](TESTING.md) |

### Fixed

| Session | Severity | Defect | Fixed in | Test |
| --- | --- | --- | --- | --- |
| PF | High | A repeated webhook broke the surrounding transaction | `payments/views.py` | `payments/tests/test_webhook_idempotency.py` |
| PF | High | A resent payment webhook was ignored after a failed first delivery, so the order stayed unpaid (L-43) | `payments/views.py` | same file, `test_resent_webhook_is_processed_if_the_first_delivery_broke_off` |
| PF | High | Gaps in invoice and credit note numbers (L-44) | `invoices/services.py` | `invoices/tests/test_invoices.py`; `checkout/tests/test_seller.py` (100 orders at once) |
| PF | Medium | About 25 staff changes could save without their audit record | services and views of several apps | `common/tests/test_transaction_guard.py` |
| PF | Low | One bad CSV row could break the rows after it | `media_master/csv_io.py`, `common/admin_mixins.py` | same file, `test_a_bad_csv_row_does_not_break_the_rows_after_it` |
| A1 | Low | Financial year started at 05:30 on 1 April (L-46) | `invoices/services.py` | `checkout/tests/test_seller.py`, `test_financial_year_starts_at_midnight_in_india` |
| A1 | High | Staff could type stock, cart holds and transfer states in Django admin without stock moving | `inventory/admin.py` | `inventory/tests/test_stock_paths.py`, `test_admin_*` |
| A1 | High | Cancelling an order from a company purchase order added stock that was never taken | `inventory/services.py` | same file, `test_cancelling_an_order_that_never_took_stock_adds_none` |
| A1 | High | Saving a stock record could undo a sale made at the same moment | `inventory/admin.py` | same file, `test_admin_damage_edit_keeps_a_sale_made_meanwhile` |
| A1 | Medium | Transfers were not recorded against the right bin | `inventory/wms_services.py` | same file, `test_transfer_takes_stock_from_the_bin_that_has_it` |
| A1 | Medium | Returned items could go to the wrong warehouse | `returns/services.py` | same file, `test_return_restock_goes_back_to_the_warehouse_that_shipped` |
| A1 | Medium | The Stock Levels menu opened the old table | `config/settings/base.py` | same file, `test_admin_menu_links_to_the_live_stock_table` |
| A1 | Low | The stock report counted closed warehouses | `inventory/wms_services.py` | same file, `test_report_total_matches_the_storefront_when_a_warehouse_is_closed` |
| A1 | Low | Double-clicking Dispatch caused a server error | `inventory/wms_services.py` | same file, `test_transfer` |
| A1 | Medium | A late courier update moved a delivered parcel back to in transit | `shipping/services.py` | `shipping/tests/test_shipping.py` |
| A1 | Low | The stock mismatch log left out the item | `inventory/reconciliation.py` | `inventory/tests/test_stock_reconciliation.py` |
| A1 | Medium | Payments were dated by when they started, not when the money arrived | `payments/models.py`, `payments/services.py` | `accounting/tests/test_accounting_export.py`, `test_a_payment_counts_on_the_day_the_money_arrived` |
| A2 | Medium | The return form offered custom prints, which are always refused | `frontend/src/components/storefront/ReturnRequestForm.tsx` | `frontend/src/__tests__/account_records.test.tsx` |
| A2 | Medium | A new support ticket could vanish from the page | `frontend/src/app/support/page.tsx` | `frontend/src/__tests__/support_page.test.tsx` |
| A2 | Low | "No orders found" was shown when loading had failed | `frontend/src/app/orders/page.tsx` | `account_records.test.tsx` |
| A2 | Low | Blank tracking number before the courier issued one | `frontend/src/app/tracking/TrackingForm.tsx` | `account_records.test.tsx` |
| A2 | Low | Wrong API description for removing a cart item | `cart/views.py` | `common/tests/test_response_contract.py` |
| A3 | Medium | A renamed web page or program could be published as a picture | `common/upload_checks.py` | `common/tests/test_private_files.py`, `test_a_renamed_file_is_never_published` |
| A3 | Medium | Invoices and support attachments were in the public media folder | `common/private_files.py` | same file, `test_invoices_and_credit_notes_never_leave_the_server` |
| A3 | Medium | Invoice PDFs were lost when the host wiped its disk | `invoices/services.py` | same file, `test_invoice_is_rebuilt_the_same_when_its_file_is_gone` |
| A3 | Medium | A Cloudinary outage crashed uploads and could mark a model as missing | `common/media_service.py`, `printing/tasks.py` | same file, `test_outage_gives_a_clear_503…`, `test_model_check_is_tried_again…` |
| A3 | Medium | Nobody could open support attachments | `support/views.py`, `support/admin.py` | same file, `test_staff_open_the_files_from_django_admin` |
| A3 | Low | Return photos could only be public web links | `returns/views.py` | same file, `test_return_photos_are_uploaded_not_linked` |
| A3 | Low | Broken pictures in the shop | `frontend/src/components/media/FallbackImage.tsx` | `frontend/src/__tests__/image_fallback.test.tsx` |
| A3 | Low | Staging and production pictures could share a folder | `common/media_service.py` | `test_private_files.py`, `test_uploads_use_the_configured_folder` |
| A4 | High | With Redis down a payment hung for 64 s and was not recorded | `common/queueing.py`, `payments/` | `common/tests/test_outages.py`, `test_payment_is_recorded_while_the_queue_is_down` |
| A4 | High | A paid order could be cancelled as unpaid after a long worker stop | `payments/services.py` | same file, `test_waiting_payment_is_taken_before_unpaid_orders_expire` |
| A4 | Medium | Sentry never worked: its package was missing | `pyproject.toml`, `config/sentry.py` | same file, `test_sentry_receives_errors_without_personal_data` |
| A4 | Medium | No alerts for webhooks, server errors, mismatches or a stopped worker | `common/metrics.py`, `infrastructure/observability/` | same file; `promtool` tests in CI |
| A4 | Medium | With the database down the shop said "No matching products" | `frontend/src/services/catalog.ts` | `frontend/src/__tests__/outage_pages.test.ts` |
| A4 | Low | Some old invoices were not found after a restore | `common/private_files.py` | `test_private_files.py`, `test_restored_invoice_file_is_found_on_a_new_server` |
| A5 | High | Any customer could attach another customer to a company and read their email and orders | `b2b/services.py` | `common/tests/test_access_by_role.py`, `test_a_company_admin_cannot_attach_other_customers` |
| A5 | High | A company could order at prices it typed itself | `b2b/services.py` | same file, `test_a_company_cannot_order_at_its_own_prices` |
| A5 | Medium | Warranty on anyone's order, for any length | `returns/services.py`, `returns/views.py` | same file, `test_warranty_needs_the_customers_own_order` |
| A5 | Medium | Razorpay test key in an archived document (removed from the file) | `docs/archive/` | none; checked by a search |
| A5 | Low | Warranty claims on another customer's serial number | `returns/services.py` | same file, `test_warranty_claim_needs_the_customers_own_registration` |
| A5 | Low | Four routes answered 500 for an unknown number | `returns/views.py`, `manufacturing/views.py` | same file, `test_a_signed_in_customer_never_gets_a_server_error` |
| A5 | Low | Compiler and `pip` in the server images | `Dockerfile`, `Dockerfile.analysis` | image scan in CI |
| After A6 | High | Courier requests had no address, customer or items; missing tracking numbers were made up; production could use the fake courier unnoticed (L-56) | `integrations/shipping.py`, `shipping/services.py`, `returns/services.py`, `common/checks.py` | `shipping/tests/test_shiprocket.py` |
| After A6 | Medium | One unreadable tracking number stopped tracking for every parcel, and each new courier event repeated the older ones | `shipping/services.py`, `integrations/shipping.py` | same file, `test_repeated_polls_do_not_repeat_events_and_one_failure_does_not_stop_the_rest` |
| After A6 | High | PIN codes under embargo at Delhivery were shown as deliverable | `integrations/shipping.py` | `shipping/tests/test_delhivery.py` |
| After A6 | High | Production could start without working email, and its links opened `http://localhost`, so no new customer could sign in (L-59) | `common/checks.py`, `config/settings/production.py` | `common/tests/test_mail_settings.py` |
| After A6 | Medium | With the mail server down, sign-up and password reset crashed, and the answer showed who has an account | `accounts/services.py` | same file, `test_password_reset_without_mail_server_answers_the_same_for_everyone` |
| After A6 | Medium | A customer who lost the verification email could never sign in (L-58) | `accounts/services.py`, `accounts/views.py`, `frontend/src/components/storefront/ResendVerification.tsx` | `accounts/tests/test_resend_verification.py` |
| Separate work | High | The Django admin and Wagtail logins skipped two-step login (L-55) | `accounts/two_step.py` | `accounts/tests/test_two_step_staff.py` |
| Separate work | Medium | A one-time sign-in code could be used again for about 90 s (L-15) | `accounts/services.py` | `accounts/tests/test_totp_single_use.py` |

## 2. Test results

A6 changed documents only, so no test suite was run again. These are the A5 results on the code in commit `2254256`;
`3708e71` after it changed only the two backend Dockerfiles and documents.

| Suite | Passed | Failed | Skipped, and why |
| --- | --- | --- | --- |
| Backend, PostgreSQL | 1289 | 0 | 4: need Razorpay test keys. All 4 passed with test keys on 2026-12-13 |
| Backend, SQLite | 1165 | 0 | 128: need PostgreSQL features, or the Razorpay keys |
| Money and company tests, one transaction per request | 294 | 0 | 1: needs Razorpay test keys |
| Shop unit tests | 185 | 0 | 0 |
| Playwright, Chromium, local | 97 | 1 | The guest purchase failed while the local database was slow to connect; it then passed 5 of 5 |
| Playwright in GitHub CI (run 49326865804): Chromium, Firefox, WebKit, tablet, phone | all jobs passed | 0 | The only failed job was the image scan; fixed in `3708e71`, where every job passed (run 49330394013) |

After the courier repair (L-56), 2026-12-15, with the two-step login changes already in `main`, not yet in CI:

| Suite | Passed | Failed | Skipped, and why |
| --- | --- | --- | --- |
| Backend, PostgreSQL | 1347 | 0 | 4: need Razorpay test keys |
| Backend, SQLite | 1223 | 0 | 128: need PostgreSQL features, or the Razorpay keys |
| Money and company tests, one transaction per request | 321 | 0 | 1: needs Razorpay test keys |
| Playwright, Chromium, local | 96 | 2 | Staff sign-in and picking a colour timed out in the full run. Run alone, both passed twice. Probably load on this computer; the cause is not proven |

After the production setup, 2026-12-15, not yet in CI (details and a rehearsal in [`TESTING.md`](TESTING.md)):

| Suite | Passed | Failed | Skipped, and why |
| --- | --- | --- | --- |
| Backend, PostgreSQL | 1392 | 0 | 4: need Razorpay test keys |
| Backend, SQLite | 1268 | 0 | 128: need PostgreSQL features, or the Razorpay keys |
| Money and company tests, one transaction per request | 354 | 0 | 1: needs Razorpay test keys |
| Playwright, Chromium, local | 98 | 0 | 0 |

| Accessibility and speed | Result |
| --- | --- |
| axe, 25 pages, light and dark (A2) | 0 violations |
| Lighthouse accessibility, 5 pages, mobile and desktop (A2) | 100 on all (target 90) |
| Lighthouse performance, mobile / desktop (A2) | Home 90 / 87, category 85 / 99, product 90 / 100 |
| Largest content shown, mobile (A2) | Home 2.54 s, category 3.09 s, product 1.01 s |
| Load, 20 users for 2 minutes (F3, Windows development server) | 0 failures, 10.7 requests/s, API median about 0.9 s. The targets in [`PERFORMANCE.md`](PERFORMANCE.md) have **not** been shown to be met |

## 3. Status of every item

Owners are roles and dates are proposals until real names are agreed.

| Item | Status | Blocker, owner, date |
| --- | --- | --- |
| PF1 Webhooks, PF2 transactions, PF3 lint and CI | Implemented, tested | — |
| PF4 Razorpay sandbox tests | Tested in test mode | — |
| PF5 Seller review | Done | — |
| P1.1 Seller | Implemented, tested | Real details and number format: owner with the accountant, 2027-01-08 (L-06, L-47) |
| P1.2 Sales channel | Implemented, tested | — |
| P1.3 Stock check, P1.4 domain events | Implemented, tested | Need the background worker: owner, before launch (L-30) |
| P1.5 Accounting export | Implemented, tested | Worker (L-30); accountant's review, 2027-01-08 (L-06) |
| A2 Regression | Tested, also in CI | — |
| A3 Files and Cloudinary | Implemented, tested | Live account **externally blocked**: infrastructure lead, 2026-12-18 (L-05) |
| A4 Operations | Tested locally | Production-size restore **externally blocked**: owner with the infrastructure lead, 2026-12-29 (L-08). Alert routing: infrastructure lead, 2026-12-22 (L-11). Staging drills: 2026-12-29 (L-09, L-10) |
| A5 Security and documents | Tested, also in CI | Owner approves the exception for 47 Debian findings without a fix, before launch |
| A6 Live payment and refund | **Externally blocked** | Owner, 2026-12-22 (L-01, L-02) |
| A6 Live shipment | Connections built for Delhivery (used first) and Shiprocket (L-56); the shipment is **externally blocked** | Operations lead, 2026-12-23 (L-03, L-22) |
| A6 Accountant and lawyer | **Externally blocked** | Owner, 2027-01-08 (L-06, L-07) |
| A6 Keyboard and screen-reader pass | **Externally blocked** (needs a person) | QA lead, 2027-01-05 (L-14) |
| A6 Soft launch | **Externally blocked** | Owner, after the items above |

## 4. Not verified

- **Live services:** real money, a real courier, Cloudinary, email to an inbox, ClamAV, Sentry. No accounts or keys here.
- **Delhivery and Shiprocket themselves:** no accounts. The requests were checked against stand-ins built from their published references.
- **Anything needing the worker on staging:** invoices, emails, daily checks. The worker is not running there (L-30).
- **Recovery of a task from a crashed worker:** the local Redis 5 is too old for it.
- **Real-size restore, and speed under real load:** no production-size data or server.
- **Manual accessibility:** automated checks do not replace a person.

## 5. Recommendation

**NO-GO.** The core shop works in tests, and every critical or high defect found is fixed in code. These stand in the way:

1. No real courier shipment or return has been made (L-03).
2. No live payment or refund has been done (L-01, L-02).
3. No production-size restore has been reviewed by the owner (L-08).
4. No accountant or lawyer has reviewed the shop (L-06, L-07).
5. Production does not exist yet (L-60): no server, email provider or background worker (L-30). The owner arranges these; the steps are in [`PRODUCTION_RENDER.md`](PRODUCTION_RENDER.md).

**Gate G-A is not met**, so Phase B must not start. It also needs a soft launch of 4 to 6 weeks and a usage summary.
The steps are in [`OWNER_CHECKLIST.md`](OWNER_CHECKLIST.md).

# Final test and launch, step by step

Written 2026-12-30 for the owner. The order of work is the owner's (2026-12-29): first close the open
findings, then one full test with the **test** keys, and the **live** keys last. What is open stands in
the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md). Every command is in
[Razorpay, step by step](RAZORPAY_STEPS.md) or [Running the Oracle server](ORACLE_SERVER_RUNBOOK.md).

Never put a secret, a customer's data or a bank detail into this file: the repository is public.

**The switch.** *Django admin > Feature flags > `ordering_paused`*: on means that only signed-in staff
can order. It is on since 2026-12-28. Turning it on again is also the quickest way to stop sales; money
already paid still reaches its order.

## 1. Before the final test

- [x] A safe copy of the server's settings is in the password manager (2026-12-30)
      ([PROD-008](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)).
- [x] 10 products compared with the shelf, all matched on 2026-12-30
      ([PROD-072](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-072)).
- [x] Sign-in on an iPhone with mobile data and in Firefox, both on 2026-12-30
      ([PROD-031](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-031)).
- [x] The audit log shows the right visitor address, from home and from mobile data (2026-12-30)
      ([PROD-061](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-061)).
- [ ] The accountant and the lawyer have answered
      ([PROD-006](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-006),
      [PROD-007](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-007),
      [PROD-118](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-118)). Also ask the accountant whether the
      numbers of the test invoices may stay in the series, or how to explain the gap.
- [ ] Everything that shall go live is deployed. After that, no other change until the launch.

## 2. The full test, with test keys

Ordering stays paused for part A. Part B opens the shop to everybody for a short time: a visitor could
then place an order that no real money pays for, so keep it short and look at the orders afterwards.

**A. As staff, ordering paused**

- [ ] Order a filament and a printed product together, by UPI or test card. The order is *Paid*, the
      invoice is there, the emails arrive.
- [ ] Pay with a card that fails, then pay the same order with one that works.
- [ ] Take the order through packing and dispatch, and read each email as a customer would.
- [ ] Cancel one paid order and take back one delivered order: refund, credit note and stock are right.

**B. As a customer, `ordering_paused` off for about 30 minutes**

- [ ] Order as a guest on a phone, without signing in.
- [ ] Buy with the keyboard alone, then with NVDA or TalkBack
      ([PROD-014](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-014)).
- [ ] 25 visitors go up to the order summary at once for 2 minutes
      ([PROD-013](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-013)). They stop before *Pay*: no order, no
      stock and no email is touched. Whole orders under load were tested on a PC
      ([figures](../10-testing/PERFORMANCE_TESTING.md#measured)).
- [ ] Switch `ordering_paused` on again.

**C. Clear up, still with the test keys**

- [ ] **Refund or cancel every test order now.** The live account does not know test payments: later
      they cannot be refunded, and the daily comparison would report each of them as a difference.
- [ ] No test parcel is still on its way in Django admin: the live courier would not know it.
- [ ] The stock is what it was before the test.

## 3. The live keys

Only when section 2 passed. Ordering stays paused.

- [ ] Make a backup: `bash /opt/avn/scripts/vps/backup.sh`.
- [ ] **Courier** ([PROD-022](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-022)): in `/opt/avn/.env` set
      `DELHIVERY_API_KEY` and `DELHIVERY_PICKUP_LOCATION` (exactly as in Delhivery's live panel), set
      `DELHIVERY_TEST_MODE=false` and delete the line `ALLOW_FAKE_COURIER`. The pickup address is
      registered, a daily pickup is arranged, and the wallet has money.
- [ ] **Payment** ([PROD-001](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-001),
      [PROD-037](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-037)):
      [Razorpay, section 4](RAZORPAY_STEPS.md#4-live-payments-at-the-very-end), with a **new** webhook
      secret.
- [ ] `dc up -d`, then `dc exec backend python manage.py check --deploy` shows neither `avn.W003` nor
      `avn.W005`, and no error.
- [ ] A new safe copy of the settings.
- [ ] Delivery is offered for 560001, 110001, 500001, 122001 and 682001. Delhivery's **test** system
      refused these on 2026-12-29. If the live one does too, ask Delhivery before the launch.

## 4. One real order, as staff

- [ ] Buy a cheap product with real money, to your own address. Order *Paid*, invoice, emails; the
      payment and three delivered webhook messages stand in Razorpay's Live Mode.
- [ ] Book the parcel. The tracking number exists at Delhivery, the parcel is collected, and the order
      becomes *Delivered* by itself ([PROD-003](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-003)).
- [ ] Ask for a return: the parcel is collected at your door.
- [ ] Refund it. The money arrives at the bank, the credit note exists, stock and status are right
      ([PROD-002](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-002)).
- [ ] The next morning: no email about a payment difference.

This takes some days, because a real parcel travels.

## 5. Open the shop

- [ ] No P0 and no P1 is open in the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md), and the owner
      has checked the live payment, the live refund and the restore in person.
- [ ] Last night's backup ran and was copied: `tail /var/backups/avn/backup.log`.
- [ ] Choose a morning on a working day, not the evening before a holiday.
- [ ] Switch `ordering_paused` off, and place no more test orders.

**The first day:** look at the orders, Sentry's emails and Razorpay every hour. The first ten orders:
compare the amount in the shop, on the invoice and in Razorpay.

**When something is wrong**

| What you see | Do this first |
| --- | --- |
| Customers cannot pay, or are charged a wrong amount | Switch `ordering_paused` on |
| The trouble started with a deploy | [Roll back with the button](ORACLE_SERVER_RUNBOOK.md#roll-back-with-the-button) |
| The shop does not answer | [When something breaks](ORACLE_SERVER_RUNBOOK.md#10-when-something-breaks) |
| Paid in Razorpay, not in the shop | Wait 5 minutes: the shop asks again by itself. Then look at the webhook in Razorpay |

Never go back to the test keys once a real order exists: its refund and its daily check need the live
account.

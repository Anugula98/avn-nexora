> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Owner checklist before launch (A6)

**Launch status: NO-GO.** Written 2026-12-14. Only the owner, or someone the owner names, can do these steps.
Every item is **externally blocked** until you tick it. Dates are proposals from [`LAUNCH_GATE.md`](LAUNCH_GATE.md).
Put your evidence (order number, date, name) next to each tick. Never write keys or passwords here.

**Start with [`PRODUCTION_RENDER.md`](PRODUCTION_RENDER.md):** it lists the accounts, every setting and the order of work.

## 0. First, or the checks below cannot pass

- [ ] **Staging, before its next deploy:** `EMAIL_BACKEND` = `django.core.mail.backends.console.EmailBackend` on the API and worker, or it does not start (L-59).
- [ ] Production services created on Render (L-60).
- [x] Courier connections built for Delhivery and Shiprocket (L-56, engineering, 2026-12-15). Section 2 is the proof.
- [ ] Background worker and scheduler running (L-30; the owner arranges it). Without them there are no invoices, emails or daily checks.
- [ ] Real seller details in Django admin → Sellers: legal name, PAN, address, bank; GSTIN empty until registered (L-75). Agree a shorter invoice number first (L-47).
- [ ] Email provider (L-04), file storage (L-05), virus scanner (L-26), alerts to a person (L-11), paid API plan (L-32). The owner arranges email and the plan (2026-12-15).
- [ ] Razorpay test keys replaced; the webhook has its own secret (L-24).

## 1. Live payment and refund (owner, 2026-12-22; L-01, L-02)

- [ ] Put the live Razorpay keys in the production environment only. Create a **live-mode** webhook to `https://<site>/api/v1/payments/webhook/` with its own secret and these events: `payment.captured`, `payment.failed`, `refund.processed`, `refund.failed`.
- [ ] Place one small real order per payment method you offer (UPI, card, netbanking).
- [ ] For each: order is **Paid**; one `payment.captured` under Payment events; invoice number and GST split are right (CGST + SGST in your state, IGST outside); confirmation email arrived.
- [ ] Run the payment check **before refunding** (it only compares payments that are not refunded). In the production shell: `python manage.py shell -c "from payments.services import reconcile_payments; print(reconcile_payments())"`. Expect `0`.
- [ ] **Full refund:** cancel one paid order before it ships.
- [ ] **Part refund:** for a delivered order, request a return in the shop, then Django admin → Return requests → *Approve return*, then *Inspect and refund / reject*. Tick restock if the item goes back on sale.
- [ ] For both: credit note issued, refund shown in the Razorpay dashboard and the bank, stock back, order status right.

## 2. Live shipment (operations lead, 2026-12-23; L-03, L-22)

- [ ] Delhivery: the live key (Delhivery One > Settings > API Setup), the full pickup address, and an automatic daily pickup. A prepaid account needs money in its wallet.
- [ ] **Before the shop opens to customers**, because the app's own connection cannot be tried on staging: send one real order to your own address, and then return it.
- [ ] In production: set `DELHIVERY_API_KEY` and `DELHIVERY_PICKUP_LOCATION` (`AVN Nexora`). Do not set `DELHIVERY_TEST_MODE`, `ALLOW_FAKE_COURIER` or `DELIVERY_PROVIDER`. In Django admin > Feature flags, `courier_delhivery` is on.
- [ ] Fill in product weights in the catalogue. Without them every parcel is declared as 1 kg.
- [ ] Orders → *Create shipment* for one real order. The tracking number must exist on the courier's own site. One starting with `AWB-` comes from the fake courier: stop.
- [ ] In Delhivery, the address, phone, items, weight and order value are right, and a pickup is booked.
- [ ] Label printed from Delhivery's panel; tracking updates in the shop; the order becomes **Delivered** by itself.
- [ ] One return parcel is picked up. Follow it in Delhivery; the app does not track returns.

## 3. Professional review (owner, 2027-01-08; L-06, L-07)

- [ ] **Accountant:** seller details, GST rates, HSN codes, invoice and credit note layout, accounting export, GST on shipping (L-33), invoice before payment (L-54).
- [ ] **Lawyer:** terms, privacy, shipping, returns and warranty pages; data protection (L-07).
- [ ] Reviewer's name and date written in [`ROADMAP.md`](ROADMAP.md).

## 4. Accessibility (QA lead, 2027-01-05; L-14)

- [ ] Buy something using only the keyboard.
- [ ] The same with a screen reader on one computer (NVDA) and one phone (TalkBack or VoiceOver).
- [ ] Problems logged; serious ones fixed.

## 5. Soft launch (owner, after 0 to 4 and a restore you have checked, L-08)

- [ ] Invite few people; publish a small catalogue. To limit delivery to chosen PIN codes, add them in Django admin, *Delivery Areas* (L-57).
- [ ] Keep off in Django admin → Feature flags: `multi_vendor`, `digital_marketplace`, `image_to_3d`, `slicer_auto_quote`. POS and other sales channels are not built, so they have no flags.
- [ ] Every day for two weeks, note: payment mismatches, stock mismatches, failed webhooks, queue depth, error rate, support tickets.

Gate G-A then needs 4 to 6 weeks of soft launch without an unexplained mismatch or an open critical or high defect, and a written usage summary.

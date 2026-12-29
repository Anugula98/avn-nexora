# Business rules

Rules the software enforces today. "Setting" means staff can change the value in Django admin. A few rules are also enforced by the database, so no code can break them.

| ID | Rule | Where it is set | Enforced in |
| --- | --- | --- | --- |
| BR-R01 | An account can sign in only after its email address is confirmed. The link works for 24 hours | Code | `accounts/services.py` |
| BR-R02 | Superusers and the roles Super Admin, Admin, Finance, Order Manager, Quotation Manager and Support Agent must use two-step login. Each code works once | Code | `accounts/rbac.py`, `accounts/two_step.py` |
| BR-R03 | Audit entries cannot be changed or deleted in the application | Code | `audit/models.py` |
| BR-R04 | GST is split into CGST and SGST inside the seller's state, and is IGST outside it | Code | `checkout/tax.py` |
| BR-R05 | Catalogue prices exclude GST. The shop shows this and adds GST at checkout (owner, 2026-12-16) | Code | `checkout/services.py` |
| BR-R06 | Money is calculated in decimals and rounded half up to the paisa | Code | `checkout/tax.py`, `pricing/calculator.py` |
| BR-R07 | While the seller has no GSTIN, no GST is charged or shown, and the document is called *INVOICE*. The seller needs a GSTIN or a PAN; a GSTIN must pass its check digit (owner, 2026-12-21) | Setting: *Sellers*, GST registration | `checkout/services.py`, `invoices/services.py` |
| BR-R08 | A coupon counts as used when the order is placed. Cancelling before payment gives it back | Code | `promotions/services.py` |
| BR-R09 | Reserved and allocated stock can never be more than the stock on hand | Database | `inventory/models.py` |
| BR-R10 | Putting an item in the cart holds it for 15 minutes | Code | `inventory/services.py` |
| BR-R11 | Stock in a bin marked not sellable, damaged or in quarantine is not sold | Setting: *Locations*, stock level | `inventory/services.py` |
| BR-R12 | If the courier does not answer, shipping costs our own price for the weight, at least INR 149, and shows 5 days | Code | `shipping/services.py` |
| BR-R13 | An order can only move along the allowed steps | Code | `orders/services.py` |
| BR-R14 | An order is paid only after Razorpay confirms the payment and the amount | Code | `payments/services.py` |
| BR-R15 | An order that is not paid within 30 minutes is cancelled and its stock released. A prepaid company order waits 7 days; one on credit is never cancelled this way | Code | `payments/services.py` |
| BR-R16 | A payment that arrives for a cancelled order is refunded | Code | `payments/services.py` |
| BR-R17 | Refunds of one payment can never add up to more than was paid, and credit notes never to more than the invoice | Database | triggers `refund_total_lte_paid`, `creditnote_total_lte_invoice` |
| BR-R18 | An issued invoice or credit note never changes. Numbers have no gaps within a seller and financial year, which starts on 1 April | Code and database | `invoices/services.py` |
| BR-R19 | Only a paid order can be shipped, or a company order on credit, and a custom print only after a quality check. With several print jobs, all must pass; cancelled and reprinted ones do not count | Code | `shipping/services.py`, `manufacturing/services.py` |
| BR-R20 | Compatibility between products is shown as confirmed only after staff verify it | Setting: verify action | `catalog/compatibility_services.py` |
| BR-R21 | A return can be requested only for a delivered order, within 7 days, for the product types staff allow | Setting: *Return and Warranty Settings* | `returns/services.py` |
| BR-R22 | A 3D file may have at most 10 MB | Setting: *Printing storage settings* | `printing/services.py` |
| BR-R23 | A 3D file is deleted 30 days after upload, unless an open quote, an unfinished order or a print job needs it | Setting: *Printing storage settings* | `printing/tasks.py` |
| BR-R24 | A personalised product is printed only after the customer approves the design | Code | `printing/services.py` |
| BR-R25 | A quote expires after the period in the settings. An expired quote cannot be accepted | Setting: *Quotation settings* | `quotations/services.py` |
| BR-R26 | A print job goes only to a printer that fits the part and the material | Setting: *Printers* | `manufacturing/services.py` |
| BR-R27 | A failed job or quality check creates a reprint, unless the order is cancelled | Code | `manufacturing/services.py` |
| BR-R28 | Staff verify a company before it gets company prices. Only staff add its members | Code | `b2b/services.py` |
| BR-R29 | A purchase order up to the member's spending limit is approved at once; a larger one needs an approver of the company | Setting: member limit | `b2b/services.py` |
| BR-R30 | Support promises first answer and solution within 1 and 8 hours (urgent), 4 and 24 (high), 12 and 48 (medium), 24 and 72 (low) | Code | `support/services.py` |
| BR-R31 | Converting a purchase order takes stock like the checkout, and is refused when a catalogue product is short. Lines without a product take none | Code | `b2b/services.py` |

## Decisions still needed

- GST on the shipping charge ([PROD-033](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-033))
- Prefix of the invoice number: `INV` is used now, at most 3 characters ([PROD-047](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-047))
- When a company order on credit gets its invoice ([PROD-054](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-054))
- Order status after a partial refund ([PROD-029](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-029))

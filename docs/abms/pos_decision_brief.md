# POS: decisions needed before any code (one page)

POS is blocked on two business answers and one accounting answer. Everything else is designed
(`00_repo_audit.md` section 4). Nothing below has been built or applied.

## 1. One legal entity or two?  (owner)
| Option | Means | Cost now |
| --- | --- | --- |
| **A. One `Seller` (recommended)** | The shop and the website invoice under the same GSTIN and the same number series | None: `checkout.Seller` already exists |
| B. A second legal entity soon | Shop invoices under a different GSTIN/series | Terminal-to-Seller mapping is needed from day one; more testing. The data model already allows it |

## 2. Walk-in customers with no email  (owner + CA)
Today `Order.customer_email` is required, so a counter sale to a stranger cannot be recorded.
Options: **(a) make the field optional and show "Walk-in customer" (recommended, needs the CA's yes)**; (b) a
placeholder address such as `walkin@yourshop` (no schema change, but fake data in the legal record and in
customer emails; not recommended); (c) require an email or phone at the counter (slow queues).
The change in (a) is a migration on your live `orders_order` table (drop NOT NULL on one column: fast and
reversible, but it touches a core table, so rehearse it on a copy of production data first), plus the invoice,
email and PDF code paths must tolerate "no email".

## 3. Questions only the CA can answer  (draft email is ready to send)
1. **Invoice number length.** Existing numbers look like `AVN-INV/2026-27/000001` (22 characters). Is that
   allowed on a GST tax invoice, or must the serial be shorter? (I believe there is a 16-character limit;
   please confirm.) This affects *live* invoices too, not just POS.
2. A counter sale to an unregistered buyer with no name or email: which particulars must the invoice carry?
3. **Offline billing.** If the internet is down, a printed receipt must already carry its final number.
   Is it acceptable to pre-allocate a block of numbers to each terminal (for example 1001 to 1100), so
   numbers are unique but may be issued slightly out of time order across terminals? Or must each series be
   strictly sequential by time?
4. MRP and tax: MRP is tax-inclusive. Confirm how the invoice should show taxable value and tax when the
   customer pays exactly the MRP.
5. Credit notes for counter returns: same rules as online returns?
6. Are you, or will you be, subject to e-invoicing or e-way bill requirements at your turnover?

## 4. What I will build once 1 and 2 are answered (phase P0, then P1)
P0 (small, reviewable, each reversible): optional `Order.customer_email` migration; a nullable unit cost on
stock movements; `pos.Terminal` (which shop warehouse and which Seller it sells under).
P1: sessions and cash drawer, tenders (cash/UPI/card record, separate from gateway payments), checkout that
creates a normal `Order` on the POS channel and reuses `issue_invoice_for_order`, returns through credit notes.
Offline numbering waits for the CA's answer to 3.3.

## 5. How to answer
Reply with: "Seller: A or B", "Walk-in: a, b or c", and the CA's answers (or "CA review pending").
If the CA review will take weeks, say so: the label system is complete and can be piloted meanwhile.

# Functional requirements

What the software does, in one sentence each. The detail is in the linked module and process. Status words are explained in the [documentation standards](../DOCUMENTATION_STANDARDS.md#status-words).

| ID | Requirement | Module | Process | Status |
| --- | --- | --- | --- | --- |
| FR-001 | A visitor can create an account and must confirm the email address before signing in | [accounts](../04-modules/modules/accounts.md) | [PROC-001](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-002 | A customer can sign in and out, and staff with sensitive roles also need a one-time code | [accounts](../04-modules/modules/accounts.md) | [PROC-002](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-003 | A customer can reset a forgotten password by email | [accounts](../04-modules/modules/accounts.md) | [PROC-003](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-004 | A customer can keep a profile and several delivery addresses with one default | [accounts](../04-modules/modules/accounts.md) | [PROC-001](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-005 | Staff get one or more of 12 roles; each API operation needs a named permission | [accounts](../04-modules/modules/accounts.md), [common](../04-modules/modules/common.md) | [PROC-002](../05-processes/PROCESS_CATALOG.md) | Partially implemented: most Django admin screens open only for superusers |
| FR-006 | Important changes are recorded with person, time, old and new values | [audit](../04-modules/modules/audit.md) | [PROC-002](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-007 | Visitors can browse categories and brands, search, filter, sort and page through products | [catalog](../04-modules/modules/catalog.md), [storefront](../04-modules/modules/storefront.md) | [PROC-004](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-008 | Visitors can compare two to four products of one type | [catalog](../04-modules/modules/catalog.md), [storefront](../04-modules/modules/storefront.md) | [PROC-004](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-009 | The shop shows which products fit together once staff have verified it | [catalog](../04-modules/modules/catalog.md) | [PROC-004](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-010 | Staff can create and import products, variants, specifications and pictures | [catalog](../04-modules/modules/catalog.md), [media_master](../04-modules/modules/media_master.md) | [PROC-025](../05-processes/PROCESS_CATALOG.md), [PROC-027](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-011 | Customers can collect products in a cart that keeps after signing in, and keep a wishlist | [cart](../04-modules/modules/cart.md) | [PROC-004](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-012 | Putting an item in the cart holds the stock for 15 minutes | [inventory](../04-modules/modules/inventory.md), [cart](../04-modules/modules/cart.md) | [PROC-004](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-013 | Checkout works out delivery, discount and GST and shows the total before ordering | [checkout](../04-modules/modules/checkout.md) | [PROC-005](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-014 | Without a GSTIN the shop charges and shows no GST anywhere | [checkout](../04-modules/modules/checkout.md), [invoices](../04-modules/modules/invoices.md) | [PROC-005](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-015 | Staff can keep GST rates, HSN and SAC codes and classify products | [tax](../04-modules/modules/tax.md) | [PROC-027](../05-processes/PROCESS_CATALOG.md) | Partially implemented: checkout uses the rate on the variant |
| FR-016 | Staff can keep price lists, quantity prices, cost prices and rules | [pricing](../04-modules/modules/pricing.md) | [PROC-027](../05-processes/PROCESS_CATALOG.md) | Partially implemented: checkout uses the price on the variant |
| FR-017 | Customers can use a coupon at checkout | [promotions](../04-modules/modules/promotions.md), [checkout](../04-modules/modules/checkout.md) | [PROC-005](../05-processes/PROCESS_CATALOG.md) | Partially implemented: excluded categories and brands have no effect |
| FR-018 | Customers can pay online and try again after a failure | [payments](../04-modules/modules/payments.md), [integrations](../04-modules/modules/integrations.md) | [PROC-006](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-019 | Provider messages are stored once and processed once, also when they come twice or late | [payments](../04-modules/modules/payments.md) | [PROC-006](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-020 | Unpaid orders are cancelled after 30 minutes and lost payments are found again | [payments](../04-modules/modules/payments.md) | [PROC-007](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-021 | Finance sees every difference between our payments and Razorpay | [payments](../04-modules/modules/payments.md) | [PROC-023](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-022 | Customers and guests can see an order, its steps and its tracking | [orders](../04-modules/modules/orders.md), [shipping](../04-modules/modules/shipping.md) | [PROC-009](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-023 | An order can be cancelled before it ships; a paid order is refunded in full | [orders](../04-modules/modules/orders.md), [payments](../04-modules/modules/payments.md) | [PROC-010](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-024 | Every paid order gets a numbered invoice as a PDF | [invoices](../04-modules/modules/invoices.md) | [PROC-008](../05-processes/PROCESS_CATALOG.md) | Partially implemented: number longer than GST allows |
| FR-025 | Every refund gets a credit note, or appears in a list for finance | [invoices](../04-modules/modules/invoices.md), [payments](../04-modules/modules/payments.md) | [PROC-010](../05-processes/PROCESS_CATALOG.md), [PROC-011](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-026 | Finance can export a period as a ZIP of CSV files | [accounting](../04-modules/modules/accounting.md) | [PROC-026](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-027 | Staff can book a parcel with the courier and get a tracking number | [shipping](../04-modules/modules/shipping.md), [integrations](../04-modules/modules/integrations.md) | [PROC-009](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-028 | Parcel status is updated by itself, and the order becomes delivered | [shipping](../04-modules/modules/shipping.md) | [PROC-009](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-029 | The owner can limit delivery to chosen PIN codes | [shipping](../04-modules/modules/shipping.md) | [PROC-005](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-030 | Customers can request a return with photos | [returns](../04-modules/modules/returns.md) | [PROC-011](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-031 | Staff can approve, inspect, refund and restock a return | [returns](../04-modules/modules/returns.md), [payments](../04-modules/modules/payments.md), [inventory](../04-modules/modules/inventory.md) | [PROC-011](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-032 | Customers can register a warranty and make a claim | [returns](../04-modules/modules/returns.md) | [PROC-012](../05-processes/PROCESS_CATALOG.md) | Partially implemented: API only, no shop page |
| FR-033 | Customers can upload a 3D file; it is scanned and measured | [printing](../04-modules/modules/printing.md) | [PROC-013](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-034 | Customers can choose material, colour, quality and finish and see an estimate | [printing](../04-modules/modules/printing.md), [pricing](../04-modules/modules/pricing.md) | [PROC-014](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-035 | Customers can ask for a quote, ask for changes, accept and pay | [quotations](../04-modules/modules/quotations.md) | [PROC-014](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-036 | Staff can review, price and reject quotes | [quotations](../04-modules/modules/quotations.md) | [PROC-014](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-037 | Uploaded 3D files are deleted when their period ends | [printing](../04-modules/modules/printing.md) | [PROC-013](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-038 | Customers can order a personalised product, see a preview and approve it | [printing](../04-modules/modules/printing.md) | [PROC-015](../05-processes/PROCESS_CATALOG.md) | Partially implemented: no price, payment or staff screen for previews |
| FR-039 | The workshop has a list of jobs, printers and spools, and records each step | [manufacturing](../04-modules/modules/manufacturing.md) | [PROC-016](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-040 | A job passes a quality check before it ships; a failed one is printed again | [manufacturing](../04-modules/modules/manufacturing.md) | [PROC-016](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-041 | Staff see the cost and margin of a print order | [manufacturing](../04-modules/modules/manufacturing.md) | [PROC-016](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-042 | A company can register and is verified by staff | [b2b](../04-modules/modules/b2b.md) | [PROC-017](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-043 | A company gets its agreed prices and quantity prices | [b2b](../04-modules/modules/b2b.md), [pricing](../04-modules/modules/pricing.md) | [PROC-017](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-044 | A company can ask for a quote, discuss it and accept it | [b2b](../04-modules/modules/b2b.md) | [PROC-018](../05-processes/PROCESS_CATALOG.md) | Partially implemented: API only |
| FR-045 | A company can raise purchase orders with spending limits and approval | [b2b](../04-modules/modules/b2b.md) | [PROC-018](../05-processes/PROCESS_CATALOG.md) | Partially implemented: API only; takes no stock |
| FR-046 | Customers can open a support ticket with files and follow it | [support](../04-modules/modules/support.md) | [PROC-019](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-047 | Agents can answer, assign and keep deadlines | [support](../04-modules/modules/support.md) | [PROC-019](../05-processes/PROCESS_CATALOG.md) | Partially implemented: API only; the deadline check is not scheduled |
| FR-048 | Customers can request repair, maintenance or installation | [support](../04-modules/modules/support.md) | [PROC-020](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-049 | Visitors can search help articles | [support](../04-modules/modules/support.md) | [PROC-019](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-050 | Staff can change the home page, pages, menus, banners and blog | [editorial](../04-modules/modules/editorial.md), [cms](../04-modules/modules/cms.md) | [PROC-025](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-051 | Legal pages stay hidden until staff publish them | [cms](../04-modules/modules/cms.md) | [PROC-025](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-052 | Customers get emails when an order is paid, shipped, delivered, refunded or invoiced, and when a return is approved | [notifications](../04-modules/modules/notifications.md) | [PROC-008](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-053 | Staff can keep stock per warehouse and bin, with adjustments that need approval | [inventory](../04-modules/modules/inventory.md) | [PROC-021](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-054 | Staff can move stock between warehouses | [inventory](../04-modules/modules/inventory.md) | [PROC-022](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-055 | Stock is compared with the ledger every day and low stock is reported | [inventory](../04-modules/modules/inventory.md) | [PROC-024](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-056 | Staff can keep suppliers, order from them and receive goods | [inventory](../04-modules/modules/inventory.md) | [PROC-024](../05-processes/PROCESS_CATALOG.md) | Partially implemented: no screen or API receives goods |
| FR-057 | Staff can switch features on and off without a release | [common](../04-modules/modules/common.md) | [PROC-025](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-058 | Health, readiness and metrics can be read by monitoring | [common](../04-modules/modules/common.md) | [PROC-023](../05-processes/PROCESS_CATALOG.md) | Implemented |
| FR-059 | Customers are told by SMS | [notifications](../04-modules/modules/notifications.md), [integrations](../04-modules/modules/integrations.md) | — | Not implemented: decision needed |
| FR-060 | A customer can delete the account or download their data without staff | [accounts](../04-modules/modules/accounts.md) | — | Not implemented |
| FR-061 | Business events are kept for other systems | [events](../04-modules/modules/events.md) | [PROC-005](../05-processes/PROCESS_CATALOG.md) | Partially implemented: the only handler writes a log line |

**61 requirements:** 47 implemented, 12 partially implemented, 2 not implemented.

Every API operation is listed in the [API catalogue](../07-api/API_CATALOG.md). How each requirement is tested is in the [traceability matrix](REQUIREMENTS_TRACEABILITY_MATRIX.md).

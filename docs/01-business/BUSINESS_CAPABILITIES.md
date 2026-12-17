# Business capabilities

What the business can do with the platform today. "Implemented" means built and covered by automated tests.

| Capability | Covers | Modules | Status |
| --- | --- | --- | --- |
| Sell products | Catalogue, search, cart, checkout | [catalog](../04-modules/modules/catalog.md), [cart](../04-modules/modules/cart.md), [checkout](../04-modules/modules/checkout.md), [storefront](../04-modules/modules/storefront.md) | Implemented |
| Take and return money | Payments, refunds, daily comparison | [payments](../04-modules/modules/payments.md) | Implemented, never used live |
| Charge and document tax | GST split, invoices, credit notes | [checkout](../04-modules/modules/checkout.md), [invoices](../04-modules/modules/invoices.md), [tax](../04-modules/modules/tax.md) | Implemented, not reviewed |
| Deliver | Courier booking, tracking, delivery areas | [shipping](../04-modules/modules/shipping.md), [integrations](../04-modules/modules/integrations.md) | Implemented, never used live |
| Print to order | Upload, checks, quotes | [printing](../04-modules/modules/printing.md), [quotations](../04-modules/modules/quotations.md), [pricing](../04-modules/modules/pricing.md) | Implemented |
| Personalise | Design, preview, approval | [printing](../04-modules/modules/printing.md) | Partially implemented |
| Produce | Printers, jobs, quality, cost | [manufacturing](../04-modules/modules/manufacturing.md) | Implemented, by hand |
| Manage stock and buying | Warehouses, ledger, suppliers | [inventory](../04-modules/modules/inventory.md) | Partially implemented: no receiving screen |
| Take goods back | Returns, refunds, warranty | [returns](../04-modules/modules/returns.md) | Implemented |
| Sell to companies | Prices, requests, purchase orders | [b2b](../04-modules/modules/b2b.md) | Partially implemented: few screens |
| Support customers | Tickets, services, help | [support](../04-modules/modules/support.md) | Partially implemented: no agent screen |
| Publish content | Home page, pages, blog, pictures | [editorial](../04-modules/modules/editorial.md), [cms](../04-modules/modules/cms.md), [media_master](../04-modules/modules/media_master.md) | Implemented |
| Promote | Coupons | [promotions](../04-modules/modules/promotions.md) | Partially implemented: exclusions have no effect at checkout |
| Report to the accountant | ZIP of CSV files | [accounting](../04-modules/modules/accounting.md) | Implemented, not reviewed |
| Control access | Roles, two-step login, audit log | [accounts](../04-modules/modules/accounts.md), [audit](../04-modules/modules/audit.md) | Partially implemented: role accounts cannot open most admin screens |
| Sell for other sellers, sell digital files, turn pictures into models, slice automatically | — | Feature flags only | Not implemented |
| Send SMS | — | [notifications](../04-modules/modules/notifications.md) | Not implemented |

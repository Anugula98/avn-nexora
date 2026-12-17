# Solution architecture

How the business needs map to parts of the system. The needs are the requirements of the [BRD](../01-business/BRD.md).

| Need | Solved by | Main modules |
| --- | --- | --- |
| Sell products online with correct stock | Catalogue, cart with 15-minute holds, stock ledger | catalog, cart, inventory |
| Take money safely | Razorpay window; order is marked paid once, from the browser or the webhook | checkout, orders, payments |
| Correct documents | GST per line at checkout, frozen invoices and credit notes | tax, invoices, accounting |
| Print customer files | Private upload, check, estimate, quote, print jobs | printing, pricing, quotations, manufacturing |
| Personal products | Design with preview and approval | printing, manufacturing |
| Sell to companies | Company accounts, agreed prices, requests and purchase orders | b2b |
| Deliver and take back | Courier connection, tracking, returns with inspection | shipping, returns |
| Help customers | Tickets, service requests, articles | support |
| Change the site without a developer | Wagtail for editorial pages, Django admin for the rest | editorial, cms, media_master |
| Notice problems early | Daily comparisons, alerts, saved failed jobs | payments, inventory, common |

## Why this shape

- **One code base for the business logic.** A small team can change orders, stock and money in one transaction. Splitting it into services would replace database transactions with messages.
- **A separate shop.** Pages are fast and good for search engines, and the design can change without touching business rules.
- **Work that can wait goes to a queue,** so that a slow mail server or courier does not keep a customer waiting.
- **Outside systems sit behind adapters.** Payment and courier each have one interface and a fake version for tests. Changing the courier is a switch in Django admin.

## Bought, not built

Payments (Razorpay), shipping (courier), pictures (Cloudinary), page editing (Wagtail), staff screens (Django admin with Unfold), virus scan (ClamAV).

## Limits of the solution

- One company, one country, one currency. Several sellers are prepared in the data but have no screens.
- One worker, because the scheduler runs inside it.
- Printers are not connected, and nothing slices files. Prices rest on volume and settings.
- Prices from price lists and tiers do not reach the checkout ([PROD-093](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-093)).

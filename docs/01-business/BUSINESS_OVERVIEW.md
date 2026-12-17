# Business overview

AVN Nexora is a 3D-printing business for India. Its tagline is *Print • Innovate • Explore*.

## What it sells

| Line | What the customer gets | Where in the shop |
| --- | --- | --- |
| Products | Printers, scanners, filament, resin, accessories, spare parts and finished printed products | `/shop` |
| Custom printing | A part printed from the customer's own file, after a quote | `/custom-print`, `/quotes` |
| Personalised products | Gifts such as keychains, nameplates, lithophanes, trophies and mementos, made from a photo, text or logo | `/personalised` |
| Company sales | Registration, agreed prices, requests for quote and purchase orders | `/b2b` |
| Services | Repair, maintenance and installation requests | `/support` |

## How money moves

1. The customer pays online through Razorpay. Other payment types do not exist.
2. The seller sends goods with Delhivery and pays the courier from its own account there.
3. Refunds go back through Razorpay to the same payment.
4. Company orders can have credit terms recorded, but the system does not collect the money.

Prices in the catalogue exclude GST. GST is added at checkout only when the seller has a GSTIN.

## Where it stands

| Part | State on 2026-12-17 |
| --- | --- |
| Software | Built; see the [implementation status](../13-project-management/IMPLEMENTATION_PLAN.md) |
| Staging | Online on Render and Neon, without a background worker |
| Production | Not created |
| Catalogue | Product, price and tax files are prepared in `data/`; stock is not counted |
| Policy pages | Drafts; a lawyer has not reviewed them |

## Organisation

The repository names roles, not people. See the [stakeholder analysis](STAKEHOLDER_ANALYSIS.md).

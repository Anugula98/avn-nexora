# User workflows

What people click, from start to end. Rules and errors are in the linked processes.

## Customers

| Workflow | Screens in order | Processes |
| --- | --- | --- |
| Buy as a guest | `/` → `/shop` → `/products/[slug]` → `/cart` → `/checkout` → payment window → order page → `/tracking` | [PROC-004](END_TO_END_PROCESSES.md#proc-004-browse-and-cart), [PROC-005](END_TO_END_PROCESSES.md#proc-005-checkout), [PROC-006](END_TO_END_PROCESSES.md#proc-006-payment) |
| Buy with an account | `/register` → email → `/verify-email` → `/login` → as above → `/orders` | [PROC-001](END_TO_END_PROCESSES.md#proc-001-sign-up-and-profile) |
| Print a file | `/custom-print` → upload, options, estimate → send → `/quotes` → `/quotes/[id]` accept → pay → `/orders/[number]` | [PROC-013](END_TO_END_PROCESSES.md#proc-013-3d-file-upload-and-check), [PROC-014](END_TO_END_PROCESSES.md#proc-014-print-quote) |
| Personalise | `/personalised` → type, pictures, text → wait for the preview → approve or ask for a change | [PROC-015](END_TO_END_PROCESSES.md#proc-015-personalised-product) |
| Cancel or return | `/orders/[number]` → *Cancel* or *Return* → `/account/returns` | [PROC-010](END_TO_END_PROCESSES.md#proc-010-cancellation-and-refund), [PROC-011](END_TO_END_PROCESSES.md#proc-011-return-and-refund) |
| Get an invoice | `/account/invoices` → *Download* | [PROC-008](END_TO_END_PROCESSES.md#proc-008-invoice-and-order-emails) |
| Register a company | `/b2b` → form → staff verify → agreed prices in the cart | [PROC-017](END_TO_END_PROCESSES.md#proc-017-company-registration) |
| Ask for help | `/support` → search articles, or open a ticket or service request | [PROC-019](END_TO_END_PROCESSES.md#proc-019-support-ticket), [PROC-020](END_TO_END_PROCESSES.md#proc-020-service-request) |

## Staff

Staff work in Django admin at `/admin/`. Each role opens its own screens ([screens per role](../08-ui-ux/ROLE_BASED_SCREENS.md)).

| Workflow | Where | Who can do it today |
| --- | --- | --- |
| Ship an order | *Orders* → select → *Create shipment*. A parcel without a known box: OMS → *Manage* → weight and size → *Create Shipment* | Order Manager |
| Approve a return | *Returns* → select → *Approve return*, with a courier pickup or *customer sends it back* | Order Manager |
| Inspect and refund | *Returns* → select → *Inspect and refund / reject* | Finance |
| Retry a refund | *Orders*, filter *refund due* → *Refund cancelled order in full (retry)* | Finance |
| Work through print jobs | Shop page `/admin/manufacturing` | Manufacturing Operator |
| Price a quote | Shop page `/admin/quotations` | Quotation Manager |
| Correct stock | *Stock Adjustments* → add → *Approve selected stock adjustments* | Inventory Manager |
| Correct stock, simple form | Shop page `/admin/inventory` → *Adjust Stock* | Inventory Manager |
| Change products and prices | *Products*, *Variants*, imports | Product Manager |
| Import products from a CSV text | Shop page `/admin/products` → *Import CSV* | Product Manager |
| Create a coupon | Shop page `/admin/marketing` → *Create Coupon* | Marketing |
| Publish pages | Django admin *CMS Pages & Slugs*; Wagtail at `/cms-admin/` | Content Editor; Wagtail for members of its own groups |
| Manage home page banners | *Banners* in Wagtail at `/cms-admin/` | Content Editor, Marketing |
| Answer tickets | API only | Support Agent, through the API |

## Screens a customer moves through

```mermaid
flowchart LR
    H[Home] --> S[Shop] --> P[Product] --> C[Cart] --> K[Checkout] --> Y[Pay] --> O[Order]
    H --> U[Custom print] --> Q[Quotes] --> Y
    H --> X[Personalised]
    H --> B[Corporate orders]
    O --> T[Tracking]
    O --> R[Returns]
    O --> I[Invoices]
    H --> G[Support]
```

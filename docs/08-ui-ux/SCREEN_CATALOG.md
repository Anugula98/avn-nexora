# Screen catalogue

All 38 pages of the shop, from `frontend/src/app/`. Django admin and Wagtail screens are in the [administration guide](../12-operations/ADMINISTRATION_GUIDE.md).

## Shopping

| Address | Screen | Process |
| --- | --- | --- |
| `/` | Home page from Wagtail, with 3D pictures | PROC-025 |
| `/shop` | All products with filters, sorting and pages | PROC-004 |
| `/search` | Search results | PROC-004 |
| `/categories/[slug]` | Products of one category | PROC-004 |
| `/products/[slug]` | Product with pictures, 3D, variants, stock, delivery check | PROC-004 |
| `/compare` | Specifications side by side | PROC-004 |
| `/cart` | Cart and saved items | PROC-004 |
| `/checkout` | Address, coupon, total, payment | PROC-005, PROC-006 |
| `/wishlist` | Saved products | PROC-004 |

## Account

| Address | Screen | Process |
| --- | --- | --- |
| `/login`, `/register` | Sign in, sign up | PROC-001, PROC-002 |
| `/verify-email` | Result of the link; send it again | PROC-001 |
| `/forgot-password`, `/reset-password` | New password | PROC-003 |
| `/account` | Profile and addresses | PROC-001 |
| `/account/invoices` | Invoices to download | PROC-008 |
| `/account/models` | Uploaded 3D files | PROC-013 |
| `/account/returns` | Returns and their status | PROC-011 |
| `/orders` | Own orders | PROC-009 |
| `/orders/[number]` | One order: steps, parcel, cancel, return | PROC-009 to PROC-011 |
| `/tracking` | Find an order as a guest | PROC-009 |

## Custom printing and companies

| Address | Screen | Process |
| --- | --- | --- |
| `/custom-print` | Upload, 3D preview, options, estimate, request | PROC-013, PROC-014 |
| `/quotes`, `/quotes/[id]` | Quotes; accept, reject, ask for a change, pay | PROC-014 |
| `/personalised` | Design request, preview, approval | PROC-015 |
| `/b2b` | Company registration and enquiry | PROC-017 |

## Help and content

| Address | Screen | Process |
| --- | --- | --- |
| `/support` | Articles, tickets, service requests | PROC-019, PROC-020 |
| `/blog`, `/blog/[slug]` | Blog | PROC-025 |
| `/pages/[slug]` | Editorial pages | PROC-025 |
| `/legal/[slug]` | Terms, privacy, shipping, returns | PROC-025 |

## Staff

| Address | What works there | Permission |
| --- | --- | --- |
| `/admin/products` | Import products from CSV text | `manage_product` |
| `/admin/orders` | Find orders, create a shipment | `manage_order` |
| `/admin/inventory` | Stock levels, adjust stock | `manage_inventory` |
| `/admin/manufacturing` | Operator console: assign, start, pause, complete, fail, quality check, pack | `manage_manufacturing` |
| `/admin/quotations` | Send or reject a quote | `manage_quotation` |
| `/admin/finance` | GST summary and payment comparison, read only | `manage_finance` |
| `/admin/marketing` | Create coupons | `manage_marketing` |

Pages for errors: not found, a page error and a full-site error.

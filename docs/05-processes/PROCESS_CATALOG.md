# Process catalogue

The steps, rules and diagrams are in [end-to-end processes](END_TO_END_PROCESSES.md).

## Customer account

| ID | Process | Purpose | Actors |
| --- | --- | --- | --- |
| [PROC-001](END_TO_END_PROCESSES.md#proc-001-sign-up-and-profile) | Sign-up and profile | Give a customer an account with a confirmed email address. | Visitor, system |
| [PROC-002](END_TO_END_PROCESSES.md#proc-002-sign-in-and-access) | Sign-in and access | Let the right person in, with the right permissions. | Customer, staff, system |
| [PROC-003](END_TO_END_PROCESSES.md#proc-003-password-reset) | Password reset | Give a customer a new password without staff. | Customer, system |

## Shop and order

| ID | Process | Purpose | Actors |
| --- | --- | --- | --- |
| [PROC-004](END_TO_END_PROCESSES.md#proc-004-browse-and-cart) | Browse and cart | Find products and hold them for buying. | Visitor, customer, system |
| [PROC-005](END_TO_END_PROCESSES.md#proc-005-checkout) | Checkout | Turn a cart into an order with the right total. | Buyer, system, courier |
| [PROC-006](END_TO_END_PROCESSES.md#proc-006-payment) | Payment | Take the money once and mark the order paid. | Buyer, Razorpay, system |
| [PROC-007](END_TO_END_PROCESSES.md#proc-007-unpaid-order-expiry) | Unpaid order expiry | Free the stock of orders nobody pays. | System |
| [PROC-008](END_TO_END_PROCESSES.md#proc-008-invoice-and-order-emails) | Invoice and order emails | Give the customer the document and keep them informed. | System |
| [PROC-009](END_TO_END_PROCESSES.md#proc-009-shipping-and-tracking) | Shipping and tracking | Hand the parcel to the courier and show the customer where it is. | Order manager, courier, system |
| [PROC-010](END_TO_END_PROCESSES.md#proc-010-cancellation-and-refund) | Cancellation and refund | Stop an order before it ships and return the money. | Buyer, order manager, finance, Razorpay |
| [PROC-011](END_TO_END_PROCESSES.md#proc-011-return-and-refund) | Return and refund | Take goods back and refund them after a check. | Customer, order manager, courier, finance |
| [PROC-012](END_TO_END_PROCESSES.md#proc-012-warranty) | Warranty | Record the warranty of a product and handle claims. | Customer, support |

## Custom print and personalised products

| ID | Process | Purpose | Actors |
| --- | --- | --- | --- |
| [PROC-013](END_TO_END_PROCESSES.md#proc-013-3d-file-upload-and-check) | 3D file upload and check | Take a customer's file safely and measure it. | Customer, worker, virus scanner |
| [PROC-014](END_TO_END_PROCESSES.md#proc-014-print-quote) | Print quote | Agree on a price for printing and take the order. | Customer, quotation manager, system |
| [PROC-015](END_TO_END_PROCESSES.md#proc-015-personalised-product) | Personalised product | Make a product to the customer's design, after approval. | Customer, staff |
| [PROC-016](END_TO_END_PROCESSES.md#proc-016-print-production) | Print production | Print, check and pack the part. | Operator, system |

## Companies

| ID | Process | Purpose | Actors |
| --- | --- | --- | --- |
| [PROC-017](END_TO_END_PROCESSES.md#proc-017-company-registration) | Company registration | Give a company an account with its own prices. | Company admin, staff |
| [PROC-018](END_TO_END_PROCESSES.md#proc-018-company-quote-and-purchase-order) | Company quote and purchase order | Agree prices and buy with internal approval. | Company member, approver, staff |

## Support

| ID | Process | Purpose | Actors |
| --- | --- | --- | --- |
| [PROC-019](END_TO_END_PROCESSES.md#proc-019-support-ticket) | Support ticket | Answer a customer's question in the promised time. | Customer, support agent, system |
| [PROC-020](END_TO_END_PROCESSES.md#proc-020-service-request) | Service request | Plan and carry out a repair, maintenance or installation. | Customer, support |

## Stock and buying

| ID | Process | Purpose | Actors |
| --- | --- | --- | --- |
| [PROC-021](END_TO_END_PROCESSES.md#proc-021-stock-adjustment) | Stock adjustment | Correct the stock with a reason and an approval. | Inventory manager |
| [PROC-022](END_TO_END_PROCESSES.md#proc-022-stock-transfer) | Stock transfer | Move stock to another warehouse. | Inventory manager |
| [PROC-024](END_TO_END_PROCESSES.md#proc-024-low-stock-and-buying) | Low stock and buying | Order new goods in time and watch the ledger. | System, inventory manager, supplier |
| [PROC-027](END_TO_END_PROCESSES.md#proc-027-catalogue-import) | Catalogue import | Load products, specifications, prices, tax data and stock from files. | Product manager, superuser |

## Finance

| ID | Process | Purpose | Actors |
| --- | --- | --- | --- |
| [PROC-023](END_TO_END_PROCESSES.md#proc-023-payment-comparison) | Payment comparison | Find every difference with Razorpay. | System, finance |
| [PROC-026](END_TO_END_PROCESSES.md#proc-026-accounting-export) | Accounting export | Give the accountant the figures of a period. | Finance, worker |

## Content

| ID | Process | Purpose | Actors |
| --- | --- | --- | --- |
| [PROC-025](END_TO_END_PROCESSES.md#proc-025-content-and-pictures) | Content and pictures | Change the website without a developer. | Content editor |

## How they connect

```mermaid
flowchart LR
    P001[Sign-up] --> P002[Sign-in]
    P004[Cart] --> P005[Checkout]
    P005 --> P006[Payment]
    P013[File upload] --> P014[Print quote]
    P014 --> P006
    P006 --> P008[Invoice and emails]
    P006 --> P016[Print production]
    P015[Personalised product] --> P016
    P006 --> P009[Shipping]
    P016 --> P009
    P005 --> P007[Expiry of unpaid orders]
    P006 --> P010[Cancellation]
    P009 --> P011[Return]
    P009 --> P012[Warranty]
    P017[Company registration] --> P018[Purchase order]
    P018 --> P009
    P010 --> P023[Payment comparison]
    P011 --> P023
    P023 --> P026[Accounting export]
```

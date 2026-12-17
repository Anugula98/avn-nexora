# Business process flows

The main flows of the business at a glance. Every step, rule and exception is in the [end-to-end processes](../05-processes/END_TO_END_PROCESSES.md).

## Order to cash

```mermaid
flowchart LR
    A[Customer fills the cart] --> B[Checkout: address, courier, GST]
    B --> C[Order placed]
    C --> D{Paid within 30 minutes?}
    D -- No --> E[Order cancelled, stock released]
    D -- Yes --> F[Order paid]
    F --> G[Invoice and email]
    F --> H[Staff create the shipment]
    H --> I[Courier delivers]
```

## File to printed part

```mermaid
flowchart LR
    A[Customer uploads a file] --> B[Virus scan and measurement]
    B --> C[Customer picks material and finish]
    C --> D[Staff confirm the price]
    D --> E{Customer accepts?}
    E -- No --> F[Revision or expiry]
    E -- Yes --> G[Customer pays]
    G --> H[Print job]
    H --> I[Quality check]
    I -- Failed --> H
    I -- Passed --> J[Packed and shipped]
```

## Return to refund

```mermaid
flowchart LR
    A[Customer requests a return] --> B{Staff approve?}
    B -- No --> C[Request stays open; staff tell the customer]
    B -- Yes --> D[Courier collects the parcel]
    D --> E[Staff inspect the goods]
    E -- Refused --> F[Order stays delivered]
    E -- Accepted --> G[Refund, credit note, restock if wanted]
```

## Company purchase

```mermaid
flowchart LR
    A[Company registers] --> B[Staff verify it]
    B --> C[Request for quote]
    C --> D[Staff send prices]
    D --> E[Purchase order]
    E --> F{Within the spending limit?}
    F -- No --> G[Approver decides]
    F -- Yes --> H[Approved]
    G --> H
    H --> I[Shop order]
```

## Purchase to stock

```mermaid
flowchart LR
    A[Daily low stock email] --> B[Staff order from the supplier]
    B --> C[Goods arrive]
    C --> D[Stock adjustment, because no receiving screen exists]
    D --> E[Staff approve the adjustment]
    E --> F[Stock on hand rises, ledger entry written]
```

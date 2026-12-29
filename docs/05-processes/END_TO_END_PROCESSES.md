# End-to-end processes

Every process the software runs today, step by step. The short list is in the [process catalogue](PROCESS_CATALOG.md). All steps were read from the code on 2026-12-17.

"Permissions" names who may act. "Tables" lists the main tables that change or are read; "API" links to the route groups.

## PROC-001 Sign-up and profile

Give a customer an account with a confirmed email address.

| | |
| --- | --- |
| Starts when | The visitor opens `/register`. |
| Actors | Visitor, system |
| Before it starts | The mail server works. |
| Input | Email address, password (at least 10 characters), name |
| Result | Confirmed account |
| Afterwards | The customer can sign in. |
| Permissions | Public; the customer for their own profile and addresses |
| Rules | [BR-R01](../01-business/BUSINESS_RULES.md) |
| API | [auth](../07-api/api-modules/auth.md) |
| Tables | [`accounts.User`](../06-database/tables/accounts.md#db-003--accountsuser), [`accounts.Address`](../06-database/tables/accounts.md#db-004--accountsaddress), [`audit.AuditLog`](../06-database/tables/audit.md#db-005--auditauditlog) |

**Steps**

1. The visitor fills in the form.
2. The system checks the password rules and whether the address is free.
3. It saves the account as not confirmed and sends an email with a link.
4. The visitor opens the link, which leads to `/verify-email`.
5. The system marks the address as confirmed.
6. The customer signs in and can add addresses at `/account`.

**Other paths**

- The link is older than 24 hours, or the email did not arrive: the visitor asks for a new one, at most 3 an hour for one address and 5 a minute from one internet address.

**When something goes wrong**

- The mail server does not answer: no account is saved and the visitor is asked to try again (503).
- More than 5 attempts a minute: refused for a while (429).

## PROC-002 Sign-in and access

Let the right person in, with the right permissions.

| | |
| --- | --- |
| Starts when | Someone signs in at `/login`, `/admin/` or `/cms-admin/`. |
| Actors | Customer, staff, system |
| Before it starts | Confirmed address; for staff also a role. |
| Input | Email address, password, for some a one-time code |
| Result | Session cookie |
| Afterwards | Every request is checked against the named permissions. |
| Permissions | Public to sign in; `accounts.manage_user` to manage staff |
| Rules | [BR-R02](../01-business/BUSINESS_RULES.md), [BR-R03](../01-business/BUSINESS_RULES.md) |
| API | [auth](../07-api/api-modules/auth.md), [users](../07-api/api-modules/users.md) |
| Tables | [`accounts.User`](../06-database/tables/accounts.md#db-003--accountsuser), [`audit.AuditLog`](../06-database/tables/audit.md#db-005--auditauditlog), [`cart.Cart`](../06-database/tables/cart.md#db-085--cartcart) |

**Steps**

1. The person enters address and password.
2. The system checks both and writes the attempt to the audit log.
3. For an account with two-step login it asks for the code.
4. A code is accepted once, with one step (30 seconds) of clock difference either way.
5. The session starts; a guest cart and guest files are moved to the customer.

**Other paths**

- Staff whose role needs two-step login and who have none: the admin login sets it up. The shop login refuses them until then.

**When something goes wrong**

- Wrong address, password or code: the same message for all; after 5 attempts a minute refused for a while.
- Lost phone: a superuser removes two-step login, or `python manage.py reset_two_step <email>`.

```mermaid
sequenceDiagram
    actor P as Person
    participant S as Shop or admin login
    participant A as accounts
    P->>S: Email address and password
    S->>A: Check, with limit per visitor
    alt Wrong
        A-->>P: Same message for every reason
    else Two-step login is on
        A-->>P: Ask for the code
        P->>A: Six-digit code
        A->>A: Accept each code once
    end
    A-->>P: Session cookie
    A->>A: Audit log entry
```

## PROC-003 Password reset

Give a customer a new password without staff.

| | |
| --- | --- |
| Starts when | The customer opens `/forgot-password`. |
| Actors | Customer, system |
| Before it starts | The mail server works. |
| Input | Email address, later the new password |
| Result | New password |
| Afterwards | The old password no longer works. |
| Permissions | Public |
| Rules | None beyond the password rules |
| API | [auth](../07-api/api-modules/auth.md) |
| Tables | [`accounts.User`](../06-database/tables/accounts.md#db-003--accountsuser), [`audit.AuditLog`](../06-database/tables/audit.md#db-005--auditauditlog) |

**Steps**

1. The customer enters the address.
2. The system answers the same for known and unknown addresses, and sends a link if the account exists.
3. The customer opens the link and sets a new password at `/reset-password`.

**When something goes wrong**

- The mail server is down: the same answer, the error goes to the log.
- The link is old or was used: refused, the customer starts again.

## PROC-004 Browse and cart

Find products and hold them for buying.

| | |
| --- | --- |
| Starts when | A visitor opens the shop. |
| Actors | Visitor, customer, system |
| Before it starts | Products are active and have stock. |
| Input | Search words, filters, variant, quantity |
| Result | Cart with held stock |
| Afterwards | Other buyers see less available stock. |
| Permissions | Public |
| Rules | [BR-R09](../01-business/BUSINESS_RULES.md), [BR-R10](../01-business/BUSINESS_RULES.md), [BR-R11](../01-business/BUSINESS_RULES.md), [BR-R20](../01-business/BUSINESS_RULES.md) |
| API | [catalog](../07-api/api-modules/catalog.md), [cart](../07-api/api-modules/cart.md), [wishlist](../07-api/api-modules/wishlist.md) |
| Tables | [`catalog.ProductVariant`](../06-database/tables/catalog.md#db-049--catalogproductvariant), [`cart.Cart`](../06-database/tables/cart.md#db-085--cartcart), [`cart.CartItem`](../06-database/tables/cart.md#db-086--cartcartitem), [`inventory.InventoryReservation`](../06-database/tables/inventory.md#db-077--inventoryinventoryreservation), [`inventory.InventoryLevel`](../06-database/tables/inventory.md#db-074--inventoryinventorylevel) |

**Steps**

1. The visitor searches, filters or compares products.
2. On the product page they choose a variant; price and stock refresh every 30 seconds.
3. They add it to the cart.
4. The system holds the stock for 15 minutes.
5. The cart shows current prices, also agreed company prices.

**Other paths**

- The customer saves an item for later: the hold is released.

**When something goes wrong**

- Not enough stock: the item is not added and the reason is shown.
- The hold runs out: checkout checks the stock again.

## PROC-005 Checkout

Turn a cart into an order with the right total.

| | |
| --- | --- |
| Starts when | The buyer opens `/checkout`. |
| Actors | Buyer, system, courier |
| Before it starts | The cart has items. |
| Input | Email address, delivery address, coupon code |
| Result | Order with status *pending_payment* |
| Afterwards | The buyer has 30 minutes to pay. |
| Permissions | Public |
| Rules | [BR-R04](../01-business/BUSINESS_RULES.md), [BR-R05](../01-business/BUSINESS_RULES.md), [BR-R06](../01-business/BUSINESS_RULES.md), [BR-R07](../01-business/BUSINESS_RULES.md), [BR-R08](../01-business/BUSINESS_RULES.md), [BR-R12](../01-business/BUSINESS_RULES.md) |
| API | [checkout](../07-api/api-modules/checkout.md), [promotions](../07-api/api-modules/promotions.md) |
| Tables | [`checkout.CheckoutSession`](../06-database/tables/checkout.md#db-095--checkoutcheckoutsession), [`orders.Order`](../06-database/tables/orders.md#db-089--ordersorder), [`orders.OrderLine`](../06-database/tables/orders.md#db-090--ordersorderline), [`orders.OrderAddress`](../06-database/tables/orders.md#db-091--ordersorderaddress), [`promotions.CouponRedemption`](../06-database/tables/promotions.md#db-094--promotionscouponredemption), [`inventory.InventoryMovement`](../06-database/tables/inventory.md#db-008--inventoryinventorymovement), [`events.DomainEvent`](../06-database/tables/events.md#db-041--eventsdomainevent) |

**Steps**

1. The buyer enters the address.
2. The system checks the PIN code against the delivery areas and asks the courier for coverage and rate.
3. It applies the coupon, works out GST for each line and saves a checkout session.
4. The buyer sees the total and confirms.
5. The system checks prices, stock and coupon again.
6. In one transaction it creates the order, takes the stock, counts the coupon and writes the event.

**Other paths**

- The price or stock changed: the buyer sees the new total and must agree (409).
- The buyer confirms twice: the same order is returned.

**When something goes wrong**

- PIN code outside the areas or not served: refused with the reason.
- The courier does not answer within about 8 seconds: our own price for the weight, at least INR 149. The courier is then left alone for a minute, so the next customers do not wait.
- The total is no longer the one in the summary: the customer sees the new total and must accept it.

```mermaid
sequenceDiagram
    actor B as Buyer
    participant W as Shop
    participant C as checkout
    participant K as Courier
    participant O as orders
    B->>W: Address and coupon
    W->>C: Create checkout session
    C->>C: PIN code in the delivery areas?
    C->>K: Coverage and rate
    K-->>C: Rate, or nothing (flat rate)
    C-->>B: Subtotal, discount, GST, delivery, total
    B->>C: Confirm
    C->>C: Check price, stock and coupon again
    alt Something changed
        C-->>B: 409 with the new total
    else Unchanged
        C->>O: Create order and take stock
        O-->>B: Order number
    end
```

## PROC-006 Payment

Take the money once and mark the order paid.

| | |
| --- | --- |
| Starts when | The buyer presses *Pay*. |
| Actors | Buyer, Razorpay, system |
| Before it starts | Order in *pending_payment*; the buyer owns it or has its email address or token. |
| Input | Order number; later the payment ID and signature from Razorpay |
| Result | Order *paid*, payment *captured* |
| Afterwards | Invoice, email and print job follow. |
| Permissions | Public with access to the order; the webhook needs a valid signature |
| Rules | [BR-R14](../01-business/BUSINESS_RULES.md), [BR-R16](../01-business/BUSINESS_RULES.md) |
| API | [payments](../07-api/api-modules/payments.md) |
| Tables | [`payments.Payment`](../06-database/tables/payments.md#db-096--paymentspayment), [`payments.PaymentEvent`](../06-database/tables/payments.md#db-099--paymentspaymentevent), [`orders.Order`](../06-database/tables/orders.md#db-089--ordersorder), [`orders.OrderStatusHistory`](../06-database/tables/orders.md#db-092--ordersorderstatushistory) |

**Steps**

1. The system creates a payment at Razorpay, or uses the open one again.
2. The buyer pays in Razorpay's window.
3. The shop sends the signature; the system checks it and reads the payment at Razorpay.
4. At the same time Razorpay sends a message (webhook), which is saved and processed in the background.
5. Whichever comes first marks the order paid; the second changes nothing.

**Other paths**

- The payment fails: the buyer can try again while the order is open.

**When something goes wrong**

- Razorpay does not answer within 10 seconds: 503, the order stays.
- Wrong signature or amount: refused and counted for the alert.
- Both answers are lost: the catch-up job finds the payment within minutes.

```mermaid
sequenceDiagram
    actor B as Buyer
    participant W as Shop
    participant P as payments
    participant R as Razorpay
    participant J as Worker
    B->>P: Start payment
    P->>R: Create payment order
    R-->>W: Payment window
    B->>R: Pay
    par Answer through the browser
        R-->>W: Payment ID and signature
        W->>P: Verify
        P->>R: Read the payment
    and Message from Razorpay
        R->>P: Webhook with signature
        P->>P: Save the event once
        P->>J: Process
    end
    P->>P: Mark the order paid, once
    P->>J: Invoice and email
```

## PROC-007 Unpaid order expiry

Free the stock of orders nobody pays.

| | |
| --- | --- |
| Starts when | A job every 5 minutes. |
| Actors | System |
| Before it starts | Order in *pending_payment* for more than 30 minutes; a prepaid company order for more than 7 days. Company orders on credit are left alone. |
| Input | None |
| Result | Order *cancelled* |
| Afterwards | The stock can be sold again. |
| Permissions | None |
| Rules | [BR-R08](../01-business/BUSINESS_RULES.md), [BR-R13](../01-business/BUSINESS_RULES.md), [BR-R15](../01-business/BUSINESS_RULES.md), [BR-R16](../01-business/BUSINESS_RULES.md) |
| API | None |
| Tables | [`orders.Order`](../06-database/tables/orders.md#db-089--ordersorder), [`inventory.InventoryLevel`](../06-database/tables/inventory.md#db-074--inventoryinventorylevel), [`inventory.InventoryMovement`](../06-database/tables/inventory.md#db-008--inventoryinventorymovement), [`promotions.CouponRedemption`](../06-database/tables/promotions.md#db-094--promotionscouponredemption) |

**Steps**

1. The job looks for old unpaid orders.
2. For each it checks that no payment arrived meanwhile.
3. It cancels the order, puts the stock back and gives the coupon back.

**Other paths**

- A payment arrives later: it is refunded in full.

**When something goes wrong**

- One order fails: the job goes on with the others and logs the error.

## PROC-008 Invoice and order emails

Give the customer the document and keep them informed.

| | |
| --- | --- |
| Starts when | An order is paid, shipped, delivered, refunded, or a return is approved. |
| Actors | System |
| Before it starts | The background worker runs. |
| Input | The order |
| Result | Invoice, emails |
| Afterwards | The invoice never changes again. |
| Permissions | Owner of the order; `accounts.manage_finance` for reports |
| Rules | [BR-R07](../01-business/BUSINESS_RULES.md), [BR-R18](../01-business/BUSINESS_RULES.md) |
| API | [invoices](../07-api/api-modules/invoices.md), [notifications](../07-api/api-modules/notifications.md) |
| Tables | [`invoices.Invoice`](../06-database/tables/invoices.md#db-107--invoicesinvoice), [`invoices.InvoiceCounter`](../06-database/tables/invoices.md#db-106--invoicesinvoicecounter), [`notifications.NotificationLog`](../06-database/tables/notifications.md#db-114--notificationsnotificationlog), [`notifications.EmailTemplate`](../06-database/tables/notifications.md#db-113--notificationsemailtemplate) |

**Steps**

1. When an order is paid, a job issues the invoice with the next number and stores the PDF.
2. The email is saved together with the change of the order.
3. A job sends it and records the result.
4. The customer can download the invoice at `/account/invoices` through a short-lived link.

**Other paths**

- The seller has no GSTIN: the document is called *INVOICE*.

**When something goes wrong**

- The invoice job was lost: the catch-up job issues it, up to 7 days back.
- The mail server is down: tried again with growing pauses for two days.
- The PDF is gone from the disk: it is built again from the saved data.

## PROC-009 Shipping and tracking

Hand the parcel to the courier and show the customer where it is.

| | |
| --- | --- |
| Starts when | Staff choose *Create shipment* for an order in Django admin. |
| Actors | Order manager, courier, system |
| Before it starts | Order *paid* or *processing*; for custom prints a passed quality check; courier login set. |
| Input | Order; weight and box size if they differ |
| Result | Tracking number, label, status |
| Afterwards | The customer can follow the parcel at `/tracking`. |
| Permissions | `accounts.manage_order` |
| Rules | [BR-R13](../01-business/BUSINESS_RULES.md), [BR-R19](../01-business/BUSINESS_RULES.md) |
| API | [shipping](../07-api/api-modules/shipping.md), [orders](../07-api/api-modules/orders.md) |
| Tables | [`shipping.Shipment`](../06-database/tables/shipping.md#db-101--shippingshipment), [`shipping.ShipmentItem`](../06-database/tables/shipping.md#db-102--shippingshipmentitem), [`shipping.TrackingEvent`](../06-database/tables/shipping.md#db-103--shippingtrackingevent), [`orders.Order`](../06-database/tables/orders.md#db-089--ordersorder) |

**Steps**

1. The system saves the shipment, then books it at the courier.
2. It stores the tracking number and asks for a pickup.
3. The order becomes *shipped* and the customer gets an email.
4. Staff print the label (Delhivery: in its own panel).
5. Every 15 minutes a job reads the status; Shiprocket can also send it.
6. At *delivered* the order is marked delivered.

**Other paths**

- Delhivery or Shiprocket: the feature flags decide for new parcels.

**When something goes wrong**

- The courier refuses or does not answer: the shipment stays on record and staff run the action again; nothing is booked twice.
- Only the pickup fails: staff book it at the courier.
- From INR 50,000 an e-way bill is needed; staff book that parcel in Delhivery.

```mermaid
sequenceDiagram
    actor S as Order manager
    participant A as Django admin
    participant H as shipping
    participant K as Courier
    actor C as Customer
    S->>A: Create shipment
    A->>H: Order paid? Print job checked?
    H->>H: Save the shipment
    H->>K: Book the parcel
    K-->>H: Tracking number
    H->>K: Ask for pickup
    H-->>C: Email with the tracking number
    loop Every 15 minutes
        H->>K: Status?
        K-->>H: Scans
    end
    H->>H: Order delivered
```

## PROC-010 Cancellation and refund

Stop an order before it ships and return the money.

| | |
| --- | --- |
| Starts when | The buyer presses *Cancel*, or staff cancel the order. |
| Actors | Buyer, order manager, finance, Razorpay |
| Before it starts | The order has not shipped. |
| Input | Order, reason |
| Result | Refund, credit note |
| Afterwards | The money is on its way to the customer. |
| Permissions | Owner or guest with email or token; `accounts.manage_order`; `accounts.manage_finance` for the retry |
| Rules | [BR-R13](../01-business/BUSINESS_RULES.md), [BR-R17](../01-business/BUSINESS_RULES.md), [BR-R18](../01-business/BUSINESS_RULES.md) |
| API | [orders](../07-api/api-modules/orders.md), [payments](../07-api/api-modules/payments.md) |
| Tables | [`orders.Order`](../06-database/tables/orders.md#db-089--ordersorder), [`payments.Refund`](../06-database/tables/payments.md#db-097--paymentsrefund), [`payments.ReconciliationMismatch`](../06-database/tables/payments.md#db-098--paymentsreconciliationmismatch), [`invoices.CreditNote`](../06-database/tables/invoices.md#db-108--invoicescreditnote), [`manufacturing.PrintJob`](../06-database/tables/manufacturing.md#db-021--manufacturingprintjob) |

**Steps**

1. The system cancels the order and puts the stock back.
2. Print jobs that have not started are cancelled.
3. After the cancellation is saved it refunds the payment in full.
4. It writes a credit note if there is an invoice.
5. The customer gets an email.

**Other paths**

- The order was not paid: no refund.

**When something goes wrong**

- The refund fails: the order stays cancelled, finance sees *refund due* and retries from Django admin.
- There is no invoice: without GST the customer gets a refund receipt by email; with GST the refund appears as *credit note missing*.
- Printing has started: staff decide with *Stop print job*.

```mermaid
flowchart TD
    A[Cancel requested] --> B{Already shipped?}
    B -- Yes --> C[Refused: use a return]
    B -- No --> D[Order cancelled, stock back, waiting print jobs cancelled]
    D --> E{Was it paid?}
    E -- No --> F[Coupon given back. Done]
    E -- Yes --> G[Refund at Razorpay]
    G -- Works --> H[Credit note and email]
    G -- Fails --> I[Listed as refund due; finance retries]
```

## PROC-011 Return and refund

Take goods back and refund them after a check.

| | |
| --- | --- |
| Starts when | The customer requests a return on the order page. |
| Actors | Customer, order manager, courier, finance |
| Before it starts | Order *delivered*, within 7 days by default, product type allowed. |
| Input | Items, reason, up to 5 photos |
| Result | Refund, credit note, stock |
| Afterwards | The order is *refunded*, also after a partial refund. |
| Permissions | Owner; `accounts.manage_order` approves; `accounts.manage_finance` inspects and refunds |
| Rules | [BR-R17](../01-business/BUSINESS_RULES.md), [BR-R18](../01-business/BUSINESS_RULES.md), [BR-R21](../01-business/BUSINESS_RULES.md) |
| API | [returns](../07-api/api-modules/returns.md) |
| Tables | [`returns.ReturnRequest`](../06-database/tables/returns.md#db-100--returnsreturnrequest), [`returns.ReturnPhoto`](../06-database/tables/returns.md#db-110--returnsreturnphoto), [`payments.Refund`](../06-database/tables/payments.md#db-097--paymentsrefund), [`invoices.CreditNote`](../06-database/tables/invoices.md#db-108--invoicescreditnote), [`inventory.InventoryMovement`](../06-database/tables/inventory.md#db-008--inventoryinventorymovement), [`orders.Order`](../06-database/tables/orders.md#db-089--ordersorder) |

**Steps**

1. The customer sends the request.
2. Staff approve it in Django admin; the courier is booked for the pickup.
3. The goods arrive and staff inspect them.
4. Finance chooses full refund, partial refund or refusal, and whether the goods go back into stock.
5. The system refunds, writes the credit note and closes the order.

**Other paths**

- Refused after inspection: the order goes back to *delivered*.
- Staff do not want to approve: the request stays open, because there is no *decline* action before the goods arrive.

**When something goes wrong**

- The courier refuses the pickup: the request stays *requested* and can be approved again.
- The refund fails: nothing changes and the message is shown.

```mermaid
sequenceDiagram
    actor C as Customer
    participant R as returns
    actor S as Order manager
    participant K as Courier
    actor F as Finance
    participant P as payments
    C->>R: Request with photos
    S->>R: Approve
    R->>K: Book the pickup
    K-->>S: Goods arrive
    F->>R: Inspect and decide
    alt Refused
        R-->>C: Order stays delivered
    else Full or partial refund
        R->>P: Refund once
        P->>P: Credit note
        R->>R: Back into stock, if wanted
    end
```

## PROC-012 Warranty

Record the warranty of a product and handle claims.

| | |
| --- | --- |
| Starts when | The customer registers a serial number or makes a claim through the API; staff can do it for them. |
| Actors | Customer, support |
| Before it starts | Own paid order that contains the product; the product has warranty months. |
| Input | Order, product, serial number; for a claim the problem |
| Result | Registration, claim |
| Afterwards | Staff see the claim in Django admin. |
| Permissions | Signed-in owner |
| Rules | [BR-R21](../01-business/BUSINESS_RULES.md) |
| API | [warranty](../07-api/api-modules/warranty.md) |
| Tables | [`returns.WarrantyRegistration`](../06-database/tables/returns.md#db-111--returnswarrantyregistration), [`returns.WarrantyClaim`](../06-database/tables/returns.md#db-112--returnswarrantyclaim), [`returns.ReturnPolicySettings`](../06-database/tables/returns.md#db-109--returnsreturnpolicysettings) |

**Steps**

1. The customer registers the serial number.
2. The system works out the end date from the product.
3. With a problem, the customer files a claim.
4. The claim keeps the shipping charge that applies on that day.
5. Staff handle the claim by hand.

**Other paths**

- The shop pays shipping when the setting is 0.

**When something goes wrong**

- Serial number already registered, or somebody else's product: refused.

## PROC-013 3D file upload and check

Take a customer's file safely and measure it.

| | |
| --- | --- |
| Starts when | The customer chooses a file at `/custom-print`. |
| Actors | Customer, worker, virus scanner |
| Before it starts | STL, OBJ, 3MF or STEP, up to 10 MB. |
| Input | File |
| Result | Checked file |
| Afterwards | The file can be configured and quoted. It is deleted after its period. |
| Permissions | Owner or guest session; `accounts.manage_quotation` sees all |
| Rules | [BR-R22](../01-business/BUSINESS_RULES.md), [BR-R23](../01-business/BUSINESS_RULES.md) |
| API | [printing](../07-api/api-modules/printing.md) |
| Tables | [`printing.ModelFile`](../06-database/tables/printing.md#db-013--printingmodelfile), [`printing.PrintingStorageSettings`](../06-database/tables/printing.md#db-115--printingprintingstoragesettings), [`printing.PrinterProfile`](../06-database/tables/printing.md#db-117--printingprinterprofile) |

**Steps**

1. The system registers the file and returns a signed address.
2. The browser sends the file straight to the API.
3. The API checks size, type and content and stores it privately.
4. A background job scans it for viruses.
5. It measures size, volume and whether the part fits the printer.
6. The customer sees the model in 3D with warnings.

**Other paths**

- STEP files are not measured; staff look at them.

**When something goes wrong**

- Virus found: the file is put in quarantine and cannot be used.
- Analysis takes more than 60 seconds or too much memory: marked as failed.
- Storage does not answer: 5 more tries.

```mermaid
sequenceDiagram
    actor C as Customer
    participant W as Shop
    participant A as API
    participant S as Private storage
    participant J as Worker (analysis queue)
    participant V as ClamAV
    C->>W: Choose a file
    W->>A: Register the upload
    A-->>W: Signed address
    W->>A: Send the file straight to the API
    A->>A: Size, type and content
    A->>S: Store privately
    A->>J: Check the file
    J->>V: Scan
    J->>J: Measure size, volume, printer fit
    J-->>W: OK, warning, failed or quarantine
```

## PROC-014 Print quote

Agree on a price for printing and take the order.

| | |
| --- | --- |
| Starts when | The customer asks for a quote. |
| Actors | Customer, quotation manager, system |
| Before it starts | A checked file with chosen material, colour, quality, finish and quantity; signed in. |
| Input | Configuration and notes; the address when paying |
| Result | Quote, order, print job |
| Afterwards | Production can start. |
| Permissions | Owner; `accounts.manage_quotation` |
| Rules | [BR-R06](../01-business/BUSINESS_RULES.md), [BR-R07](../01-business/BUSINESS_RULES.md), [BR-R25](../01-business/BUSINESS_RULES.md) |
| API | [quotations](../07-api/api-modules/quotations.md), [pricing](../07-api/api-modules/pricing.md), [printing](../07-api/api-modules/printing.md) |
| Tables | [`quotations.QuoteRequest`](../06-database/tables/quotations.md#db-019--quotationsquoterequest), [`quotations.QuoteStatusHistory`](../06-database/tables/quotations.md#db-135--quotationsquotestatushistory), [`pricing.PricingConfigVersion`](../06-database/tables/pricing.md#db-017--pricingpricingconfigversion), [`printing.ModelConfiguration`](../06-database/tables/printing.md#db-116--printingmodelconfiguration), [`orders.Order`](../06-database/tables/orders.md#db-089--ordersorder) |

**Steps**

1. The system shows an estimate with the current price version.
2. The customer sends the request.
3. Staff review it and send subtotal, delivery and GST with an expiry date.
4. The customer accepts, rejects or asks for a change.
5. After accepting they pay; one order is created.
6. When it is paid, the print job is created.

**Other paths**

- Revision: staff send a new price.
- The quote expires after 168 hours by default.

**When something goes wrong**

- PIN code outside the areas: refused.
- The email fails: it is sent again for two days; the quote is also visible at `/quotes`.

```mermaid
flowchart TD
    A[Checked file and options] --> B[Estimate]
    B --> C[Request sent]
    C --> D[Staff review]
    D --> E[Price with expiry date]
    E --> F{Customer}
    F -- Change wanted --> D
    F -- Rejects or lets it expire --> G[Closed]
    F -- Accepts --> H[Order created]
    H --> I{Paid?}
    I -- Yes --> J[Print job]
    I -- No, after 30 minutes --> K[Order cancelled]
```

## PROC-015 Personalised product

Make a product to the customer's design, after approval.

| | |
| --- | --- |
| Starts when | The customer starts an order at `/personalised`. |
| Actors | Customer, staff |
| Before it starts | Signed in. |
| Input | Product type, text, photos |
| Result | Approved design, print job |
| Afterwards | Price and payment are agreed outside the system. |
| Permissions | Owner; `accounts.manage_quotation` |
| Rules | [BR-R24](../01-business/BUSINESS_RULES.md) |
| API | [printing](../07-api/api-modules/printing.md) |
| Tables | [`printing.PersonalisedOrder`](../06-database/tables/printing.md#db-014--printingpersonalisedorder), [`printing.PersonalisedAsset`](../06-database/tables/printing.md#db-015--printingpersonalisedasset), [`printing.DesignRevision`](../06-database/tables/printing.md#db-016--printingdesignrevision), [`manufacturing.PrintJob`](../06-database/tables/manufacturing.md#db-021--manufacturingprintjob) |

**Steps**

1. The customer chooses the type and uploads pictures or text.
2. Staff upload a preview (API).
3. The customer approves it or asks for a change.
4. Staff start production (API), which creates a print job.

**Other paths**

- Change requested: staff upload a new preview; every version is kept.

**When something goes wrong**

- Wrong file type or a virus: refused.

## PROC-016 Print production

Print, check and pack the part.

| | |
| --- | --- |
| Starts when | A print order is paid, or a personalised design goes into production. |
| Actors | Operator, system |
| Before it starts | A printer and a spool that fit. |
| Input | Print job |
| Result | Packed part, cost record |
| Afterwards | The order can be shipped. |
| Permissions | `accounts.manage_manufacturing` |
| Rules | [BR-R19](../01-business/BUSINESS_RULES.md), [BR-R26](../01-business/BUSINESS_RULES.md), [BR-R27](../01-business/BUSINESS_RULES.md) |
| API | [manufacturing](../07-api/api-modules/manufacturing.md) |
| Tables | [`manufacturing.PrintJob`](../06-database/tables/manufacturing.md#db-021--manufacturingprintjob), [`manufacturing.PrintJobEvent`](../06-database/tables/manufacturing.md#db-022--manufacturingprintjobevent), [`manufacturing.Spool`](../06-database/tables/manufacturing.md#db-137--manufacturingspool), [`manufacturing.QualityInspection`](../06-database/tables/manufacturing.md#db-023--manufacturingqualityinspection), [`manufacturing.PackingChecklist`](../06-database/tables/manufacturing.md#db-024--manufacturingpackingchecklist), [`manufacturing.JobCostRecord`](../06-database/tables/manufacturing.md#db-138--manufacturingjobcostrecord) |

**Steps**

1. The job waits in the list with its due date.
2. The operator assigns a printer and a spool.
3. They start the job, and can pause it.
4. At the end they enter the material used; the spool weight goes down.
5. Quality check: passed or failed.
6. Packing list; the order becomes *processing*.

**Other paths**

- Failed print or check: a new job is created.

**When something goes wrong**

- Material or size does not fit: the assignment is refused.
- The order was cancelled: only *Stop print job* is possible.

```mermaid
flowchart TD
    A[Job waiting] --> B{Printer and spool fit?}
    B -- No --> A
    B -- Yes --> C[Assigned]
    C --> D[Printing]
    D -- Fails --> E[New job]
    E --> A
    D --> F[Completed, spool weight reduced]
    F --> G{Quality check}
    G -- Failed --> E
    G -- Passed --> H[Packed]
    H --> I[Ready to ship]
```

## PROC-017 Company registration

Give a company an account with its own prices.

| | |
| --- | --- |
| Starts when | Someone registers a company at `/b2b`. |
| Actors | Company admin, staff |
| Before it starts | Signed in. |
| Input | Legal name, GSTIN, address |
| Result | Verified company |
| Afterwards | Members see agreed prices in the shop. |
| Permissions | Signed in; `accounts.manage_order` |
| Rules | [BR-R28](../01-business/BUSINESS_RULES.md) |
| API | [b2b](../07-api/api-modules/b2b.md) |
| Tables | [`b2b.Organisation`](../06-database/tables/b2b.md#db-025--b2borganisation), [`b2b.OrganisationMembership`](../06-database/tables/b2b.md#db-026--b2borganisationmembership), [`b2b.OrganisationPriceListItem`](../06-database/tables/b2b.md#db-140--b2borganisationpricelistitem), [`b2b.EnterpriseEnquiry`](../06-database/tables/b2b.md#db-031--b2benterpriseenquiry) |

**Steps**

1. The system checks the format of the GSTIN.
2. The company waits for verification; the person becomes its admin.
3. Staff verify, reject or suspend it.
4. Staff add other members, agreed prices and credit terms.

**Other paths**

- Larger wishes: an enquiry without an account.

**When something goes wrong**

- GSTIN not valid: refused.

## PROC-018 Company quote and purchase order

Agree prices and buy with internal approval.

| | |
| --- | --- |
| Starts when | A member sends a request for quote or a purchase order (API). |
| Actors | Company member, approver, staff |
| Before it starts | Verified company. |
| Input | Products or descriptions, quantities, prices |
| Result | Shop order, invoice |
| Afterwards | The order has taken the stock. On credit it can be shipped at once; finance records the bank payment. |
| Permissions | Company members by role; `accounts.manage_order` |
| Rules | [BR-R28](../01-business/BUSINESS_RULES.md), [BR-R29](../01-business/BUSINESS_RULES.md) |
| API | [b2b](../07-api/api-modules/b2b.md) |
| Tables | [`b2b.RequestForQuote`](../06-database/tables/b2b.md#db-027--b2brequestforquote), [`b2b.RFQLineItem`](../06-database/tables/b2b.md#db-142--b2brfqlineitem), [`b2b.RFQMessage`](../06-database/tables/b2b.md#db-030--b2brfqmessage), [`b2b.PurchaseOrder`](../06-database/tables/b2b.md#db-028--b2bpurchaseorder), [`b2b.PurchaseOrderLineItem`](../06-database/tables/b2b.md#db-143--b2bpurchaseorderlineitem), [`orders.Order`](../06-database/tables/orders.md#db-089--ordersorder) |

**Steps**

1. The member sends a request for quote.
2. Staff answer with prices and an end date; both can write messages.
3. The member accepts or rejects.
4. The member raises a purchase order.
5. Within their spending limit it is approved at once, otherwise by an approver.
6. It is converted into a shop order, which takes the stock.
7. Prepaid: the company pays within 7 days and then gets the invoice. On credit: staff ship it, the invoice is issued with the shipment at the latest, and finance records the payment when it arrives.

**Other paths**

- Typed prices below the agreed or catalogue price: only staff can convert it.

**When something goes wrong**

- Request expired: cannot be accepted.
- No phone number, or too little stock: the purchase order is not converted.
- Prepaid and not paid within 7 days: the order is cancelled and the stock returns.

```mermaid
flowchart TD
    A[Request for quote] --> B[Staff send prices]
    B --> C{Member accepts?}
    C -- No --> D[Closed]
    C -- Yes --> E[Purchase order]
    E --> F{Within the spending limit?}
    F -- No --> G{Approver}
    G -- Rejects --> D
    G -- Approves --> H[Approved]
    F -- Yes --> H
    H --> I{Prices agreed?}
    I -- Yes --> J[Member or staff convert it]
    I -- No --> K[Only staff convert it]
    J --> L[Shop order]
    K --> L
```

## PROC-019 Support ticket

Answer a customer's question in the promised time.

| | |
| --- | --- |
| Starts when | A customer opens a ticket at `/support`, or replies by email. |
| Actors | Customer, support agent, system |
| Before it starts | Signed in to open a ticket. |
| Input | Subject, category, priority, text, files |
| Result | Answered ticket |
| Afterwards | Missed deadlines are marked every 15 minutes and emailed to support. |
| Permissions | Owner; `accounts.manage_support`; a shared secret for inbound email |
| Rules | [BR-R30](../01-business/BUSINESS_RULES.md) |
| API | [support](../07-api/api-modules/support.md) |
| Tables | [`support.SupportTicket`](../06-database/tables/support.md#db-032--supportsupportticket), [`support.TicketMessage`](../06-database/tables/support.md#db-033--supportticketmessage), [`support.TicketAttachment`](../06-database/tables/support.md#db-034--supportticketattachment), [`support.TicketAssignmentRule`](../06-database/tables/support.md#db-035--supportticketassignmentrule) |

**Steps**

1. The system gives the ticket a number and deadlines, and assigns it by the rules.
2. The agent answers or writes an internal note (API).
3. The customer gets an email and can reply.
4. The agent marks the ticket as solved and closes it.

**Other paths**

- The customer replies to a solved ticket: it opens again.

**When something goes wrong**

- File type not allowed or too large: refused.
- Email without a ticket number: refused.

## PROC-020 Service request

Plan and carry out a repair, maintenance or installation.

| | |
| --- | --- |
| Starts when | The customer sends a request. |
| Actors | Customer, support |
| Before it starts | Signed in. |
| Input | Type, printer, problem, address |
| Result | Closed request |
| Afterwards | Payment for the service happens outside the system. |
| Permissions | Owner; `accounts.manage_support` |
| Rules | None numbered; only the allowed steps are possible |
| API | [support](../07-api/api-modules/support.md) |
| Tables | [`support.ServiceRequest`](../06-database/tables/support.md#db-036--supportservicerequest), [`support.ServiceRequestStatusHistory`](../06-database/tables/support.md#db-037--supportservicerequeststatushistory) |

**Steps**

1. Staff plan a date or send a price.
2. The customer accepts the price.
3. Staff start, complete and close the work.

**Other paths**

- The customer cancels before the work starts.

**When something goes wrong**

- A step that is not allowed: refused.

## PROC-021 Stock adjustment

Correct the stock with a reason and an approval.

| | |
| --- | --- |
| Starts when | A count differs, goods arrive, or goods are damaged. |
| Actors | Inventory manager |
| Before it starts | Product and warehouse exist. |
| Input | Quantity, reason |
| Result | New stock, ledger entry |
| Afterwards | The person who created an adjustment can also approve it. |
| Permissions | `accounts.manage_inventory` in the API; change permission in Django admin |
| Rules | [BR-R09](../01-business/BUSINESS_RULES.md), [BR-R11](../01-business/BUSINESS_RULES.md) |
| API | [inventory](../07-api/api-modules/inventory.md) |
| Tables | [`inventory.InventoryAdjustment`](../06-database/tables/inventory.md#db-009--inventoryinventoryadjustment), [`inventory.InventoryLevel`](../06-database/tables/inventory.md#db-074--inventoryinventorylevel), [`inventory.InventoryMovement`](../06-database/tables/inventory.md#db-008--inventoryinventorymovement) |

**Steps**

1. Staff create the adjustment in Django admin.
2. They run *Approve selected stock adjustments*.
3. The system changes the stock and writes the ledger.

**Other paths**

- Opening stock comes from a count file; a second, different count is reported, not applied.

**When something goes wrong**

- The result would be below zero or below what is reserved: refused.

## PROC-022 Stock transfer

Move stock to another warehouse.

| | |
| --- | --- |
| Starts when | Staff create a transfer. |
| Actors | Inventory manager |
| Before it starts | Enough available stock at the source. |
| Input | Products, quantities, both warehouses |
| Result | Two ledger entries |
| Afterwards | The total over all warehouses is the same. |
| Permissions | Change permission in Django admin |
| Rules | [BR-R09](../01-business/BUSINESS_RULES.md) |
| API | [inventory](../07-api/api-modules/inventory.md) |
| Tables | [`inventory.InventoryTransfer`](../06-database/tables/inventory.md#db-010--inventoryinventorytransfer), [`inventory.InventoryTransferItem`](../06-database/tables/inventory.md#db-082--inventoryinventorytransferitem), [`inventory.InventoryLevel`](../06-database/tables/inventory.md#db-074--inventoryinventorylevel), [`inventory.InventoryMovement`](../06-database/tables/inventory.md#db-008--inventoryinventorymovement) |

**Steps**

1. Staff create the transfer.
2. *Dispatch* takes the stock from the source and shows it as on the way.
3. *Receive* adds it at the destination.

**When something goes wrong**

- Not enough stock: refused.

## PROC-023 Payment comparison

Find every difference with Razorpay.

| | |
| --- | --- |
| Starts when | Daily job; finance looks at the list. |
| Actors | System, finance |
| Before it starts | The worker runs. |
| Input | Payments and refunds of the last days |
| Result | List of differences, alert |
| Afterwards | Nothing is corrected by itself. |
| Permissions | `accounts.manage_finance` |
| Rules | [BR-R14](../01-business/BUSINESS_RULES.md), [BR-R17](../01-business/BUSINESS_RULES.md) |
| API | [payments](../07-api/api-modules/payments.md) |
| Tables | [`payments.ReconciliationMismatch`](../06-database/tables/payments.md#db-098--paymentsreconciliationmismatch), [`payments.Payment`](../06-database/tables/payments.md#db-096--paymentspayment), [`payments.Refund`](../06-database/tables/payments.md#db-097--paymentsrefund) |

**Steps**

1. The job reads the payments at Razorpay.
2. It writes each difference into *Reconciliation mismatches*.
3. Finance solves it, for example by retrying a refund.

**When something goes wrong**

- Razorpay does not answer: the job tries again later.

## PROC-024 Low stock and buying

Order new goods in time and watch the ledger.

| | |
| --- | --- |
| Starts when | Daily ledger comparison; a low stock email after the 5-minute hold check. |
| Actors | System, inventory manager, supplier |
| Before it starts | Reorder rules, or the default limit of 5 pieces. |
| Input | Stock levels |
| Result | Supplier order, emails |
| Afterwards | The received amount on the supplier order is not updated, because no screen receives goods. |
| Permissions | `accounts.manage_inventory` |
| Rules | [BR-R09](../01-business/BUSINESS_RULES.md) |
| API | [inventory](../07-api/api-modules/inventory.md) |
| Tables | [`inventory.ReorderRule`](../06-database/tables/inventory.md#db-078--inventoryreorderrule), [`inventory.Supplier`](../06-database/tables/inventory.md#db-079--inventorysupplier), [`inventory.PurchaseOrder`](../06-database/tables/inventory.md#db-011--inventorypurchaseorder), [`inventory.InventoryMovement`](../06-database/tables/inventory.md#db-008--inventoryinventorymovement) |

**Steps**

1. The system emails the Inventory Managers about low stock.
2. Staff record a supplier order.
3. The goods arrive and staff add them with a stock adjustment.
4. Every day the stock is compared with the ledger and differences are reported.

**When something goes wrong**

- A difference with the ledger: engineering has to look; nothing is corrected by itself.

## PROC-025 Content and pictures

Change the website without a developer.

| | |
| --- | --- |
| Starts when | An editor wants to change something. |
| Actors | Content editor |
| Before it starts | Staff account. |
| Input | Texts, pictures, dates |
| Result | Published content |
| Afterwards | The shop shows the change within about a minute. |
| Permissions | `accounts.manage_content`; Wagtail groups |
| Rules | None numbered |
| API | [cms](../07-api/api-modules/cms.md), [cms-v2](../07-api/api-modules/cms-v2.md), [media](../07-api/api-modules/media.md) |
| Tables | [`editorial.EditorialHomePage`](../06-database/tables/editorial.md#db-149--editorialeditorialhomepage), [`cms.Page`](../06-database/tables/cms.md#db-038--cmspage), [`cms.Banner`](../06-database/tables/cms.md#db-146--cmsbanner), [`media_master.MediaAsset`](../06-database/tables/media_master.md#db-040--media_mastermediaasset) |

**Steps**

1. Home page, header, footer and editorial pages: edit in Wagtail at `/cms-admin/`, look at the preview, publish.
2. Legal pages, banners, menus, blog posts and redirects: edit in Django admin and publish.
3. Pictures: upload in the picture library or at the product.

**Other paths**

- Legal pages stay hidden until published.

**When something goes wrong**

- Unsafe link or picture type: refused.

## PROC-026 Accounting export

Give the accountant the figures of a period.

| | |
| --- | --- |
| Starts when | Finance requests an export in Django admin. |
| Actors | Finance, worker |
| Before it starts | The worker runs. |
| Input | Seller, start and end date |
| Result | ZIP file |
| Afterwards | The file is emptied after its expiry date; the request stays on record. |
| Permissions | `accounts.manage_finance` |
| Rules | [BR-R06](../01-business/BUSINESS_RULES.md) |
| API | None |
| Tables | [`accounting.AccountingExport`](../06-database/tables/accounting.md#db-042--accountingaccountingexport) |

**Steps**

1. Finance creates the export.
2. A job writes the CSV files into a ZIP.
3. Finance downloads it through a short-lived link.

**When something goes wrong**

- The job fails: the export is marked as failed; request it again.

## PROC-027 Catalogue import

Load products, specifications, prices, tax data and stock from files.

| | |
| --- | --- |
| Starts when | Staff have new or changed files. |
| Actors | Product manager, superuser |
| Before it starts | Files with the expected columns, in the right order. |
| Input | CSV or Excel files |
| Result | Catalogue |
| Afterwards | Products are visible when they are active. |
| Permissions | `accounts.manage_product`; add and change permission in Django admin |
| Rules | [BR-R05](../01-business/BUSINESS_RULES.md), [BR-R20](../01-business/BUSINESS_RULES.md) |
| API | [catalog](../07-api/api-modules/catalog.md) |
| Tables | [`catalog.Product`](../06-database/tables/catalog.md#db-045--catalogproduct), [`catalog.ProductVariant`](../06-database/tables/catalog.md#db-049--catalogproductvariant), [`tax.ProductTaxMapping`](../06-database/tables/tax.md#db-052--taxproducttaxmapping), [`pricing.PriceListItem`](../06-database/tables/pricing.md#db-055--pricingpricelistitem), [`inventory.InventoryMovement`](../06-database/tables/inventory.md#db-008--inventoryinventorymovement) |

**Steps**

1. Staff import the files in the order of the [import guide](../12-operations/CATALOGUE_IMPORT_GUIDE.md).
2. The system checks each row and shows errors.
3. Good rows are saved; empty cells do not delete existing data.
4. Staff verify tax and compatibility records.

**Other paths**

- Screen import or management command.

**When something goes wrong**

- Rows with errors are listed and not saved.

## Statuses

The allowed steps of every record that moves through statuses, as the code checks them. Anything else is refused.

### Order status

```mermaid
stateDiagram-v2
    [*] --> pending_payment
    pending_payment --> paid
    pending_payment --> cancelled
    paid --> processing
    paid --> cancelled
    paid --> refunded
    processing --> shipped
    processing --> cancelled
    shipped --> delivered
    shipped --> return_requested
    delivered --> return_requested
    return_requested --> returned
    return_requested --> delivered
    returned --> refunded
    cancelled --> [*]
    refunded --> [*]
```

### Print quote status

```mermaid
stateDiagram-v2
    [*] --> submitted
    submitted --> under_review
    submitted --> quoted
    submitted --> rejected
    submitted --> expired
    under_review --> quoted
    under_review --> rejected
    under_review --> expired
    quoted --> accepted
    quoted --> revision_requested
    quoted --> expired
    quoted --> rejected
    revision_requested --> under_review
    revision_requested --> quoted
    revision_requested --> rejected
    revision_requested --> expired
    accepted --> paid
    accepted --> expired
    paid --> [*]
```

### Print job status

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> assigned
    assigned --> printing
    printing --> paused
    paused --> printing
    printing --> completed
    completed --> qc_passed
    completed --> failed
    qc_passed --> packed
    assigned --> failed
    printing --> failed
    paused --> failed
    queued --> cancelled
    packed --> [*]
```

A failed job stays *failed*; the system creates a new job for the reprint. *Stop print job* cancels a started job of a cancelled order.

### Personalised order status

```mermaid
stateDiagram-v2
    [*] --> submitted
    submitted --> preview_uploaded
    preview_uploaded --> revision_requested
    preview_uploaded --> approved
    revision_requested --> preview_uploaded
    approved --> in_production
    in_production --> [*]
```

### 3D file status

```mermaid
stateDiagram-v2
    [*] --> pending_upload
    pending_upload --> uploaded
    pending_upload --> manual_review_only
    pending_upload --> rejected
    pending_upload --> expired
    uploaded --> expired
```

The check of the file has its own status: *pending*, then *ok*, *warning*, *failed* or *quarantined*.

### Return status

```mermaid
stateDiagram-v2
    [*] --> requested
    requested --> approved
    approved --> rejected
    approved --> refunded
    rejected --> [*]
    refunded --> [*]
```

The data also knows *received* and *inspected*, but no code sets them.

### Shipment status

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> created
    pending --> failed
    failed --> created
    created --> in_transit
    in_transit --> delivered
    created --> delivered
    delivered --> [*]
```

### Company request and purchase order status

```mermaid
stateDiagram-v2
    state "Request for quote" as R {
        [*] --> submitted
        submitted --> quoted
        quoted --> accepted
        quoted --> rejected_by_member
        quoted --> expired
    }
    state "Purchase order" as P {
        [*] --> pending_approval
        pending_approval --> approved
        pending_approval --> rejected
        approved --> converted_to_order
    }
```

### Service request status

```mermaid
stateDiagram-v2
    [*] --> submitted
    submitted --> scheduled
    submitted --> quoted
    submitted --> cancelled
    scheduled --> quoted
    scheduled --> in_progress
    scheduled --> cancelled
    quoted --> quote_accepted
    quoted --> cancelled
    quote_accepted --> in_progress
    quote_accepted --> cancelled
    in_progress --> completed
    completed --> closed
    closed --> [*]
```

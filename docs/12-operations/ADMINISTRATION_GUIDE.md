# Administration guide

How staff work in Django admin, Wagtail and the staff pages of the shop.

## Sign in

1. Open `/admin/` on the API address.
2. Enter your email address and password.
3. The first time, scan the code with an app for one-time codes and enter the six digits. Later only enter the digits. Each code works once.

After five wrong attempts, wait a minute. Lost phone: a superuser removes your two-step login on your user page.

**Which screens you see depends on your role.** [Screens per role](../08-ui-ux/ROLE_BASED_SCREENS.md) shows what each role sees and changes. Nobody but a superuser can delete; switch setup data off instead.

## The side menu

| Section | Screens |
| --- | --- |
| Overview | Dashboard (the seller portal: seller and bank status, stock per godown, orders to ship, quick links), link to Wagtail |
| Catalog & Inventory | Scan barcode, products, categories, 3D models, brands, variants, warehouses, old stock levels |
| Product Attributes, Product Compatibility | Specifications; what works together |
| GST, HSN & Tax | Tax groups, rates, codes, rules, mappings |
| Pricing Master | Price lists, tiers, costs, history, rules, exchange rates |
| Warehouse & Procurement | Locations, stock levels, batches, serial numbers, ledger, adjustments, transfers, reorder rules, suppliers, orders |
| Orders & Fulfilment | Orders, payments, invoices, accounting exports, shipments, delivery areas, return and warranty settings, returns |
| 3D Printing & Manufacturing | Print files, personalised orders, print jobs, printers, quotations, pricing |
| CMS & Content | Pages, banners, menus, blog, redirects, help articles |
| Pictures | Library, where pictures are used |
| B2B, Support & Growth | Companies, requests, tickets, coupons, feature flags |
| Accounts & Security | Users, groups, audit log, events |

Screens for money and history are read only. Use their actions instead.

## Orders

**Ship an order.** *Orders* → tick the order → action *Create shipment (marks the order shipped)*. It books straight away when the catalogue has the weight and box of every product. Otherwise, such as for printed products, it asks you to open the order in the OMS (*Manage*): type the weight and size of the packed parcel, then *Create Shipment*. Use the same screen when your box differs from the catalogue. The tracking number appears and the customer gets an email. With Delhivery, print the label in its panel.

- "The courier is not set up": the login is missing on the server.
- "No print job has passed quality check": finish the print job first.
- An error from the courier: correct the address or weight and run the action again. Nothing is booked twice.

**Mark as delivered** is only needed when the courier does not report it.

**Company orders.** Converting a purchase order takes the stock. A company on credit gets its goods first: ship as above. When the money is in the bank: *Orders* → filter *company payment* → tick the order → *Record bank payment of a company order* → bank reference and date. Needs the finance role. The order becomes paid and the invoice is issued with the company's GSTIN. To pay a company back, transfer the money by bank first. Then for a cancelled order: tick it → *Record bank refund of a cancelled company order* → bank reference. For a return: fill in the bank reference in *Inspect and refund / reject*. The credit note is issued by itself.

**Refund again.** *Orders* → filter *refund due* → *Refund cancelled order in full (retry)*.

## Returns

1. *Returns* → open the request and look at the photos.
2. *Approve return (books reverse pickup)*. The courier collects the parcel. When the courier refuses the pickup: *Approve return (customer sends it back, no pickup)*. The customer gets an email with the seller's address and who pays, as in the returns policy.
3. When it arrives: *Inspect and refund / reject*. Choose full, partial with an amount, or reject. Tick restock only if the item can be sold again.

The refund leaves at once and cannot be undone. A partial refund also closes the order as *refunded*.

## Products, prices and stock

| Task | How |
| --- | --- |
| New product | *Products* → *Add*. Name, category, type, then at least one variant with SKU, price without GST, MRP, HSN code, GST rate. Add the weight: without it, every parcel is declared as 1 kg |
| Many products | *Products* → *Import*. Order and columns: [import guide](CATALOGUE_IMPORT_GUIDE.md) |
| Pictures | On the product page, or *Picture Library*. JPEG, PNG, WebP or AVIF up to 10 MB |
| Change a price | On the variant. Price lists and tiers do not change the checkout today |
| Correct stock | *Stock Adjustments* → *Add* → save → action *Approve selected stock adjustments*. More than 10 units: someone else approves it |
| Move stock | *Stock Transfers* → *Add* → *Dispatch* → *Receive* |
| Opening stock | Import a count file. A second, different count is reported, not applied |
| Supplier delivery | *Supplier orders*: set the order to *Approved*, then tick it → *Receive goods* → accepted and rejected units per product. Accepted units go into stock; the order closes when everything has come |
| Find a product by barcode | *Scan barcode*: scan, type the code or SKU, or *Use camera*. Shows prices and stock per godown |
| Starter data | Import the files of `backend/data/import/` on their screens, in the order of its `README.md` |
| Fields that link to another record | Type part of the name or code in the search box; lists show *CODE - Name* |
| Coupon | *Coupons* → *Add*. Excluded categories and brands get no discount; write their slugs. A main category covers its subcategories |

## Custom printing

- **Quotes** at `/admin/quotations` in the shop: look at the file, enter price, delivery and GST, send or reject.
- **Print jobs** at `/admin/manufacturing`: assign printer and spool → start → pause if needed → complete with the weight used → quality check → pack. A failed job creates a new one.
- **Print prices**: *Pricing Configs*. A new version applies to new estimates; old quotes keep theirs.
- **Options**: materials, colours, qualities, finishes. A resin colour needs its resin type.

## Companies, support, personalised products

| Task | Where |
| --- | --- |
| Verify a company | *Organisations* → status |
| Agreed prices | In the company |
| Quotes and purchase orders of companies | Only through the API |
| Answer a ticket | Only through the API |
| Upload a preview, start production | Only through the API |
| Help articles | *Help Articles* |

The API-only tasks are a known gap ([PROD-081](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-081)).

## Content

**Home page, header, footer, editorial pages and blog:** Wagtail at `/cms-admin/`.

1. Open *Editorial home page*, or run `python manage.py seed_storefront` once to get a draft.
2. Change sections, pictures and links. A product in a section is chosen by its slug.
3. *Preview*, then *Publish*. The shop shows it within about a minute.

Do not rely on a publish date in the future: nothing starts it.

**Terms, privacy, shipping, returns:** Django admin, *CMS Pages & Slugs*. Importing the policy file replaces the pages and hides them until you publish them again. No page may still show text in [brackets].

## Settings

| Setting | Where | Careful |
| --- | --- | --- |
| Features on or off | *Feature Flags* | Works at once |
| Times of background jobs | *Scheduled jobs* | Works within a minute; each job has limits |
| Courier | `courier_delhivery`, `courier_shiprocket` | With both off, nothing ships |
| Where we deliver | *Delivery Areas* | An empty list means everywhere the courier goes |
| Return window, eligible types, warranty charge | *Return and Warranty Settings* | |
| Seller, GSTIN | *Sellers* | With any GSTIN the shop charges GST |
| *Seller information* page (`/seller-information`, linked in the footer) | *Sellers* | It shows the company name, address, state, email, phone, support hours, GST status and, if filled in, the *Complaints contact* and *Email for complaints*. Never the PAN or the bank account |
| Manufacturer on product pages | *Products*, *Made by us*; for many at once the actions *Made by us: tick for selected* and *untick for selected* | Ticked: name and address come from *Sellers* and follow it. Not ticked: the text in *Manufacturer* |
| Where customers may read the legal name | *Sellers*, *Show the legal name in* | Nothing ticked: only on invoices and refund receipts. The law may ask for it on the shop: ask the lawyer ([PROD-118](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-118)). When you save a product, policy, About text or email with the name in it, a yellow message says whether customers will see it |
| WhatsApp button, social media pages | *CMS & Content* → *WhatsApp & Social Media* | Each page has an order and can be switched off. *Footer*, *About page* and *Support page* decide where it shows. *Weekly check* tells whether the link still leads to a page; *Page not found* also shows on the admin home. *Could not be checked* is normal for Instagram, Facebook, X and Pinterest, which do not tell robots whether a page exists |

## Staff accounts (Admin)

1. *Users* → *Add*: email address, a fresh password, *staff status*, and one group (role).
2. Ask the person to sign in at once: who signs in first with the password chooses the phone for two-step login.
3. If the person needs one more screen for a while, give that table permission to the **person**, not to the group. Each deploy sets the groups back to `backend/accounts/rbac.py`.
4. When somebody leaves, take away *active*. Do not delete the account.

## Accounting export

Finance: *Accounting Exports* → *Add* with seller and dates → wait until it is *ready* → *Download*. The files are explained in the [accounting export guide](../ACCOUNTING_EXPORT.md).

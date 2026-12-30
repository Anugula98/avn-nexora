# Release notes

What changed, newest first. Nothing has been released to production yet; the entries describe the state of the code.

**For each production release** write: date, commit, what customers notice, what staff notice, migrations, settings to change.

## Not yet released

### 2026-12-30 (work on the live catalogue, no code)

- **Products:** all 55 on sale are marked *made by us*, so the manufacturer follows the seller record. 11 texts no longer sound like a toy; figures sold with paints say *for ages 14 and over*.
- **MRP and GST rate:** the 110 printed variants on sale have 18% instead of 0%, and the price plus 18% as MRP. Prices are unchanged, and customers pay no GST while there is no GSTIN.
- **Before `prepare_launch --fill-mrp`:** check the GST rate of the variants. The command adds the stored rate; with 0% the MRP is only the price.

### 2026-12-30 (an unpaid order on the cart page)

- **Customers, cart:** placing an order empties the cart. Who comes back without paying now sees the order on the cart page, with *Pay now* and *Change order*. *Change order* cancels the unpaid order and puts its products back in the cart. It also works without an account, in the same browser. An order that was paid in the meantime is never cancelled this way. Custom prints and company orders keep their own pages.
- **Fixed, coupons:** a coupon on an unpaid order can be used again when the customer or staff cancel the order. Before, only the automatic cancelling after 30 minutes gave it back.
- No migrations, no settings to change.

### 2026-12-30 (link to the Fair Shopping Declaration, two corrections in the policy texts)

- **Customers:** the footer links the *Fair Shopping Declaration* once staff publish it.
- **Staff, policies:** the texts of `prepare_policies` match what is published: free delivery no longer needs a coupon code, and 8 years for order records is the shop's own choice. No migrations, no settings to change.

### 2026-12-30 (ready for the lawyer: one command, a legal label, no box ticked beforehand)

- **Staff, launch:** `python manage.py prepare_launch --complaints-name "..." --complaints-email "..."` shows the legal name on product, policy, seller and order pages and in the footer, saves the contact for complaints, adds the label template `legal-100x150`, saves the policy texts as drafts and lists what is still open: GSTIN, policies to publish, MRP, HSN, texts that sound like a toy. `--check` only lists and changes nothing. `--fill-mrp` gives products without an MRP their price with GST as MRP; settle the prices first. Safe to run again: what staff changed stays.
- **Staff, labels:** *Package label with all legal details* (100 x 150 mm) has every detail of Rule 6 of the Legal Metrology (Packaged Commodities) Rules in letters of 2.5 mm or more. New field: *Unit sale price*. A label is refused when the MRP is below the price with GST (before: without GST).
- **Customers, product page:** the MRP also shows when it is the same as the price.
- **Customers, checkout and quotations:** *Save this address to my account* is no longer ticked beforehand.
- **Catalogue files:** the filament texts no longer name toys as a use. Import them again, or change the texts in the admin.
- No migrations, no settings to change.

### 2026-12-30 (GST registration and the rules of 2027)

- **Customers, prices:** every price includes GST first; the price before GST stands below it for companies. The price filter counts with GST. A discount is measured from the lowest price of the 30 days before, never from MRP. While the seller has no GSTIN, nothing mentions GST, as before.
- **Customers, GST on delivery ([PROD-033](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-033)):** delivery has the rate of the goods, in the checkout, quotations, invoices and the accounting export. Orders from before keep what was paid.
- **Customers, consent:** an order, an account and a print request need a tick for *18 or older* and the terms.
- **Customers, support:** a new ticket sends the customer its number and a copy.
- **Invoices:** the legal seller stands below the company name in the same size; reverse charge and the state code of the place of supply are shown. Custom prints have HSN 3926.
- **Staff, policies:** `python manage.py prepare_policies` puts the 2027 texts into Wagtail as drafts. Read and publish each one. `{{gst_statement}}` follows the GSTIN.
- **Staff, retention:** ended tickets go after 730 days (`RETENTION_SUPPORT_TICKET_DAYS`), internet addresses in the audit log after 365 (`RETENTION_SECURITY_LOG_DAYS`).
- **Safety:** with a made-up GSTIN such as `29XXXXX0000X1Z4` and Razorpay's live keys, ordering stays paused.
- **Free delivery:** the amount in *Delivery Settings* counts with GST, as customers see it in the cart.
- **Migrations:** `editorial.0015` and `shipping.0008` (help texts only).

### 2026-12-30 (two details in the cart popup)

- **Customers, popup:** a filament without a picture shows as a spool in its colour, as in the cart, not as an icon.
- **Customers, popup:** the count says *1 of this in your cart*, because the cart can hold other products too.
- No migrations, no settings to change.

### 2026-12-30 (five improvements to cart, orders and emails)

- **Customers, emails:** order emails name the same five stages as the order page: Order placed, Payment confirmed, Packed & Processed, Shipped, Delivered.
- **Customers, small cart:** the cart that opens from the header has + and - for each product, and *Remove*.
- **Customers, popup:** after adding a product, the popup suggests one or two others: what staff linked under compatibility (*Goes well with this*), or else a mix of products in stock (*You may also like*).
- **Customers, orders:** *Change address* on the order page, until the order is packed or the parcel is booked. The price stays, the delivery date can move. Not for company orders. With GST on the order the state cannot change. An invoice that was already issued keeps the first address.
- **Staff, orders:** an address that the customer changed leaves a staff note with the old address, and an entry in the audit log.
- **Staff, free delivery:** *Delivery Settings* in the admin has *Free delivery from (₹)*. It is empty, so nothing is free until staff enter an amount. The cart then says how much is missing, and the checkout charges nothing from that amount on. The value counts before coupons.
- **Migrations:** `shipping.0007`, which only adds a table. No settings to change on the server.

### 2026-12-30 (edit an address in the checkout, same order stages)

- **Customers:** each saved address in the checkout has an *Edit* button. The changed address is used for the order and saved to the account.
- **Customers:** the page after paying shows the same stages as the order page: Order placed, Payment confirmed, Packed & Processed, Shipped, Delivered.

### 2026-12-30 (backup every 4 hours)

- **Server:** the backup runs every 4 hours instead of once a night (changed on the server, not by a deploy).
- **Staff:** Sentry mails the owner when no backup has succeeded for 10 hours (before: 30).
- No migrations, no settings to change.

### 2026-12-30 (where social media links show, and a weekly check of them)

- **Staff, places:** each social media page has ticks for *Footer*, *About page* and *Support page*. Pages that exist keep the footer and the About page, so nothing changes until somebody edits them.
- **Staff, weekly check:** early on Mondays the shop opens every active link and notes the result next to it. *Page not found* also shows on the admin home. The check never switches a link off. Instagram, Facebook, X and Pinterest do not tell robots whether a page exists, so they always show *Could not be checked*.
- **Migrations:** `editorial.0014`, which only adds columns. The job *Check social media links* can be moved or switched off in *Scheduled jobs*.

### 2026-12-30 (adding to the cart)

- **Fixed:** pressing *Add to cart* again set the number back to 1. Now it adds to what is in the cart, up to 10 pieces of a product. At the limit, or without enough stock, the message says how many the cart already has.
- **Customers:** after adding, a popup says *Added [product] successfully to the cart*, with the picture, how many the cart has now, the cart total, and buttons to the cart and the checkout.
- *Buy now* still orders exactly the chosen number. No migrations, no settings to change.

### 2026-12-30 (new checkout)

- **Customers:** the checkout shows the products with pictures beside every step, saved addresses as cards, the expected delivery date before ordering, and one button per step. On a phone the total and the button stay at the bottom of the screen. While paying there is only a short header and footer.
- **Customers, payment:** the last step says *Pay* with the amount instead of *Order received*. The customer picks UPI, card, net banking or wallet, and Razorpay's window opens there with the name, email and phone filled in. There are clear messages for a failed payment and for one the bank has not confirmed yet, and a page for the paid order. The page says that an unpaid order is cancelled after 30 minutes.
- **Customers, orders:** the page of an unpaid order has a *Pay now* button. Company orders do not have it: they are paid by bank transfer.
- **Fixed:** when a price changed during the checkout, the message named the product by a number. It says the name now.
- **Technical:** the checkout session has `expected_delivery_date`, an order has `can_pay_online`, and starting a payment for an order also answers `amount_paise` and `checkout_key`. No migrations, no settings to change.

### 2026-12-30 (the shop's alarms reach the owner)

- **Fixed:** errors that the shop writes to its log (Razorpay or the courier does not answer, refused webhooks, a missing backup, a refund with an unknown outcome) never reached Sentry. Now they do, and Sentry mails the owner.
- **Privacy:** ordinary log lines are no longer copied to Sentry, and email addresses in error messages are masked.
- No migrations, no settings to change.

### 2026-12-29 (seller information page, manufacturer from the seller record)

- **Customers:** a new page *Seller Information* (`/seller-information`), linked in the footer once the seller has an email address: company name, address, state, email, phone, support hours and whether the shop is registered for GST.
- **Staff, products:** a new tick *Made by us* on *Shipping & Warranty*. Ticked, the product page takes the manufacturer's name and address from the seller record and follows it when it changes. The text in *Manufacturer* stays stored and shows again without the tick. The product list has actions to tick or untick many products, and the product file has the column `made_by_us` at the end.
- **Staff, seller:** optional *Complaints contact* and *Email for complaints*; empty ones are not shown. *Show the legal name in* has one more place, *Seller information page*, not ticked at first.
- **Staff, warning:** saving a product, policy, About text or email with the seller's legal name in it shows a message that says whether customers will see the name. It never stops the saving.
- **Migrations:** `catalog.0027` and `checkout.0018`, both only add columns with a default. No settings to change.

### 2026-12-29 (checkout when the courier is silent)

- **Fixed:** when the courier did not answer, every customer waited up to 30 seconds, and a few of them could stop the shop for everyone. Now the first waits about 8 seconds and the next ones not at all; Sentry tells the owner.
- **Fixed:** the checkout then charged INR 149 for heavy parcels too. It charges the price for the weight now, as the product page says.
- **Fixed:** when the total changed between the summary and the payment, for example the delivery charge, the order was made with another total than the customer had seen. The customer is asked first now.
- **Faster:** fewer database questions for a cart with several products. No migrations, no settings to change.

### 2026-12-29 (emails when a delivery fails)

- **Customers:** when the courier could not deliver, an email says so at once, with the courier's note, the address on the order and a request to reply if the address or phone number is wrong. The tracking page says *The courier could not deliver it* instead of *In transit*.
- **Staff:** the addresses for new order alerts (*Sellers*) get an email with the customer's phone number and a link to the order. Both texts can be changed or switched off in *Email templates*.
- **Technical:** Delhivery does not name a failed attempt. A parcel that is *Pending* right after *Dispatched* counts as one. One email per attempt, none for news older than 24 hours. Migration `notifications.0007`.

### 2026-12-29 (copies of the shop say that they are tests)

- **Visitors:** a copy of the shop on Render or Vercel shows *This is a test shop* with a link to avnnexora.com, and search engines are asked to leave it out. The real shop is unchanged.

### 2026-12-29 (payment failures reach the owner)

- **Alerts:** Sentry is told when Razorpay does not answer, refuses the keys or has none, when several webhooks are refused, and when a payment differs from Razorpay. Before, nobody heard of it ([what to do](../11-devops/MONITORING_AND_LOGGING.md)).
- **Fixed:** the nightly comparison with Razorpay stopped at the first payment that Razorpay does not know. After the change to live keys, one payment with test keys would have stopped the check of all later ones. It is now flagged once, and the check goes on.
- No migrations, no settings to change.

### 2026-12-29 (faster product list)

- **Customers:** the product list is built once and kept for 30 seconds for everyone who is not signed in, so the shop stays quicker with many visitors. A new price or a sold-out product can show in the list up to 30 seconds late; the cart and the checkout always use the current values.
- **Settings:** `PRODUCT_LIST_CACHE_SECONDS` (30; 0 switches it off). No migrations.

### 2026-12-29 (legal name only where staff want it, social media pages in the admin)

- **Customers:** product pages, policies, orders, emails and page details show the company name instead of the seller's legal name. Invoices and refund receipts are unchanged and still carry the legal name.
- **Staff, legal name:** *Sellers* has *Show the legal name in*, with seven places to tick. Nothing is ticked at first. The texts of products and policies stay as they were written; the API replaces the name when it sends them. It finds the name as the seller record spells it. An empty company name now shows as AVN Nexora, not as the legal name. The E-Commerce Rules 2020 appear to ask for the legal name on the shop, so ask the lawyer before launch.
- **Staff, social media:** *CMS & Content > WhatsApp & Social Media* replaces the page in Wagtail. Add any number of pages, put them in order and switch each one on or off. New: Pinterest, Telegram, Threads and *Other*. The pages set before are copied over as active.
- **Settings:** `NEXT_PUBLIC_SOCIAL_*` is no longer read; it can be removed. The details for Google on the home page now also take the social media pages from the admin.
- **Technical:** migrations `checkout.0017` (one field) and `editorial.0013` (one table, copies the older links). The older fields stay.

### 2026-12-29 (new look of invoices, credit notes and emails)

- **Customers:** invoices and credit notes have the shop's mark and colours, a table of products with unit price, and page numbers when there is more than one page. Every email has the matching design, on phones too.
- **Customers:** the phone menu no longer shows "Sign In" to a customer who is signed in, and the sign-in and register pages offer to continue instead of showing their form.
- **Staff:** the words of the emails did not change, and neither did changes made to them in Django admin. Documents issued before keep their old look.
- **Signature:** the seller page in Django admin (Invoices) takes a signature as an upload or an https link. The picture is copied into the database, never gets a public address, and appears on invoices and credit notes issued from then on. The heading of a document is the company name; the legal name is in small print below it.
- **Migration:** `checkout.0016` adds an empty table and an empty column. No settings to change.

### 2026-12-29 (fixes from the test order)

- **Customers:** the invoice shows its date, the product names, the buyer's address and the total in words. The credit note also shows the seller, the buyer and the returned products. Documents issued before keep their old look.
- **Customers:** courier updates use plain words, such as *Parcel registered with the courier* instead of *manifested*.
- **Fixed:** a return could not be approved when the courier refused the pickup. Staff can now approve it for the customer to send back: the email gives the seller's address and says who pays.
- **Fixed:** staff screens booked a parcel without a known box as 20x20x20 cm. They now ask for the weight and size on the order's OMS page.
- **Staff:** the screen for a return names the products and what was paid for them. The seller's address must be filled in. No migrations, no settings to change.

### 2026-12-29 (fewer database queries, alert for a missing backup)

- **Customers:** carts with several products and product pages with many colours load with fewer database queries (PROD-013). A cart of five products needs 11 instead of 19, a product with five colours 19 instead of 31, and neither grows any more. Prices are the same.
- **Staff:** Sentry mails the owner when no backup has succeeded for 30 hours.

### 2026-12-29 (scheduled jobs in the admin)

- **Staff:** the admin has a page *Scheduled jobs* with every background job, its last and next run and the result. Admins can change the times, within limits that protect payments, stock and the privacy promises. See [monitoring](../11-devops/MONITORING_AND_LOGGING.md#scheduled-jobs-in-the-admin).
- **Fixed:** a deploy at the time of a daily job skipped that job until the next day. It now runs right after the deploy.
- **Technical:** one new table, `common_scheduledjob` (migration `common.0009`).

### 2026-12-29 (alert when a worker stops)

- **Staff:** Sentry mails the owner when the scheduler or a background worker stops (PROD-009). Before, emails, invoices and payment checks would have stopped without a word. What to do then is in [monitoring](../11-devops/MONITORING_AND_LOGGING.md#is-a-worker-still-alive). No migrations, no settings to change.

### 2026-12-29 (daily jobs run at a fixed time)

- **Fixed:** the ten daily jobs waited 24 hours from the last start of the scheduler, and every deploy started that wait again. With a deploy a day they never ran: the payment and stock checks and the clean-up of old data. They now run between 4:00 and 4:40 at night, the printer maintenance reminder at 8:00 (Indian time).
- **Staff:** no migrations, no settings to change.

### 2026-12-29 (buying with the keyboard)

- **Fixed (PROD-014):** a button that was working, such as *Add to cart* or *Confirm Order*, lost the keyboard focus, so the next Tab could start in the wrong place. It now keeps the focus and still ignores a second press.
- **Customers:** messages and the quantity box name the product and colour instead of the SKU. The cart button says *1 item*, not *1 items*.
- **Staff:** `{{customer_file_retention_days}}` in a policy page shows how long pictures and files of customers are kept. No migrations, no settings to change.

### 2026-12-29 (old customer files are deleted)

- **Clean-up jobs (PROD-095):** photos of returns, files of support tickets and pictures of personalised orders are deleted 180 days after the case ended. The return, ticket or order itself stays. Files of open cases stay.
- **Setting:** `RETENTION_CUSTOMER_FILE_DAYS`, 180 without it. No migrations.

### 2026-12-29 (company invoices and refund receipts)

- **Companies:** the invoice of a prepaid order is ready once the order is paid. An order on credit gets its invoice when it ships, at the latest. A cancelled order gets no first invoice.
- **Customers:** when an order is cancelled before it got an invoice, a refund receipt comes by email. With GST the case stays listed for finance instead.
- **Staff:** the rules are in the [operations guide](../12-operations/OPERATIONS_GUIDE.md#invoices-and-refunds). No migrations, no settings to change.

### 2026-12-29 (PAN on the invoice until there is a GSTIN)

- **Customers:** while the seller has no GSTIN, the invoice shows the seller's PAN and *not registered for GST*. With a GSTIN it shows the GSTIN instead, as before.
- **Staff:** nothing to do. An invoice keeps the seller details of the day it was issued. No migrations, no settings to change.

### 2026-12-29 (real box size and weight for the courier)

- **Fixed:** a parcel booked without a box size went to the courier as 20x20x20 cm. Stocked products such as filament now use the box size of the product, stacked flat for several pieces. Orders with a printed product still need the size typed in.
- **Fixed:** a size with its own weight is now booked with that weight, the same as the checkout uses for the delivery price.
- **Staff:** what you type in when booking still counts first.

### 2026-12-29 (delivery dates count the time to print and pack)

- **Fixed:** checkout and orders gave only the courier's days. A product printed in 5 business days was promised in 3 days, and the *Delivery delayed* email would have followed. The date now starts when the slowest product of the cart is ready.
- **Fixed:** the PIN code check counted business days as calendar days. Sundays no longer count as a working day; public holidays still do.
- Orders placed before keep their date. No migrations, no settings to change.

### 2026-12-29 (no cart reminders while ordering is paused)

- **Fixed:** customers no longer get the *You left something in your cart* email while ordering is paused. When ordering opens again, carts left in the last 24 to 72 hours are reminded as before.

### 2026-12-28 (origin and manufacturer on product pages)

- **Shop:** *Product details* shows the country of origin, the manufacturer and the packer or importer, when they are filled in.
- **Staff:** the fields are on the product's *Shipping & Warranty* tab. The product file has them at the end: `country_of_origin`, `manufacturer`, `packer_importer`; a blank cell keeps what is stored.
- **To do after the deploy:** fill them in for every product on sale. The lawyer confirms which details are needed ([PROD-118](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-118)).
- Migrations: catalog 0024.
### 2026-12-28 (banners for light mode)

- **Home page:** the banners are light in light mode. The live 3D printer changes by itself; a banner with a picture needs a light picture, and stays dark without one.
- **In Wagtail** (*Banners*): two new optional fields, *Computer picture for light mode* and *Phone picture for light mode*.
- **Fixed:** a visitor who chose light mode saw the dark page for a moment on every visit.
- Migration: banners 0002 (two new columns). It suits the version before.

### 2026-12-28 (lowest price of 30 days beside every discount)

- **Shop:** a product with a discount from MRP also shows *Lowest price in the 30 days before: ₹799*, on cards, product pages and quick view. When the price never changed it says *Lowest price in the last 30 days* with the price itself. For the E-Commerce Rules, rule 4(13), from 1 January 2027.
- **How it counts:** the lowest price in the 30 days before the present price began. After an increase it can be lower than the present price.
- **Price history:** the shop now keeps every selling price with its date, however it was changed (*Catalog > Earlier prices*).
- **To do after the deploy:** older changes were not kept, so the present price counts from the day a product was made. If a price changed in the last 30 days, a superuser adds the earlier price under *Earlier prices*.
- **Open for the lawyer:** whether "50% off" MRP may stay as it is beside the lowest price ([PROD-006](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-006)).
- Migrations: catalog 0023.

### 2026-12-28 (3D files can be uploaded again)

- **Fixed:** since the move to avnnexora.com, browsers blocked the upload of 3D files for custom prints. The shop now allows the API's own address (`PUBLIC_API_ORIGIN`), which is fixed when the shop is built: press **Deploy**.
- No migrations, no settings to change.

### 2026-12-28 (reminders, order alert and welcome email)

- **Review request:** 5 days after delivery, to customers with an account, for products they have not reviewed. At most one in 14 days.
- **Cart reminder:** 24 hours after the last change, to signed-in customers with a confirmed address, for products in stock. At most one in 30 days, and not after an order.
- **Delivery delayed:** the day after the expected date, once per order. **Quote ends soon:** within 48 hours of its end. **Welcome:** after the customer confirms the address.
- **New order alert to the shop** for every paid order and every company order on credit. Choose the addresses under *Seller > New order alerts to*; empty means the seller's email. An answer goes to the customer.
- **Unsubscribe:** review requests and cart reminders have a link. It asks first, because mail scanners open links. Addresses are in Django admin under *Unsubscribed addresses*. Order emails go on.
- Reminders go out between 10 am and 7 pm. Each kind can be switched off under *Email templates*.
- **For the privacy page:** name the review requests, the cart reminders and how to stop them.
- Migrations: checkout 0015, notifications 0006.

### 2026-12-28 (designed emails, and an email for every step)

- **Design:** customer emails have the shop's name, the progress of the order, the products, the amounts in rupees, the address, one button and the contact details. The plain text goes along for old mail programs. Inboxes show the shop's name as the sender, and answers go to the seller's email.
- **New emails:** order being prepared, out for delivery, order cancelled (with what happens to the money), payment not completed, return requested, return not accepted, password changed.
- **Invoice:** the PDF is attached.
- **Better words** in the confirmation, shipped, delivered, return, refund, quote, custom print, verify and password emails. A text that staff changed in Django admin stays.
- **Fixed:** a refused return sent the customer a second *Delivered* email.
- **In Django admin** (*Notifications > Email templates*): every email has a row, a preview, and a tick to switch it off. A mistake such as `{ordernumber}` is refused instead of stopping the email later.
- **For staff:** the note on a refused return is not in the email.
- Migrations: notifications 0005 (new kinds of email and their words). While the deploy runs, an email sent by the old version may wait a few minutes.

### 2026-12-28 (all categories on the home page, "3D preview" on pictures)

- **Home page:** *Shop by category* shows up to 24 categories instead of 12. With 13, the second main category is as large as the first, so that no row has gaps.
- **"3D preview"** is written on the picture of a printed product, on its card and its page, when that picture is marked as an illustration. A picture at a new address starts as a photo, without the label.
- **In Django admin** (*Media > Media assets*): the actions *Mark as 3D preview (not a photo)* and *Mark as photo* change many pictures at once, and the list shows and filters the mark.
- No migrations.

### 2026-12-28 (products printed to order)

- **Printed to order:** a tick on a product (*Products > Shipping & Warranty*). The product then never sells out and needs no stock: carts hold nothing, orders take nothing, cancelling puts nothing back, and it is not in the low-stock lists. The shop says *Printed to order* on the card and *Printed after you order. Ready to send in ... business days* on its page.
- **Product file:** new columns at the end: `key_features`, `dimensions_cm`, `weight_grams`, `lead_time_days`, `made_to_order` and `is_active`. `is_active` = `true` puts a product and its SKU on sale and needs a price; an empty cell changes nothing. Files saved before still fit.
- **Fixed:** the product import made a second category when the slug of a category does not follow its name (*3D Models & Miniatures*). It now looks for the name first, then the slug.
- Migration: catalog 0021 (new column). It suits the version before.

### 2026-12-28 (Services page: a section for every service)

- **New layout of `/services`:** a question form at the top, then a section for every service with its text, short labels, a button and a row of photos. The form makes a support ticket, like the one on About.
- **In Wagtail** (*Pages > Services*): every service has *Materials* (labels) and *Our prints* (up to 30 photos, uploaded there, in a row that scrolls). Without photos the shop shows its own illustration, or only the text. Use only photos of parts that the shop made.
- **Eleven services are written:** prototyping, FDM, small batches and models show. SLA, SLS, vacuum casting, 3D scanning, architectural models, product design and 3D modelling are there but not active: staff tick *Active*, the first field of a service, and publish.
- **Fixed:** the addresses of the smaller sizes of an uploaded picture were wrong.
- Migrations: editorial 0009 and 0011 (fields of a service) and 0010 (the texts, only on a page that staff have not edited). All suit the version before.

### 2026-12-28 (services, WhatsApp, social pages, menu)

- **Services page** at `/services`: text, pictures and steps in Wagtail (*Pages > Services*). A service shows only while *visible* is ticked; resin printing, scanning, design and architectural models are prepared and hidden.
- **WhatsApp:** a round button on every shop page except the checkout opens a chat with the first message typed. On a product page the message holds its link. The number is the seller's mobile number, unless Wagtail (*Settings > WhatsApp and social media*) has another; the button can be switched off there.
- **Social pages** are in the same Wagtail setting, as a name (`@avnnexora`) or a link, and show as icons in the footer and on About. The YouTube link adds `sub_confirmation=1`, which makes YouTube ask to subscribe. No network lets a link follow by itself.
- **Contact details are links everywhere:** email, phone (shown as +91 and two groups of five digits), WhatsApp and a map for the address. In policy pages, emails and Indian phone numbers become links by themselves.
- **Menu and footer:** Home, Services and Top Brands are new; Custom 3D Printing and Corporate Orders are under Services; Compare Products and Order History are gone (products still link to Compare, the account to orders). *Top Brands* shows once a second brand has a product on sale.
- **New package:** react-icons, for the networks' marks.
- Migrations: editorial 0007 (new tables) and 0008 (menu, footer, Services page, social pages from the About settings). Both suit the version before.

### 2026-12-27 (company, contact and bank details in the seller)

- **Bank form:** *Dashboard > Seller > Edit* has a field each for IFSC, bank, city, branch, company name on the account, account number (typed twice), account type and effective date, instead of one text box. The values are checked, never logged and never shown to customers.
- **One place for the company:** company name, email, mobile number, address, city and support hours are in the seller too. The footer, the About, Support and Corporate pages, order emails and new invoices read them. The migration copies what the About settings held, and those fields are gone from that form.
- **Company name first:** orders and the invoice list say *Sold by* with the company name. A new invoice prints the company name with the legal name after it, the address and the contact details. Invoices already issued keep their text.
- **Policies can use the details:** `{{company_name}}`, `{{legal_name}}`, `{{company_email}}`, `{{company_phone}}`, `{{company_address}}` and `{{support_hours}}` in a policy page are filled in from the seller.
- **After the deploy:** fill in the legal name, mobile number and address; the shop shows no address until then.
- Migrations: checkout 0013 (new columns) and 0014 (copies the About details). Both suit the version before.

### 2026-12-27 (deploy script: leftovers and rollback)

- **A leftover container no longer blocks deploys:** what a `docker compose run` without `--rm` left behind was counted as a copy of the API, so every deploy stopped and left two extra copies running.
- **Rollback goes to the last commit that went live:** after a broken commit was deployed twice, the script and the empty *Rollback* box named that same commit.
- **Clearer message** when only the new shop does not start: the API is new by then too.
- No migrations.

### 2026-12-27 (deploys without a gap)

- **The shop keeps answering during a deploy:** `scripts/vps/deploy.sh` stopped the API before the new one had started, so for about 30 seconds product pages showed an error (Sentry: *Product request failed (502)*). It now starts the new API and shop beside the old ones and stops the old ones once the new ones are healthy. If the new version does not start, the old one stays.
- **The first deploy of this change still has the gap:** the server runs the old script once more.
- **Migrations must now suit the version before them**, because it runs until it is replaced: [every later release](../11-devops/PRODUCTION_VPS.md#11-every-later-release).
- No migrations.

### 2026-12-27 (stock import templates)

- **Stock templates match their import:** *CSV Template* and *Excel Template* under Stock Levels, Inventory Batches, Serial Numbers, Reorder Rules, Supplier Products, Warehouse Locations and Stock Policies held the table's own columns (`variant_id`), while the import reads others (`variant_sku`, `warehouse_code`). A filled-in template was refused. They now hold the columns the import reads, and a test checks every template in Django admin.
- **An old template is named:** a file without the needed columns gives one message, *Missing columns: … Download the template again.*
- *Export All* on these screens is unchanged: it still writes the table's own columns and cannot be imported again.
- No migrations.

### 2026-12-27 (stock changes)

- **The second person can no longer be skipped (PROD-104):** the staff stock page and *Quick adjust warehouse stock* changed stock by any amount at once. A change of more than 10 units from either now waits under *Stock Adjustments*, and the admin home shows *Stock changes to approve*. Opening stock and stock counts are still exempt.
- No migrations.

### 2026-12-22 (import templates)

- **Template example rows are never imported:** every *CSV Template* and *Excel Template* in Django admin starts with an example row. An import now leaves out a row exactly like it and says *Row 2 is the template's example row; it was not imported.* Before, an unchanged stock recount template set `AVN-PLAP-001` to 12, and the attribute template added the finish *Matte* ([PROD-071](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-071)). Error messages keep the row numbers of the uploaded file.

### 2026-12-22 (dependency audit)

- **Shop test tools:** jsdom 26.0.0 → 29.1.1, which brings parse5 8.1.1 (GHSA-wp8c-jm64-5g84, high: a crafted page can crash the HTML parser). jsdom only runs the shop's unit tests; the shop itself never used it. One test used `object-position: top-left`, which is not valid CSS; it now uses `left top`.
- **Backend audit:** CI ignores Pillow advisory GHSA-rr9w-vmjp-9cg9 until Pillow ships a fix; the shop never uses the affected ImageMath. [PROD-116](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-116).

### 2026-12-22 (order experience)

- **Guest orders join a new account:** the guest confirmation offers *Create an account* with the checkout email filled in. When that email is verified, earlier guest orders with the same address move to the customer's orders (audit-logged). Never before verification: anyone can type someone else's address.
- **Order emails link to the order:** the paid, shipped and delivered emails end with a link. Account orders open their page; guest links open the tracking page with the code after `#`, which browsers never send to a server, and the page removes it from the address bar. Migration `notifications/0004` adds the link to saved email texts still unchanged from the old default.
- **Order again:** a paid order's page puts its catalogue items back in the cart; custom prints are named as not added.
- **Delivery price before checkout:** the product page shows *Delivery from ₹…* for the product's weight, and the cart the price for its whole weight, with Delhivery as the courier. Another courier still prices at checkout.
- The order page already had the progress bar (paid to delivered), the courier's tracking number and the invoice download.

### 2026-12-22

- **Delivery price by weight (PROD-112):** above 3 kg every started kilogram adds ₹40 (`DELIVERY_PRICE_PER_EXTRA_KG`); an 11 kg parcel costs ₹469 instead of ₹149.
- **Content security policy enforced (PROD-103):** the shop now blocks scripts, frames and connections outside its list, after a live Razorpay test payment showed no reports.
- **After payment:** a signed-in customer goes straight to the order's page; a guest stays on the confirmation with the tracking code. The tracking page asks only guests for the email and tracking code.
- No migrations.

### 2026-12-21 (twelfth part)

- Owner decisions recorded: Django 6.1.4 for launch (PROD-045); delivery to all of India (PROD-057); staff add company members, no invitations (PROD-053); the image-scan exception for Debian packages without a fix is approved, reviewed monthly (PROD-107). No code changes.
- Docker Compose checked on a PC: migrations run once (PROD-086), the 3D-file check reads uploads from the shared volume and they survive a new API container (PROD-012), the staging overlay starts with production settings (PROD-096).

### 2026-12-21 (eleventh part)

- **Part refunds (PROD-029):** a part refund leaves the order *returned*; only a full refund marks it *refunded*.
- **Second person for large stock changes (PROD-104):** an adjustment of more than 10 units (`STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT`) needs someone other than its asker to approve it. Stock counts are exempt.
- **Price lists hidden (PROD-093):** price lists, tiers and tax mappings are off the admin menu while the checkout ignores them (`SHOW_UNCONNECTED_PRICE_SCREENS` shows them).
- **Personalised products paused (PROD-099):** no menu links; the page points to a custom print quote; new requests need `PERSONALISED_PRODUCTS_ENABLED`. Existing requests go on.
- No migrations.

### 2026-12-21 (tenth part)

- **Warranty claims and tickets (PROD-110):** the claim screen lists the support tickets about the claim as links. Migration `returns/0009` drops the unused number column `support_ticket_id`; it stops if any claim holds a value there.
- **Clean-up jobs (PROD-095):** guest carts and checkout sessions unchanged for 30 days, and handled payment webhooks older than 90 days, are deleted once a day. Periods can be changed with `RETENTION_GUEST_CART_DAYS`, `RETENTION_CHECKOUT_SESSION_DAYS` and `RETENTION_PAYMENT_EVENT_DAYS`. Photos and files wait for the data-protection review.
- **Docker Compose (PROD-086, PROD-096, PROD-012):** migrations run once in their own service; uploads live in volumes shared with the worker, read-only for the 3D-file checker; the staging overlay gives every service production settings from a git-ignored `.env.staging`; nginx takes uploads up to 110 MB. The image itself is unchanged apart from the upload folders, so the live Render API still updates its database on start. Not run yet: there is no Docker on the working PC.

### 2026-12-21 (ninth part)

- **Receive supplier goods (PROD-050):** *Supplier orders* → *Receive goods* records accepted and rejected units per product, raises stock at the order's godown and closes the order when everything has come. Only approved orders are received. No migrations, no new settings.

### 2026-12-21 (eighth part)

- **Bank refunds (PROD-114):** company orders paid by bank are refunded in the system. Finance pays back by bank, then records the bank reference on the cancelled order (*Record bank refund of a cancelled company order*) or on the return. The credit note is issued and the *refund due* difference closed. No migrations, no new settings.

### 2026-12-21 (seventh part)

- **Bulk invoices:** besides the ZIP, *Download the PDFs as one PDF* joins the selected invoices into one file to print in one go. New dependency: `pypdf` (pinned in `requirements.lock`). No migrations, no new settings.

### 2026-12-21 (sixth part)

- **Admin search:** every field that links to another record is a search box (253 of them). People who may edit a link can search it even without access to the linked screen. Lists and search results show *CODE - Name*.
- **Starter data as CSV:** `backend/data/import/` holds label templates (the 7 starters and 5 more), printing options and an example godown, to import in admin instead of running seed commands. Imports in admin now accept codes for links and `|` lists for many-to-many, and a row with a known code updates it instead of failing.
- **Bulk invoices:** select invoices, then *Download the PDFs as one ZIP*; print them from the folder. Logged in the audit log.
- **Scan barcode:** a new admin page shows a product's prices and stock per godown from a scanner, the camera or a SKU.
- **Seller portal:** the admin home shows the seller and bank status, stock per godown and orders to ship, each to the roles that use them.
- No migrations, no new settings.

### 2026-12-21 (fifth part)

- **Repository:** browser test results (`frontend/test-results/`) are no longer kept in git.

### 2026-12-21 (fourth part)

- **Seller form:** finance chooses *Registered for GST* (GSTIN required) or *Not registered* (PAN required, the GSTIN is cleared and no GST is charged). A GSTIN with a typo in its last character is refused, an empty PAN is filled in from the GSTIN, and switching shows a warning that only new orders change. Before deploying: if the live seller has neither a GSTIN nor a PAN, the next edit asks for one. No migrations.
- **Invoices:** every invoice of a company order has the company's GSTIN, also after an online payment or from the invoice list. Invoices issued before stay as they are. No migrations, no new settings.

### 2026-12-21 (third part)

- **Security:** the shop sends a content security policy in report-only mode: browsers report scripts, pictures or connections it would block, and block nothing. Watch the browser console on the live shop; any report is a gap in the list. No migrations, no new settings.

### 2026-12-21 (second part)

- **Sign-in:** cookies in production are `Lax` by default, no longer sent to other sites. Check sign-in on the live shop after the deploy; `SESSION_COOKIE_SAMESITE=None` and `CSRF_COOKIE_SAMESITE=None` bring back the old rule.
- **Support:** a mail with a ticket number from another address than the customer's becomes an internal note for staff.
- No migrations.

### 2026-12-21

- **Account:** customers can download their data and delete their account on `/account`.
- **Quotes:** staff start a review, send a price or reject a quote in Django admin.
- **Emails:** quote, workshop and support emails are saved and sent again for two days if the mail server fails.
- **Support:** tickets past their deadline are marked every 15 minutes, and support gets an email.
- **Django admin:** statuses of quotes, parcels, companies, requests, purchase orders and tickets can no longer be typed or imported; use the actions. Merging product tags needs the right to change tags.
- **Content:** pages with a future date appear by themselves.
- **Backup:** `restore.ps1` refuses a database that is not empty.
- **Company orders:** the order includes GST like its invoice, needs a phone number and takes stock. A prepaid one waits 7 days for payment; one on credit is never cancelled, can be shipped first, and finance records the bank payment in Django admin.
- **Payments:** webhooks are refused without `RAZORPAY_WEBHOOK_SECRET`; with live keys the start-up check is an error.
- **Flags:** three flags that were hidden are in Django admin, switched off.
- **Build:** images and CI install the fixed versions in `backend/requirements.lock`.
- Migration: `common.0007`, adds the three flags. No new settings. The background worker must run for emails, deadlines and planned pages.

### 2026-12-20

- **Delivery price:** follows the weight of the cart, also in the PIN code check on the product page. Products need a weight for this.
- **Coupons:** excluded categories and brands get no discount.
- **Custom prints:** an order ships only when all its prints passed the check.
- **Returns:** the period counts from the delivery, not from the last change of the order.

### 2026-12-17

- My Orders and every account page have a new layout; each order has its own page.
- Customers no longer see email addresses of staff.
- Documentation has a new structure with generated references and one launch blocker register.

### 2026-12-16

- **Shop:** new design system; all pages redesigned; 3D home page. Prices show "+ GST" and the price with GST.
- **Tax:** with an empty GSTIN, the shop sells without GST.
- **Files:** 3D files up to 10 MB; deleted after 30 days.
- **Returns:** eligible product types and warranty charge are settings.
- **Shipping:** delivery can be limited to PIN codes.
- **Email:** order emails are saved with the order and sent later if needed.
- **Stock:** upload of a recount; stock in blocked bins is not sold.
- **Content:** policy pages can be imported again.

### 2026-12-15

- Delhivery and Shiprocket rebuilt; a flag chooses the courier.
- Production checks mail, courier, scanner and storage at start.
- Request limits use the real visitor address. The confirmation email can be sent again.
- Large 3D files go straight to the API. Production blueprint for Render.

### 2026-12-13 and 2026-12-14

- Refunds cannot be sent twice; cancelling refunds at once; payment messages cannot be lost.
- Two-step login also for Django admin and Wagtail.
- Seller, sales channels, stock comparison, event log and accounting export.
- Private customer files with short-lived links. Security pass over all routes.

Older changes are in the git history and the [archive](../archive/2026-12-17/README.md).

# ruff: noqa: E501
"""The policy pages for 2027: E-Commerce Rules as amended, GST registration, DPDP Act.

``prepare_policies`` puts them into Wagtail as drafts. {{names}} are filled in by
cms.policy_values, so the GSTIN and the periods always follow the settings.
"""

from __future__ import annotations

UPDATED = "<p>Valid from 1 January 2027.</p>"

POLICY_TEXTS: dict[str, tuple[str, str]] = {
    "terms": (
        "Terms and Conditions",
        UPDATED
        + """
<h2>1. Who we are</h2>
<p>This shop is run by {{legal_name}}, trading as {{company_name}}, {{company_address}}. You can reach us at {{company_email}} or {{company_phone}}. These terms apply when you use this site or order from us, together with our Shipping, Returns and Refunds, Warranty and Privacy policies.</p>
<h2>2. Your account</h2>
<p>You must be 18 or older to order. If you are younger, ask a parent or guardian to order for you. Give us correct contact and delivery details, keep your password private, and tell us if someone else uses your account.</p>
<h2>3. Orders</h2>
<p>An order is accepted when we confirm it. We may limit quantities or decline an order, for example when an item is out of stock, a price was clearly wrong or we suspect fraud. We then tell you and refund what you paid for it.</p>
<h2>4. Products</h2>
<p>We describe our products as accurately as we can. Colours can look different on your screen, and can vary slightly between batches of filament. If an item is not as described, our Returns and Refunds Policy applies. Our models and figurines are for decoration. They are not toys for children under 14.</p>
<h2>5. Prices and payment</h2>
<p>Prices are in Indian rupees. {{gst_statement}} You see the delivery charge and the total before you pay. Prices can change, but not for an order we have confirmed. Online payments are handled by Razorpay. We do not store your card details.</p>
<h2>6. Cancelling an order</h2>
<p>You can cancel an order until it is shipped. A paid order that is cancelled is refunded in full to the original payment method. We never charge a cancellation fee.</p>
<h2>7. Custom 3D printing</h2>
<p>You confirm that you have the right to have your file printed. A quote is valid until the date shown on it, and work starts after you accept it. Small differences in size, colour and surface are normal for 3D printing.</p>
<p>We may refuse a file that is unlawful, unsafe or infringes someone else's rights. We do not print:</p>
<ul>
<li>weapons, parts of weapons and realistic imitations</li>
<li>characters, logos and designs of others without their permission</li>
<li>copies of coins, seals, identity items, keys or card-reader parts</li>
<li>the State Emblem of India and other official marks</li>
<li>obscene or hateful items</li>
<li>medical, food-contact and safety-critical parts</li>
<li>toys for children under 14</li>
</ul>
<h2>8. Returns and warranty</h2>
<p>See our Returns and Refunds Policy and our Warranty Policy.</p>
<h2>9. Using this site</h2>
<p>Do not use this site to break the law, spread harmful software, get into other people's accounts or data, copy the site in bulk, or disturb how it works. We may close an account that does this.</p>
<h2>10. Reviews, files and our content</h2>
<p>What you post or upload stays yours. We may show your reviews and questions in the shop, and remove any that are false, abusive or unlawful. We use the files you upload only to quote, make and support your order. The texts, pictures and logo of this shop are ours, and you need our permission to use them.</p>
<h2>11. Changes to these terms</h2>
<p>If we change these terms, we post the new version on this page. The version shown when you place an order applies to that order.</p>
<h2>12. Law and disputes</h2>
<p>Indian law applies. The courts of Bengaluru have jurisdiction. If one part of these terms is not valid, the rest still applies. Your rights under Indian consumer law stay the same, also your right to complain where you live.</p>
<h2>13. Complaints</h2>
<p>Grievance officer: {{complaints_name}}, {{complaints_email}}, {{company_phone}}. You get a ticket number and a copy of your complaint. We confirm it within 48 hours and settle it within one month. You can also call the National Consumer Helpline on 1915 or write at consumerhelpline.gov.in.</p>
""",
    ),
    "privacy": (
        "Privacy Policy",
        UPDATED
        + """
<h2>1. Who is responsible</h2>
<p>{{legal_name}}, trading as {{company_name}}, {{company_address}}. Questions about your data: {{company_email}}.</p>
<h2>2. What we collect</h2>
<ul>
<li>Account details: name, email address, phone number and password (stored in protected form).</li>
<li>Order details: delivery and billing addresses, items, payments and invoices. Razorpay handles your card or UPI details; we do not store them.</li>
<li>Files you upload: 3D models, pictures and notes for custom work.</li>
<li>Messages you send to support, by email or on WhatsApp.</li>
<li>Technical data needed to run the shop safely, such as your IP address, browser type and sign-in cookies.</li>
</ul>
<h2>3. Why we use it</h2>
<p>To handle your orders, quotes, returns and support requests, to send messages about them, to keep the shop secure, and to meet tax and other legal duties. We ask for your consent where the law requires it, and you can withdraw it at any time.</p>
<h2>4. Who receives it</h2>
<p>We share only what each company needs: Razorpay (payments), our courier Delhivery (delivery), Hostinger (emails), Oracle Cloud (hosting), Cloudinary (shop pictures) and Sentry (error reports, set up to leave out customer details). Some of them may handle data outside India. We also give data to authorities when the law requires it. We do not sell your data or use it for advertising.</p>
<p>If you write to us on WhatsApp, WhatsApp (Meta) handles your number, messages and photos under its own privacy policy. We use them only to answer you. You can always use email instead.</p>
<h2>5. How long we keep it</h2>
<ul>
<li>Orders, invoices and payment records: 8 years after the end of the financial year. This covers the shorter periods that tax law sets.</li>
<li>Account data: until you delete your account or ask us to, unless the law requires us to keep it.</li>
<li>Uploaded 3D files: {{upload_retention_days}} days, or longer while an open quote or order needs them.</li>
<li>Pictures for personalised products, photos of returns and files you send to support: {{customer_file_retention_days}} days after the order or case ended.</li>
<li>Support messages: 2 years after the case ended.</li>
<li>Internet addresses in our security log: 1 year.</li>
<li>Carts of visitors without an account: 30 days.</li>
</ul>
<p>We keep data longer only while a dispute, audit or legal request needs it.</p>
<h2>6. Your rights</h2>
<p>You can download your data or delete your account on your account page. Orders and invoices stay as long as the law requires. To see, correct or delete other data, such as quotes and support messages, or to withdraw your consent, write to {{company_email}}. We answer within one month.</p>
<h2>7. Children</h2>
<p>Our shop is for people aged 18 or over. We do not knowingly collect data from children. If a child has given us data, write to {{company_email}} and we will delete it, unless the law requires us to keep it.</p>
<h2>8. Security</h2>
<p>We protect your data with encryption, limited access and backups. If a breach affects your data, we tell you and the authorities as the law requires.</p>
<h2>9. Cookies</h2>
<p>We use only the cookies needed for signing in, your cart and security. Your browser also remembers small choices, such as the light or dark theme and products you viewed. We do not use analytics or advertising cookies. You can block cookies in your browser, but signing in and the cart may then stop working.</p>
<h2>10. Complaints</h2>
<p>Grievance officer: {{complaints_name}}, {{complaints_email}}. You can also complain to the Data Protection Board of India.</p>
<h2>11. Changes to this policy</h2>
<p>If we change this policy, we post the new version on this page.</p>
""",
    ),
    "shipping": (
        "Shipping Policy",
        UPDATED
        + """
<h2>1. Where we deliver</h2>
<p>We deliver to addresses in India that our courier serves. Enter your PIN code at checkout to see if we can deliver to you.</p>
<h2>2. Dispatch</h2>
<p>We usually pack and send items in stock within 2 business days. Custom prints and personalised items take longer; the product page or quote shows the expected time.</p>
<h2>3. Delivery time</h2>
<p>Most orders arrive 5 to 10 days after you place them. The time depends on what you order and where you live. Checkout shows the date for your PIN code. If your order arrives later than that date, you may return it for a full refund, unless events outside our control caused the delay.</p>
<h2>4. Charges</h2>
<p>The shipping charge depends on the weight of your order and your PIN code. You see it at checkout before you pay. {{gst_delivery_statement}} If delivery is free for your order, checkout shows it before you pay.</p>
<h2>5. Tracking</h2>
<p>We email you when your order ships, with the tracking number. You can also see it under your order in your account, or on our Track Order page.</p>
<h2>6. Damaged or incomplete parcels</h2>
<p>Please send us photos within 48 hours of delivery, if possible before you open the seal. This helps us settle your claim quickly. You do not lose your rights if you report later or have no photos.</p>
<h2>7. Lost parcels</h2>
<p>We are responsible for your parcel until it is delivered to you. If it is lost, we send a replacement or refund you in full, including the delivery charge.</p>
<h2>8. Contact us</h2>
<p>{{company_name}}, run by {{legal_name}}. Email {{company_email}} or call {{company_phone}}. Hours: {{support_hours}}.</p>
""",
    ),
    "returns": (
        "Returns and Refunds Policy",
        UPDATED
        + """
<h2>1. Faulty, wrong or late goods</h2>
<p>You may return goods that are defective, damaged, wrong or not as described, or that arrive after the delivery date we gave you, unless events outside our control caused the delay. This also applies to opened filament, custom prints and personalised items.</p>
<p>We pay for the return and refund you in full, including the delivery charge, or send a replacement if you prefer. Please tell us within {{return_window_days}} days of delivery. If a fault shows only later, tell us as soon as you find it.</p>
<p>Please send us photos within 48 hours of delivery, if possible before you open the seal: WhatsApp {{company_phone}} or email {{company_email}}. This helps us settle your claim quickly. You do not lose your rights if you report later or have no photos.</p>
<h2>2. If you change your mind</h2>
<p>You can ask for a return within {{return_window_days}} days of delivery. The item must be unused, in the condition you received it, and in its original packaging. Filament can be returned only while its seal is unopened. Custom prints and personalised items cannot be returned for this reason.</p>
<p>You pay for the return, and we do not refund the delivery charge you paid. If we arrange the pickup, we take the courier's actual cost off your refund and tell you the amount before you agree.</p>
<h2>3. How to return an item</h2>
<p>Open the order in your account and choose the item and the reason, or email {{company_email}} with your order number. Wait for our answer before you send anything, so that we can tell you how to send it. Return address: {{company_name}}, {{company_address}}.</p>
<h2>4. Refunds</h2>
<p>We check the item when it arrives and tell you if the refund is approved. An approved refund goes to your original payment method, usually within 5 to 7 business days. If it has not arrived by then, ask your bank or card company first, then email {{company_email}}.</p>
<h2>5. Cancelled orders</h2>
<p>You can cancel an order until it is shipped. We then refund it in full.</p>
<h2>6. Your rights</h2>
<p>Your rights under Indian consumer law stay the same.</p>
""",
    ),
    "warranty": (
        "Warranty Policy",
        UPDATED
        + """
<h2>1. What is covered</h2>
<p>Faults in material or workmanship that appear during the warranty period shown on the product page.</p>
<p>Filament has no warranty period. If it is defective, damaged or wrong, our Returns and Refunds Policy applies.</p>
<h2>2. What is not covered</h2>
<p>Normal wear, wrong use, changes or repairs by others, and accidents.</p>
<h2>3. How to make a claim</h2>
<p>Contact us at {{company_email}} with your order number, a short description and photos or a video.</p>
<h2>4. What we do</h2>
<p>We repair or replace the item, or refund it if neither is possible. {{warranty_shipping}}</p>
<p>Your rights under Indian consumer law stay the same.</p>
""",
    ),
    "fair-shopping": (
        "Fair Shopping Declaration",
        """
<h2>Self-audit for dark patterns</h2>
<p>{{company_name}}, run by {{legal_name}}, has checked this shop against the Guidelines for Prevention and Regulation of Dark Patterns, 2023, as rule 4(15) of the Consumer Protection (E-Commerce) Rules, 2020 requires each year.</p>
<p>We declare that this shop is free of dark patterns: no false urgency, no items added to your cart, no shaming, no forced action or hidden subscription, no hidden charges, and no disguised advertising.</p>
<p>Date of the audit: [date]. Checked and signed by: [name and position].</p>
<h2>Help for consumers</h2>
<p>We work with the National Consumer Helpline: call 1915 or visit consumerhelpline.gov.in. Partner since: [date].</p>
""",
    ),
}

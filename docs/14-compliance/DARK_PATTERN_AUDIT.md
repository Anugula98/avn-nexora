# Self-audit for dark patterns

Checked against the 13 practices in Annexure 1 of the Guidelines for Prevention and Regulation of Dark Patterns, 2023. Rule 4(15) of the Consumer Protection (E-Commerce) Rules, 2020 asks for it once a year from 1 January 2027.

State of the code: 2026-12-30. This is the evidence, not the declaration. The owner checks it on the live shop, signs it, and publishes the *Fair Shopping Declaration* with date and name.

| Practice | Found | Evidence |
|---|---|---|
| False urgency | No | *Only N left in stock* is the counted stock (`low_stock_count`). There is no countdown and no "others are looking at this" |
| Basket sneaking | No | Only the customer's click adds to the cart. The popup after adding suggests products and adds nothing |
| Confirm shaming | No | Buttons to leave a step are plain: *Continue shopping*, *Remove* |
| Forced action | No | Orders work without an account. They need the terms and the age, nothing else |
| Subscription trap | No | The shop sells no subscriptions. Accounts can be deleted under *Privacy* |
| Interface interference | No | No box is ticked beforehand. *Save this address* is, until the version with `prepare_launch` is live |
| Bait and switch | No | The product and the price in the cart are those of the order. A change needs the customer's yes |
| Drip pricing | No | Prices include GST. Delivery is named on the product page and shown before paying |
| Disguised advertisement | No | The shop shows no advertising by others |
| Nagging | No | At most one cart reminder in 30 days, with a link to unsubscribe |
| Trick wording | No | The boxes to tick say in one sentence what the customer agrees to |
| SaaS billing | No | The shop sells no software subscription |
| Rogue malware | No | No downloads or pop-ups that imitate a warning |

**Ask the lawyer:** reminders about a cart go to customers with a confirmed email until they unsubscribe. Is that enough consent under the DPDP Act, or must they agree first?

## Before signing

Home, a product page and the cart were seen on avnnexora.com on 2026-12-30. Ordering was paused, so look at the rest in the [final test](../11-devops/FINAL_TEST_AND_LAUNCH.md):

- [ ] Delivery, review and payment steps of the checkout, as a guest and signed in
- [ ] The form for a new account
- [ ] A cart reminder and a review request as they arrive, with the unsubscribe link

Then fill in the date and who checked it in the *Fair Shopping Declaration*, and publish it. Delete the line about the National Consumer Helpline until the partnership is confirmed. The footer shows the link by itself once the page is published.

## To keep it true

- Publish critical reviews too. Reject a review only when it is false, abusive or unlawful.
- Name a product group *Best sellers* only when the sales figures show it.

**Repeat** each year, and after a change to the checkout, the cart, the prices or the emails.

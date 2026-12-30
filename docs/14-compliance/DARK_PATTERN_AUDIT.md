# Dark pattern audit

Yearly check of the shop for the 13 practices in the Guidelines for Prevention and Regulation of Dark Patterns, 2023. The E-Commerce Rules as amended in 2026, rule 4(15), ask for it from 1 January 2027, with a certificate shown prominently in the shop. **This is not legal advice, and the owner has not signed it yet.**

## Audit of 2026-12-30

Done by Claude in the code (`d7389a2`) and on avnnexora.com, for the owner to check and sign.

| Practice | Result | What was seen |
| --- | --- | --- |
| False urgency | None found | No countdown, no number of pieces left, no "others are looking" |
| Basket sneaking | None found | Only the customer adds products. No donation, insurance or other extra |
| Confirm shaming | None found | Neutral buttons: *Keep the order*, *Yes, cancel it* |
| Forced action | None found | Guests can order without an account; nothing asks for an app or a newsletter |
| Subscription trap | Does not apply | The shop sells no subscription |
| Interface interference | **Fixed** | *Save this address to my account* was ticked in advance. The box for age and terms was never ticked in advance |
| Bait and switch | None found | Sold-out products say so; drawn pictures are marked as illustrations |
| Drip pricing | None found | The product page says *Delivery from*, the cart gives an amount for the weight, the total stands before payment. No other fees |
| Disguised advertisement | None found | No adverts or paid places. Reviews come only from customers who received the product |
| Nagging | None found | One cart reminder in 30 days at most and one review request per order, each with an unsubscribe link |
| Trick question | None found | Plain questions with one meaning |
| SaaS billing | Does not apply | The shop sells no software |
| Rogue malware | None found | No downloads apart from invoices and own data; error alerts and a virus scanner run on the server |

## Still to see before signing

Ordering was paused, so these were read in the code only. Look at them in the [final test](../11-devops/FINAL_TEST_AND_LAUNCH.md):

- [ ] Delivery, review and payment steps of the checkout, as a guest and signed in
- [ ] The form for a new account
- [ ] A cart reminder and a review request as they arrive, with the unsubscribe link

## Rules to keep it true

- Publish critical reviews too. Reject a review only when it is false, abusive or unlawful.
- No countdowns, "only a few left" or crossed-out prices that are not true.
- A new tick box starts empty, unless the law or safety needs it.
- Name a product group *Best sellers* only when the sales figures show it.

## Signing

1. Finish the open points above.
2. In the page editor, open *Fair Shopping Declaration*. Fill in the date and who checked it. Delete the line about the National Consumer Helpline partnership until it is confirmed.
3. Publish it. The footer then shows the link by itself.
4. Repeat the audit each year and after large changes of the checkout, and add a section here.

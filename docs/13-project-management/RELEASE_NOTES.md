# Release notes

What changed, newest first. Nothing has been released to production yet; the entries describe the state of the code.

**For each production release** write: date, commit, what customers notice, what staff notice, migrations, settings to change.

## Not yet released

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

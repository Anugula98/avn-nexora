# Storefront security review

The storefront API selects public live Wagtail pages. Disabled sections and unavailable catalog selections are omitted. CMS links allow storefront-relative paths and HTTPS URLs. Existing session, CSRF, RBAC and private upload checks remain in the request path.

Checkout confirmation scopes its session to the active cart. It records a payment before sending the reference and key to the browser. Razorpay callbacks check their signature, order, amount, currency and captured status on the server. Webhook processing, late capture, and reconciliation still require staging verification. [Razorpay payment verification guidance](https://razorpay.com/blog/strong-customer-authentication-payments-india/)

The tracking UI sends guest credentials in a POST body. Protected personalisation references use private storage and recheck user permission on local downloads. Review configured Cloudinary storage, CORS, secure cookies, CSP, provider credentials and logging before production launch.

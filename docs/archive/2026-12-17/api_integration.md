> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Storefront API changes

| Route | Contract |
| --- | --- |
| `GET /api/v2/cms/storefront/` | Live Wagtail home content, announcement, header/footer links and sections |
| `GET /api/v2/cms/landing/<slug>/` | Live Wagtail editorial landing page |
| `GET /api/v2/cms/blog/` and `/blog/<slug>/` | Published Wagtail articles |
| `GET /api/v1/catalog/products/` | Paged catalog with active variant, brand, category, product attribute and sort parameters |
| `GET /api/v1/cart/badges/` | Private cart and wishlist counts without creating a guest cart |
| `POST /api/v1/checkout/sessions/<token>/confirm/` | Persisted order and payment reference. Razorpay supplies a public checkout key when configured |
| `POST /api/v1/payments/verify/` | Server signature and Razorpay capture verification |
| `POST /api/v1/orders/<number>/tracking/` | Order and shipment lookup. Guest credentials can travel in the request body |
| `GET /api/v1/printing/personalised/assets/<id>/download/` | Authorised local personalisation asset download |

Existing client routes use the session and CSRF wrapper. GET order tracking still supports legacy callers. See the [existing API documentation](../../07-api/API_CATALOG.md) for the underlying commerce and staff endpoints.

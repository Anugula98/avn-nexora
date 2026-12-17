> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# AVN Nexora storefront audit

Reviewed the repository and local toolchain on 6 December 2026. The attachment copies specify the same storefront programme. Existing features in this inventory are identified from code. Test and browser outcomes belong in the implementation tracker.

## Findings

| Severity | Finding | Evidence and acceptance check |
| --- | --- | --- |
| Critical | Production payment completion needs validation before launch. Checkout confirms an order and displays a provider order ID. The customer page has no hosted payment handoff. | `frontend/src/app/checkout/page.tsx`, `backend/checkout/views.py`, `backend/payments/views.py`. Verify successful, canceled and repeated sandbox payment attempts. |
| High | Wagtail is installed and exposes a public pages API. The React homepage still contains account-led copy, and global navigation is hardcoded. The previous Django CMS also serves editorial and legal content. | `backend/editorial`, `backend/cms`, `frontend/src/app/page.tsx`, `frontend/src/components/layout`. Publish and revise a storefront homepage, then check anonymous delivery and draft isolation. |
| High | Mobile users lose the primary navigation at the desktop breakpoint. Some links also contain nested buttons. | `Header.tsx`, cart and account routes. Verify keyboard access and responsive navigation. |
| High | Product discovery has three overlapping entry points. Search filters are held in client state, the shop drops pagination controls, and separate variant filters can match different variants of the same product. | `/shop`, `/search`, `/categories/[slug]`, `catalog/services.py`. Check reload, back navigation and matching variants. |
| High | Production uploads and storage need end-to-end validation with configured credentials and workers. | The existing printing app supports signed private downloads, format and size validation, upload sessions and STEP manual review. Test customer ownership, expired links and upload-to-quote completion on staging. |
| Medium | Listing cards and product details expose basic stock, price, swatches and technical specifications. Some requested fields lack a source in the public model or API. | `catalog/models.py`, serializers and React catalog components. Populate only verified product media, specifications, discounts, ratings and availability. |
| Medium | Product uploads have Cloudinary transformations. Editorial image delivery and frontend responsive source selection are inconsistent. | `catalog/services.py`, `common/cloudinary_storage.py`, editorial page models and product cards. Check primary and responsive image results in staging. |
| Medium | Theme tokens use an older palette. Keyboard focus, landmark navigation, loading and error feedback vary across routes. | `globals.css`, UI primitives and forms. Check both themes, reduced motion and narrow screens. |
| Medium | Render instructions cover public and internal API URLs, but the checkout and CMS journeys need a deployed smoke test. | `docs/DEPLOYMENT.md` (the old Render guide is in `docs/archive/2026-12-11/`), Next standalone Dockerfile, Django settings and Nginx proxy routes. Confirm allowed hosts, cookie behavior, media delivery and migrations. |
| Low | Existing documents describe prior delivery phases. Modernisation evidence needs a dedicated index and status for each requested stage. | Existing docs are retained as historical references. |

## Application inventory

| Area | Existing building blocks |
| --- | --- |
| Platform | `config`, `common`, `audit` and `integrations` define middleware, deployment settings, health, audit recording, storage and provider adapters. |
| Editorial | `editorial` defines Wagtail home, landing and blog pages with API v2. `cms` defines banners, menus, policy review, redirects and sitemap data. |
| Discovery | `catalog` and `inventory` supply products, brands, categories, variants, stock, specifications, media, suggestions and comparisons. React exposes shop, search, category, product and compare routes. |
| Commerce | `cart`, `promotions`, `checkout`, `orders`, `payments`, `shipping`, `invoices`, `returns` and `notifications` cover transaction services. Cart, wishlist, checkout and orders have React screens. |
| Accounts | `accounts` supports session authentication, email verification, password reset, customer addresses, RBAC and TOTP. React has corresponding account and authentication screens. |
| Manufacturing | `printing`, `pricing`, `quotations` and `manufacturing` cover validated uploads, configuration, estimates, manual quotes and production. React has custom print, personalisation, customer quotes and staff screens. |
| Enterprise and support | `b2b` and `support` cover organisation purchasing, enquiries and support tickets. React exposes B2B and support entry points. |

## Reference review

- Category hierarchy and clear hardware versus education paths. [WOL3D](https://wol3d.com/) and [Prusa](https://www.prusa3d.com/)
- Visible material, finish, colour and pack selection. [AlmightyFila](https://almightyfila.com/) and [Bambu Lab material guide](https://cdn1.bambulab.com/filament/filament-guide/250123/filament-guide-en.pdf)
- Direct routes into custom printing from commercial browsing. [3D Galaxy collections](https://3dgalaxy.co.in/collections/all) and [3Ding](https://3ding.in/)
- Persistent search, comparison and order tracking entry points. [Robu](https://robu.in/)

The design uses the requested brand palette with a product-first hierarchy, accessible disclosures and real catalog data. Browser and provider verification remain tracked separately from code inventory.

> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Storefront architecture

The existing Next.js App Router serves storefront HTML using the Django REST API. Session-aware transaction actions remain client-side and send credentials and CSRF tokens using the existing wrapper. The Wagtail site provides the published storefront as a structured document. The layout and homepage share the server fetch and the fixture command creates content in Wagtail for editing.

Shop, search and category routes reuse the same listing component and URL parameter contract. Product cards and details share the catalog DTO. Quick view loads product interactivity after the dialog opens. Prices, inventory, delivery, quotations and paid status remain backend-owned.

Django selects the storefront relative to the resolved Wagtail site. Drafts are served through Wagtail's staff preview. Catalog products are referenced by slug in CMS content, then resolved from live catalog rows in a batch. Legacy legal URLs retain their established CMS workflow.

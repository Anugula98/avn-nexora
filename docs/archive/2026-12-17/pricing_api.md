> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Pricing REST APIs

- `GET /api/v1/pricing/currencies/` & `GET /api/v1/pricing/customer-groups/`
- `GET /api/v1/pricing/resolve/?sku=<sku>&quantity=<n>&customer_group=<code>&buyer_state=<state>`
- `POST /api/v1/pricing/estimate/` (Custom 3D print quote estimator)
- RBAC Admin (`accounts.manage_product`):
  - `GET/POST /api/v1/admin/pricing/price-lists/`
  - `GET/POST /api/v1/admin/pricing/price-list-items/`
  - `GET/POST /api/v1/admin/pricing/quantity-tiers/`
  - `GET/POST /api/v1/admin/pricing/cost-prices/` (confidential)
  - `GET /api/v1/admin/pricing/history/`
  - `GET/POST /api/v1/admin/pricing/rules/`
  - `GET/POST /api/v1/admin/pricing/exchange-rates/`
  - `GET /api/v1/admin/pricing/margins/?sku=<sku>` (profitability & low/negative margin report)

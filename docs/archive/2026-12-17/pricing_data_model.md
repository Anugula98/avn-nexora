> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Pricing Data Model

| Django Model | Database Table | Purpose |
|---|---|---|
| `Currency` | `currencies` | Supported currencies (`INR` default) |
| `CustomerPriceGroup` | `customer_price_groups` | `retail`, `wholesale`, `dealer`, `distributor`, `corporate`, `educational`, `vip` |
| `PriceList` | `price_lists` | Effective-dated price lists with tax inclusive/exclusive flags |
| `PriceListItem` | `price_list_items` | SKU prices, MRP, and `minimum_selling_price` guardrails |
| `QuantityPriceTier` | `quantity_price_tiers` | Non-overlapping quantity breaks (`discount_percentage` or `fixed_unit_price`) |
| `CostPrice` | `cost_prices` | Confidential procurement/manufacturing/packaging/shipping costs |
| `PriceHistory` | `price_history` | Immutable audit trail of all price and MRP changes |
| `PricingRule` | `pricing_rules` | Declarative JSON pricing rules with priority and stacking control |
| `CurrencyExchangeRate` | `currency_exchange_rates` | FX conversion rates (disabled by default) |

# Pricing Admin Guide

All 9 Pricing Master models + `PricingConfigVersion` are registered in Django Unfold Admin under **Pricing Master**:
- `PriceHistoryAdmin` is strictly read-only to protect financial audit integrity.
- `PriceListItemAdmin` includes inline `QuantityPriceTierInline` and records `PriceHistory` on save.
- `CostPriceAdmin` is restricted to authorized staff with `pricing` permissions.

> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Pricing Resolution Engine

`pricing.master_services.resolve_sku_price` resolves deterministic pricing in this order:
1. Approved customer-specific `b2b.OrganisationPriceListItem`
2. Eligible `CustomerPriceGroup` price list (B2B approval enforced when `requires_approval=True`)
3. Default `PriceList` (`retail-inr`)
4. Legacy `ProductVariant.effective_price_inr` fallback

After base price selection, eligible `QuantityPriceTier` and `PricingRule` discounts are applied with `minimum_selling_price` guardrails, then passed into `tax.services.calculate_gst_breakdown`.

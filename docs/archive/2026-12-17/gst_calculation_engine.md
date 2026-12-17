> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# GST Calculation Engine

- Uses Python `Decimal` with `ROUND_HALF_UP` to `0.01` INR.
- Supports GST-inclusive (`taxable = gross * 100 / (100 + rate)`) and GST-exclusive calculations.
- Resolves intra-state **CGST + SGST**, Union Territory **CGST + UTGST**, inter-state **IGST**, and **Cess**.
- Resolution hierarchy: Verified SKU `VariantTaxMapping` -> Verified `ProductTaxMapping` -> Explicit legacy `ProductVariant` fallback -> Unresolved.

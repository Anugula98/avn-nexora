> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# GST Tax Data Model

| Django Model | Database Table | Purpose |
|---|---|---|
| `TaxCategory` | `tax_categories` | Tax treatments (`taxable`, `nil_rated`, `exempt`, `zero_rated`, `non_gst`) |
| `TaxRate` | `tax_rates` | Effective-dated GST slabs (`gst_rate`, `cgst_rate`, `sgst_rate`, `utgst_rate`, `igst_rate`, `cess_rate`) |
| `HSNCode` | `hsn_codes` | Physical goods HSN strings (4/6/8 digits) |
| `SACCode` | `sac_codes` | Service SAC strings (`99xxxx`) |
| `ProductTaxMapping` | `product_tax_mappings` | Product-level tax classification & inclusive/exclusive flag |
| `VariantTaxMapping` | `variant_tax_mappings` | SKU-level tax overrides |
| `TaxJurisdiction` | `tax_jurisdictions` | 36 seeded Indian States & Union Territories (including UTGST flags) |
| `TaxRule` | `tax_rules` | Declarative JSON tax rules with effective dates |

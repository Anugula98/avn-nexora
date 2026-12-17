# Pricing

`pricing` · Partially implemented: price lists and rules answer the price API, but checkout does not use them

## Business purpose

Print price settings, price lists, quantity prices, costs and margins.

## Design

Two separate parts. Print prices come from a numbered `PricingConfigVersion`; a change creates a new version. Catalogue price lists, quantity tiers and rules answer the price API.

## Features

- Print estimates from weight, time, material, finish, waste and markup
- Price lists
- Quantity prices
- Cost prices
- Margins
- Price history

## Rules

- Amounts are rounded to the paisa, half up ([BR-R06](../../01-business/BUSINESS_RULES.md)).
- A quote keeps the price version it was made with.
- Prices exclude GST ([BR-R05](../../01-business/BUSINESS_RULES.md)).

### How the price master finds a price

1. Agreed price of the company
2. Price list of the customer group
3. Standard price list `retail-inr`
4. Price stored on the variant

Then quantity tiers and price rules apply, never below the lowest selling price. The checkout does **not** use this today; see the limitations below.

## Screens

Django admin: print price versions, price lists, items, tiers, cost prices, rules, history and exchange rates.

## Permissions

`accounts.manage_product` for price lists, costs and rules; `accounts.manage_quotation` for print price versions.

## Processes

[PROC-014](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None.

## Testing

The estimate formula, price choice, tiers, rules and imports.

## Known limitations

- Checkout uses the price on the variant, not price lists, tiers or rules ([PROD-093](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-093)).
- Exchange rates are stored but not used; the shop sells in INR.

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-017 | [`pricing.PricingConfigVersion`](../../06-database/tables/pricing.md#db-017--pricingpricingconfigversion) | A version of the custom print price settings |
| DB-125 | [`pricing.MaterialRate`](../../06-database/tables/pricing.md#db-125--pricingmaterialrate) | Material density and price per gram in a version |
| DB-126 | [`pricing.FinishRate`](../../06-database/tables/pricing.md#db-126--pricingfinishrate) | Finishing charge in a version |
| DB-127 | [`pricing.QuantityBreak`](../../06-database/tables/pricing.md#db-127--pricingquantitybreak) | Quantity discount in a version |
| DB-128 | [`pricing.Currency`](../../06-database/tables/pricing.md#db-128--pricingcurrency) | Currencies; the shop sells in INR |
| DB-131 | [`pricing.CustomerPriceGroup`](../../06-database/tables/pricing.md#db-131--pricingcustomerpricegroup) | Customer groups with their own prices |
| DB-129 | [`pricing.PriceList`](../../06-database/tables/pricing.md#db-129--pricingpricelist) | Price lists with dates and priority |
| DB-055 | [`pricing.PriceListItem`](../../06-database/tables/pricing.md#db-055--pricingpricelistitem) | A variant's price in a price list |
| DB-132 | [`pricing.QuantityPriceTier`](../../06-database/tables/pricing.md#db-132--pricingquantitypricetier) | Quantity prices of a price list item |
| DB-056 | [`pricing.CostPrice`](../../06-database/tables/pricing.md#db-056--pricingcostprice) | What a variant costs us |
| DB-018 | [`pricing.PriceHistory`](../../06-database/tables/pricing.md#db-018--pricingpricehistory) | Every price change |
| DB-133 | [`pricing.PricingRule`](../../06-database/tables/pricing.md#db-133--pricingpricingrule) | Conditional price rules |
| DB-130 | [`pricing.CurrencyExchangeRate`](../../06-database/tables/pricing.md#db-130--pricingcurrencyexchangerate) | Exchange rates; no price calculation reads them yet |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `round_inr` | `pricing/calculator.py` | Round an INR Decimal value to 2 decimal places using ROUND_HALF_UP (paisa). |
| `round_metric` | `pricing/calculator.py` | Round an intermediate weight/time Decimal value to 4 decimal places. |
| `estimate_rough_weight_and_time` | `pricing/calculator.py` | Estimate rough filament grams and print hours from volume, density, and infill. |
| `calculate_print_price` | `pricing/calculator.py` | Compute itemized custom-print pricing using Decimal and ROUND_HALF_UP paisa rounding. |
| `import_pricing_csv_row` | `pricing/master_csv.py` | — |
| `import_pricing_csv_text` | `pricing/master_csv.py` | — |
| `export_pricing_csv_text` | `pricing/master_csv.py` | — |
| `round_paisa` | `pricing/master_services.py` | — |
| `get_pricing_cache_version` | `pricing/master_services.py` | — |
| `invalidate_pricing_cache` | `pricing/master_services.py` | — |
| `resolve_sku_price` | `pricing/master_services.py` | Deterministic SKU price resolution with B2B gating, tiers, rules, and GST breakdown. |
| `calculate_sku_margin` | `pricing/master_services.py` | Admin-only margin & contribution calculator (never expose to storefront users). |
| `update_price_list_item_with_history` | `pricing/master_services.py` | Create or update a PriceListItem and record immutable PriceHistory + AuditLog. |
| `generate_pricing_profitability_report` | `pricing/master_services.py` | Generate SKU profitability, low/negative margin, and missing price/cost summary. |
| `validate_currency_default` | `pricing/master_services.py` | — |
| `get_pricing_version` | `pricing/services.py` | — |
| `create_new_pricing_version` | `pricing/services.py` | Create a new immutable PricingConfigVersion and mark prior versions inactive. |
| `estimate_price` | `pricing/services.py` | Estimate rough weight/time and itemized price under a versioned PricingConfigVersion. |
| `estimate_for_configuration` | `pricing/services.py` | Compute a rough price estimate for a saved ModelConfiguration. |
| `get_actual_cost_rates` | `pricing/services.py` | Return active rate_per_gram, machine_rate_per_hour, and labour_per_unit. |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-228](../../07-api/api-modules/pricing.md#api-228--get-apiv1adminpricingcost-prices) | GET `/api/v1/admin/pricing/cost-prices/` | Staff: `accounts.manage_product` |
| [API-229](../../07-api/api-modules/pricing.md#api-229--post-apiv1adminpricingcost-prices) | POST `/api/v1/admin/pricing/cost-prices/` | Staff: `accounts.manage_product` |
| [API-230](../../07-api/api-modules/pricing.md#api-230--get-apiv1adminpricingexchange-rates) | GET `/api/v1/admin/pricing/exchange-rates/` | Staff: `accounts.manage_product` · behind flag `fx_exchange_rates_api` |
| [API-231](../../07-api/api-modules/pricing.md#api-231--post-apiv1adminpricingexchange-rates) | POST `/api/v1/admin/pricing/exchange-rates/` | Staff: `accounts.manage_product` · behind flag `fx_exchange_rates_api` |
| [API-232](../../07-api/api-modules/pricing.md#api-232--get-apiv1adminpricinghistory) | GET `/api/v1/admin/pricing/history/` | Staff: `accounts.manage_product` |
| [API-233](../../07-api/api-modules/pricing.md#api-233--get-apiv1adminpricingmargins) | GET `/api/v1/admin/pricing/margins/` | Staff: `accounts.manage_product` |
| [API-234](../../07-api/api-modules/pricing.md#api-234--get-apiv1adminpricingprice-list-items) | GET `/api/v1/admin/pricing/price-list-items/` | Staff: `accounts.manage_product` |
| [API-235](../../07-api/api-modules/pricing.md#api-235--post-apiv1adminpricingprice-list-items) | POST `/api/v1/admin/pricing/price-list-items/` | Staff: `accounts.manage_product` |
| [API-236](../../07-api/api-modules/pricing.md#api-236--get-apiv1adminpricingprice-lists) | GET `/api/v1/admin/pricing/price-lists/` | Staff: `accounts.manage_product` |
| [API-237](../../07-api/api-modules/pricing.md#api-237--post-apiv1adminpricingprice-lists) | POST `/api/v1/admin/pricing/price-lists/` | Staff: `accounts.manage_product` |
| [API-238](../../07-api/api-modules/pricing.md#api-238--get-apiv1adminpricingquantity-tiers) | GET `/api/v1/admin/pricing/quantity-tiers/` | Staff: `accounts.manage_product` |
| [API-239](../../07-api/api-modules/pricing.md#api-239--post-apiv1adminpricingquantity-tiers) | POST `/api/v1/admin/pricing/quantity-tiers/` | Staff: `accounts.manage_product` |
| [API-240](../../07-api/api-modules/pricing.md#api-240--get-apiv1adminpricingrules) | GET `/api/v1/admin/pricing/rules/` | Staff: `accounts.manage_product` |
| [API-241](../../07-api/api-modules/pricing.md#api-241--post-apiv1adminpricingrules) | POST `/api/v1/admin/pricing/rules/` | Staff: `accounts.manage_product` |
| [API-242](../../07-api/api-modules/pricing.md#api-242--get-apiv1pricingadminversions) | GET `/api/v1/pricing/admin/versions/` | Staff: `accounts.manage_quotation` |
| [API-243](../../07-api/api-modules/pricing.md#api-243--post-apiv1pricingadminversions) | POST `/api/v1/pricing/admin/versions/` | Staff: `accounts.manage_quotation` |
| [API-244](../../07-api/api-modules/pricing.md#api-244--get-apiv1pricingcurrencies) | GET `/api/v1/pricing/currencies/` | Public |
| [API-245](../../07-api/api-modules/pricing.md#api-245--get-apiv1pricingcustomer-groups) | GET `/api/v1/pricing/customer-groups/` | Public |
| [API-246](../../07-api/api-modules/pricing.md#api-246--post-apiv1pricingestimate) | POST `/api/v1/pricing/estimate/` | Public |
| [API-247](../../07-api/api-modules/pricing.md#api-247--get-apiv1pricingresolve) | GET `/api/v1/pricing/resolve/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| pricing config versions | — |
| Currencies | — |
| customer price groups | — |
| price lists | — |
| price list items | — |
| quantity price tiers | — |
| cost prices | — |
| price historys | — |
| pricing rules | — |
| currency exchange rates | — |

### Commands

`python manage.py import_pricing_csv`.

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [b2b](b2b.md), [catalog](catalog.md), [checkout](checkout.md), [common](common.md), [printing](printing.md), [tax](tax.md)
- **Used by:** [common](common.md), [manufacturing](manufacturing.md), [quotations](quotations.md)
- **Tests** in `backend/pricing/tests/`: `test_pricing_engine.py`, `test_pricing_master.py`

<!-- generated:end -->

> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Pricing CSV Import & Export Guide

Use `python backend/manage.py import_pricing_csv`:
1. `currencies` (`data/templates/price/currencies.csv`)
2. `customer_price_groups` (`data/templates/price/customer_price_groups.csv`)
3. `price_lists` (`data/templates/price/price_lists.csv`)
4. `price_list_items` (`data/templates/price/price_list_items.csv`)
5. `quantity_price_tiers` (`data/templates/price/quantity_price_tiers.csv`)
6. `cost_prices` (`data/templates/price/cost_prices.csv`)
7. `pricing_rules` (`data/templates/price/pricing_rules.csv`)
8. `currency_exchange_rates` (`data/templates/price/currency_exchange_rates.csv`)

Supports `--dry-run` (rolled-back validation) and `--export`. `price_list_items` imports automatically log immutable `PriceHistory` and `AuditLog` entries.

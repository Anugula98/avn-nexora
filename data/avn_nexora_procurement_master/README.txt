AVN NEXORA — PROCUREMENT MASTER STARTER PACK

Source: avn_nexora_product_master_final.csv supplied in this conversation.
Validated source: 165 SKU rows, 88 distinct products.

Files:
1. suppliers.csv — blank supplier master import template.
2. supplier_products.csv — one draft mapping row per source SKU (165 rows).
3. reorder_rules.csv — draft reorder-rule rows for 132 stock-eligible physical SKUs.
4. procurement_sku_worklist.csv — review sheet with product names, types, SKUs and stock eligibility.

Important controls:
- Supplier identities, GSTINs, contacts, procurement prices, supplier SKUs, MOQ and lead times were not present in the product master. They are intentionally blank.
- Supplier-product rows are inactive and not preferred until verified.
- Reorder values are blank; rules are inactive and auto replenishment is disabled.
- Reorder rows use warehouse code AVN-WH-001 as the previously selected warehouse placeholder; confirm it matches your actual warehouse master before import.
- 132 stock-eligible rows exclude 8 multipack/bundle SKUs, 17 made-to-order printed products and 8 services.
- Do not activate purchase automation until supplier terms, stock thresholds and warehouse mapping are confirmed.
- This pack prepares CSVs only. It does not import data into Django or contact suppliers.

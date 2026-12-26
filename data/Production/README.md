# Production data (launch copy)

Clean, coded copies of the shop data in `data/`, ready to import into the **new, empty** production
database. The original files in `data/` are unchanged.

This folder is in a public repository: **no names, phone numbers, addresses, emails or GSTINs go
in these files.** Type those into Django admin after the import.

Built 2026-12-22. Import tried on a fresh local database (all migrations, then every file below):
0 errors.

---

## Code scheme

| What | Code | Example | Stored in the database? |
|---|---|---|---|
| Product | 6 digits, from `000001` | `000001` = AVN Nexora PLA+ Filament | Yes, as the start of every SKU |
| SKU (variant) | product code + `-` + 2-digit variant number | `000001-01` = PLA+ Jet Black 1 kg | Yes (`sku`, unique) |
| Brand | `B-` + 4 digits | `B-0001` = AVN Nexora | No: `brand_code` column, for reference |
| Category | `C-` + 4 digits, in menu order | `C-0011` = Filaments, `C-0012` = Functional PLA | No: `category_code` column, for reference |
| Godown (warehouse) | `W-` + 4 digits | `W-0001` = AVN Nexora Main Godown | Yes (`code`) |
| Supplier | `S-` + 4 digits | `S-0001` = your first supplier | Yes (`code`) |
| Colour | `CL-` + 4 digits | `CL-0001` = Jet Black | No: reference list |
| Material | `M-` + 4 digits | `M-0001` = PLA+ | No: reference list |
| Storage area in a godown | short name | `FIL`, `RES`, `QC` | Yes (`code`, per godown) |

**Not renumbered:** HSN and SAC codes (set by the government), GST state codes, currency codes
(`INR`), tax categories and rates, stock policies, customer groups, price lists, compatibility types.
The app creates these when the database is set up and its code uses them; new codes would only add
duplicates.

**Live products come first:** codes `000001`–`000016` are the 16 products on sale (93 SKUs).
`000017`–`000088` are the 72 unfinished draft products, in `drafts/`.

**New items later:** take the next free number. Look up the last one in `reference/`.
Next product `000089`, next brand `B-0026`, next category `C-0075`, next godown `W-0002`,
first supplier `S-0001`.

**Excel warning:** Excel removes leading zeros (`000001` becomes `1`). Edit these files in a text
editor or in Google Sheets with the columns set to *plain text*. The admin also takes `.xlsx`, but check the SKU column before you upload.

---

## Folders

| Folder | What it holds | Import? |
|---|---|---|
| `1_catalogue/` | 1 brand, 6 categories (Filaments and its 5 menu groups), 16 products / 93 SKUs | Yes |
| `2_tax/` | Tax categories, GST rates, HSN, SAC, states, rule, product and SKU tax mappings | Yes |
| `3_pricing/` | INR, customer groups, price lists, 93 prices, 2 quantity tiers, 1 rule | Yes |
| `4_inventory/` | Godown `W-0001`, 13 storage areas, stock policies, supplier sheet, opening stock count sheet, reorder rules | Yes (stock after counting) |
| `5_compatibility/` | Compatibility types and 1 rule | Yes |
| `6_site/` | About page settings, 5 policy pages (drafts with `[placeholders]`) | Yes |
| `7_specs/` | 20 filament specification fields, 315 values for the 16 products, highlights, a column for shipping weight | Yes (also on its own with `-SpecsOnly`) |
| `8_print_options/` | The choices on the Custom 3D Printing page: materials, colours, layer heights, infill, finish, delivery, printer | Yes (also on its own with `-PrintOnly`) |
| `drafts/` | The 72 unfinished products with their brands, categories, tax and compatibility rows | **Not at launch** |
| `reference/` | Code lists: brands, categories, products, old → new SKU map, colours, materials, godowns, suppliers | No, for looking up |

---

## One command (recommended)

`import_all.ps1` runs every step below in order. Run it from the repository folder in PowerShell.
First create the admin user (`manage.py createsuperuser`).

On the Oracle server, check only (nothing is saved):
```powershell
powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1 -Server <server IP> -DryRun
```
On the Oracle server, real import:
```powershell
powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1 -Server <server IP>
```
On this PC (the database in `.env.local` / `.env`): leave out `-Server <server IP>`.

What it does:
- It renames the godown `AVN-WH-001` to `W-0001` (step 0), then imports steps 1–7.
- It checks everything first. It saves only when the check has 0 errors, and then saves all or
  nothing.
- It stops if the shop already has products, so a second run can't overwrite changes made in
  admin. Add `-Force` only if you mean to load the files again.
- It skips the About settings and policy pages if they already exist, so your edits stay.
- It never imports `drafts/`.
- Options: `-User` (default `avn`), `-Key` (default `$HOME\.ssh\avn_oracle.key`), `-AppDir`
  (default `/opt/avn`). On the server it copies the files to `/tmp/avn-import`, runs inside the
  `backend` container, then deletes the copy.

## Import order (step by step, by hand)

Do it in this order: every step needs the ones before it.
`manage.py` commands run from the repository root on the server. Run each one with `--dry-run`
first, then again without it.

### Step 0: godown code (once, before anything else)
The new database starts with one godown called `AVN-WH-001`.
Admin → Inventory → Warehouses → open it → change **Code** to `W-0001` → Save.

### Step 1: catalogue (Django admin → **Import CSV / XLSX** button)
1. `/admin/catalog/brand/` → `1_catalogue/01_brands.csv`
2. `/admin/catalog/category/` → `1_catalogue/02_categories.csv`
3. `/admin/catalog/product/` → `1_catalogue/03_products.csv`

### Step 2: tax
```
python backend/manage.py import_tax_csv --type categories       --file data/Production/2_tax/01_tax_categories.csv --dry-run
python backend/manage.py import_tax_csv --type rates            --file data/Production/2_tax/02_tax_rates.csv --dry-run
python backend/manage.py import_tax_csv --type hsn              --file data/Production/2_tax/03_hsn_codes.csv --dry-run
python backend/manage.py import_tax_csv --type sac              --file data/Production/2_tax/04_sac_codes.csv --dry-run
python backend/manage.py import_tax_csv --type jurisdictions    --file data/Production/2_tax/05_tax_jurisdictions.csv --dry-run
python backend/manage.py import_tax_csv --type rules            --file data/Production/2_tax/06_tax_rules.csv --dry-run
python backend/manage.py import_tax_csv --type product_mappings --file data/Production/2_tax/07_product_tax_mappings.csv --dry-run
python backend/manage.py import_tax_csv --type variant_mappings --file data/Production/2_tax/08_variant_tax_mappings.csv --dry-run
```

### Step 3: pricing
```
python backend/manage.py import_pricing_csv --type currencies            --file data/Production/3_pricing/01_currencies.csv --dry-run
python backend/manage.py import_pricing_csv --type customer_price_groups --file data/Production/3_pricing/02_customer_price_groups.csv --dry-run
python backend/manage.py import_pricing_csv --type price_lists           --file data/Production/3_pricing/03_price_lists.csv --dry-run
python backend/manage.py import_pricing_csv --type price_list_items      --file data/Production/3_pricing/04_price_list_items.csv --dry-run
python backend/manage.py import_pricing_csv --type quantity_price_tiers  --file data/Production/3_pricing/05_quantity_price_tiers.csv --dry-run
python backend/manage.py import_pricing_csv --type pricing_rules         --file data/Production/3_pricing/06_pricing_rules.csv --dry-run
```

### Step 4: inventory
```
python backend/manage.py import_inventory_csv --type warehouses          --file data/Production/4_inventory/01_warehouses.csv --dry-run
python backend/manage.py import_inventory_csv --type warehouse_locations --file data/Production/4_inventory/02_warehouse_locations.csv --dry-run
python backend/manage.py import_inventory_csv --type stock_policies      --file data/Production/4_inventory/03_stock_policies.csv --dry-run
python backend/manage.py import_inventory_csv --type suppliers           --file data/Production/4_inventory/04_suppliers.csv --dry-run
python backend/manage.py import_inventory_csv --type inventory_levels    --file data/Production/4_inventory/05_opening_stock_count.csv --dry-run
python backend/manage.py import_inventory_csv --type reorder_rules       --file data/Production/4_inventory/06_reorder_rules.csv --dry-run
```
- `04_suppliers.csv` is empty: add your suppliers (codes `S-0001`, `S-0002` …) in admin, not in git.
- `05_opening_stock_count.csv` ships with **blank quantities**: rows with no number are skipped, so
  importing it as it is changes nothing. Count the stock, fill in `quantity_on_hand`, then import.
  Keep the filled copy off git (or type the counts in admin).
- `06_reorder_rules.csv`: 85 stock SKUs (combo packs left out), numbers blank, switched off.
  Fill in minimum and reorder numbers when you know them.

### Step 5: compatibility
```
python backend/manage.py import_compatibility_csv --type types --file data/Production/5_compatibility/01_compatibility_types.csv --dry-run
python backend/manage.py import_compatibility_csv --type rules --file data/Production/5_compatibility/02_compatibility_rules.csv --dry-run
```

### Step 6: site pages (Django admin → **Import CSV / XLSX**)
1. `/admin/cms/aboutsettings/` → `6_site/01_about_settings.csv`
2. `/admin/cms/page/` → `6_site/02_policy_pages.csv`

Then, in admin, fill in the real phone number, address and the `[placeholders]` in the policy
pages, and publish them. GSTIN stays empty until you are GST registered.

### Step 7: specifications, highlights and shipping weight

Into a shop that already has its products (the full import above includes this step):
```powershell
powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1 -Server <server IP> -SpecsOnly -DryRun
powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1 -Server <server IP> -SpecsOnly
```
It fills only what is still empty, so a value changed in admin stays; `-Force` overwrites.

| File | What it holds |
|---|---|
| `01_attribute_definitions.csv` | The 20 fields (diameter, temperatures, speed, nozzle, AMS…) for product type `filament`, in the groups the shop already has |
| `02_attribute_mappings.csv` | Shows those fields on every filament |
| `03_product_attribute_values.csv` | The values per product |
| `04_product_details.csv` | Highlights (separated by `\|`), `weight_grams` (the net weight in grams), and `dimensions_cm`, blank |

Where the values come from: AlmightyFila's product pages (their "Recommended printing settings"
and "Material Details", read 2026-12-23), whose 16 filaments match ours. The values are their
figures in our own wording; the highlights are our own text. Check them against your supplier's
spec sheet. **Shipping weight is the product's own net weight** (owner, 2026-12-23): 1,000 g for a spool,
5,000 g and 10,000 g for the packs. It leaves out the empty spool and the box, which the courier
does weigh. To count them, change `weight_grams` here and run step 7 with `-Force`, or edit the
product in admin.


### Step 8: choices for custom printing

Until these are in the shop, customers cannot ask for the price of a print. Into a shop that already
has its products (the full import above includes this step):
```powershell
powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1 -Server <server IP> -PrintOnly -DryRun
powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1 -Server <server IP> -PrintOnly
```
It stops when the shop already has print materials, so changes made in admin stay.

Check these starting values against what you really print and stock: PLA+ and PETG are switched on;
ABS and TPU 95A are in the list but switched off (set `is_active` to `true`, or tick *Is active* in
admin). The colours are black and white. The densities are usual values for each plastic and are used
only for the estimated weight.

---

## What changed from `data/`

- **New codes:** products and SKUs renumbered (old SKU → new SKU: `reference/sku_map.csv`).
  Godown `AVN-WH-001` → `W-0001`.
- **Only live data imports at launch.** The 72 draft products (no price, HSN or description) are in
  `drafts/`. All 618 SKU compatibility rows and all 156 product compatibility rows involve a
  draft, so they are in `drafts/` too.
- **Only brands and categories in use.** The importer ignores the `is_active` column, so every row
  imports as *on*. To stop 24 empty brands and 68 empty categories showing in the shop, only
  AVN Nexora and the 6 filament categories are in the launch files. The full lists with codes are in
  `reference/`. The old row *Resin (old, merged into Resins)* is gone.
- **Filament menu in 5 groups**, in this order under *Filaments*:

  | Group (code) | Products |
  |---|---|
  | Functional PLA (`C-0012`) | PLA+, PLA Matte |
  | Filament Value Packs (`C-0019`) | PLA+ 5 and 10 spool packs, PLA Matte 5 and 10 spool packs |
  | Speciality PLA (`C-0016`) | PLA Marble, PLA Silk+, PLA Glow, PLA Wood |
  | PETG (`C-0013`) | PETG High Speed, PETG Translucent |
  | Engineering Grade (`C-0014`) | ABS, TPU 95A, PLA Carbon Fiber, PETG Carbon Fiber |

  PLA Matte moved from Speciality to Functional PLA, and TPU moved into Engineering Grade.
  The old *Flexible & TPU Filaments* category (`C-0015`) is no longer used; it stays in
  `reference/` only. The shop menu shows *Filaments* with these 5 groups; the products show on
  each group's page.
- **Demo data removed:** the demo phone number and the sample GSTIN in the About settings are now
  blank. Godown address, contact name and phone are blank (type them in admin).
- **Test data left out:** the stock count with 100 of every SKU, `test_stock_100.csv`,
  `test_stock_undo.csv`, `clear_placeholders.csv`.
- **Duplicates dropped:** the supplier, supplier-product and reorder files were in 3 folders. Only one
  copy is used. Supplier-product rows are left out until suppliers exist.
- **Not changed:** product names, descriptions, prices (they exclude GST), MRP, GST rate, HSN,
  colours and materials. Similar colour names (Black and Jet Black, White and Pure White …) have
  different colour codes, so they were **flagged, not merged**: see `check_against` in
  `reference/colour_codes.csv`.
- **Still empty in the source data:** product pictures (`image_url`), supplier details, cost prices,
  reorder numbers. Tax rates and HSN rows are marked *pending verification* and switched off.

## Adding the drafts later

When a draft product is ready (price, HSN code, description, picture), copy its row from
`drafts/03_products_drafts.csv`, fill in the gaps, set `is_active` to `true`, and import it. Import
its brand and category rows from `drafts/01_` and `drafts/02_` first. Every row in those files
imports as *on*, so import only the rows you need.

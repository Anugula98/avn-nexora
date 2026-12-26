"""Import every launch file in data/Production, in order, in one go.

Run through import_all.ps1 (on this PC or on the server), or directly:
    python data/Production/import_all.py            (real import)
    AVN_IMPORT_DRY=1 python data/Production/import_all.py   (check only)
    AVN_IMPORT_ONLY=specs python data/Production/import_all.py   (only 7_specs, into a live shop)
    AVN_IMPORT_ONLY=print python data/Production/import_all.py   (only 8_print_options, into a live shop)

Safety:
- Everything first runs as a check inside a transaction that is rolled back.
- The real import runs only when the check has 0 errors, and it is all-or-nothing:
  one error and nothing is saved.
- It stops if the shop already has products (a second run would overwrite changes made
  in admin). Set AVN_IMPORT_FORCE=1 only if you mean to load the files again.
- The drafts/ folder is never imported.
- Specs only (AVN_IMPORT_ONLY=specs) works on a shop that already has products. It fills only
  what is still empty: a specification or highlight already set in admin is kept, unless
  AVN_IMPORT_FORCE=1.
- Print options only (AVN_IMPORT_ONLY=print) stops when the shop already has print materials,
  unless AVN_IMPORT_FORCE=1, so options changed in admin stay.

Environment variables: AVN_IMPORT_DIR (folder with the files, default: this file's folder),
AVN_IMPORT_DRY=1 (check only), AVN_IMPORT_FORCE=1, AVN_IMPORT_ONLY=specs or
print, AVN_BACKEND_DIR (folder with manage.py).
"""

from __future__ import annotations

import csv
import io
import logging
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("AVN_IMPORT_DIR") or HERE)
DRY = os.environ.get("AVN_IMPORT_DRY") == "1"
FORCE = os.environ.get("AVN_IMPORT_FORCE") == "1"
SPECS_ONLY = os.environ.get("AVN_IMPORT_ONLY") == "specs"
PRINT_ONLY = os.environ.get("AVN_IMPORT_ONLY") == "print"

for candidate in (os.environ.get("AVN_BACKEND_DIR"), HERE.parents[1] / "backend", Path.cwd()):
    if candidate and (Path(candidate) / "manage.py").exists():
        sys.path.insert(0, str(candidate))
        break
else:
    sys.exit("Cannot find the backend folder (manage.py). Set AVN_BACKEND_DIR.")

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
import django  # noqa: E402

django.setup()
logging.disable(logging.WARNING)  # keep the SQL debug log out of the report

from django.contrib import admin  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.db import connection, transaction  # noqa: E402
from django.test import RequestFactory  # noqa: E402

from catalog.attribute_csv import import_attribute_csv_text  # noqa: E402
from catalog.compatibility_csv import import_compatibility_csv_text  # noqa: E402
from catalog.models import AttributeValue, Brand, Category, Product, ProductVariant  # noqa: E402
from cms.models import AboutSettings, Page  # noqa: E402
from inventory.models import Warehouse  # noqa: E402
from inventory.wms_csv import import_wms_csv_text  # noqa: E402
from pricing.master_csv import import_pricing_csv_text  # noqa: E402
from printing.models import (  # noqa: E402
    PrintColor,
    PrintDeliveryOption,
    PrinterProfile,
    PrintFinishOption,
    PrintInfillOption,
    PrintLayerHeight,
    PrintMaterial,
)
from tax.tax_csv import import_tax_csv_text  # noqa: E402


def admin_step(model):
    def run(text, request):
        return admin.site._registry[model].import_csv_text(text, request)

    return run


def service_step(func, dataset):
    def run(text, request):
        return func(dataset, text)

    return run


def inventory_step(dataset):
    def run(text, request):
        return import_wms_csv_text(dataset, text, actor=request.user)

    return run


def attribute_step(dataset):
    def run(text, request):
        return import_attribute_csv_text(dataset, text)

    return run


def rows_of(text):
    return list(csv.DictReader(io.StringIO(text)))


def product_values_step(text, request):
    """Specification values; one already set (in admin) is kept unless FORCE."""
    rows = rows_of(text)
    if not FORCE:
        have = set(
            AttributeValue.objects.values_list("product__slug", "definition__code")
        )
        rows = [r for r in rows if (r["product_slug"], r["attribute_code"]) not in have]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=["product_slug", "attribute_code", "value"])
    writer.writeheader()
    writer.writerows(rows)
    return import_attribute_csv_text("product_values", out.getvalue())


def product_details_step(text, request):
    """Highlights (separated by |), shipping weight and size; only fills empty fields unless FORCE."""
    count, errors = 0, []
    for line, row in enumerate(rows_of(text), start=2):
        product = Product.objects.filter(slug=row["product_slug"].strip()).first()
        if product is None:
            errors.append(f"Row {line}: unknown product_slug '{row['product_slug']}'")
            continue
        changed = []
        highlights = [h.strip() for h in (row.get("highlights") or "").split("|") if h.strip()]
        if highlights and (FORCE or not product.highlights):
            product.highlights = highlights
            changed.append("highlights")
        weight = (row.get("weight_grams") or "").strip()
        if weight:
            if not weight.isdigit():
                errors.append(f"Row {line}: weight_grams must be whole grams, got '{weight}'")
                continue
            if FORCE or not product.weight_grams:
                product.weight_grams = int(weight)
                changed.append("weight_grams")
        size = (row.get("dimensions_cm") or "").strip()
        if size and (FORCE or not product.dimensions_cm):
            product.dimensions_cm = size
            changed.append("dimensions_cm")
        if changed:
            product.save(update_fields=[*changed, "updated_at"])
            count += 1
    return count, errors


# Filament specifications, highlights and shipping weights (7_specs). Also run on their own
# with AVN_IMPORT_ONLY=specs, after the shop has its products.
SPEC_STEPS = [
    ("7_specs/01_attribute_definitions.csv", "specification fields", attribute_step("definitions")),
    ("7_specs/02_attribute_mappings.csv", "specification fields for filament", attribute_step("mappings")),
    ("7_specs/03_product_attribute_values.csv", "specification values (empty ones only)", product_values_step),
    ("7_specs/04_product_details.csv", "highlights and weights (empty ones only)", product_details_step),
]

# The choices on the Custom 3D Printing page (8_print_options). Materials first: the others name them.
PRINT_STEPS = [
    ("8_print_options/01_materials.csv", "print materials", admin_step(PrintMaterial)),
    ("8_print_options/02_colours.csv", "print colours", admin_step(PrintColor)),
    ("8_print_options/03_layer_heights.csv", "layer heights", admin_step(PrintLayerHeight)),
    ("8_print_options/04_infill.csv", "infill", admin_step(PrintInfillOption)),
    ("8_print_options/05_finishes.csv", "finishes", admin_step(PrintFinishOption)),
    ("8_print_options/06_delivery_options.csv", "delivery options", admin_step(PrintDeliveryOption)),
    ("8_print_options/07_printers.csv", "printers", admin_step(PrinterProfile)),
]

# (file, label, how to import). Order matters: each step needs the ones before it.
STEPS = [
    ("1_catalogue/01_brands.csv", "brands", admin_step(Brand)),
    ("1_catalogue/02_categories.csv", "categories", admin_step(Category)),
    ("1_catalogue/03_products.csv", "products and SKUs", admin_step(Product)),
    ("2_tax/01_tax_categories.csv", "tax categories", service_step(import_tax_csv_text, "categories")),
    ("2_tax/02_tax_rates.csv", "tax rates", service_step(import_tax_csv_text, "rates")),
    ("2_tax/03_hsn_codes.csv", "HSN codes", service_step(import_tax_csv_text, "hsn")),
    ("2_tax/04_sac_codes.csv", "SAC codes", service_step(import_tax_csv_text, "sac")),
    ("2_tax/05_tax_jurisdictions.csv", "states", service_step(import_tax_csv_text, "jurisdictions")),
    ("2_tax/06_tax_rules.csv", "tax rules", service_step(import_tax_csv_text, "rules")),
    ("2_tax/07_product_tax_mappings.csv", "product tax", service_step(import_tax_csv_text, "product_mappings")),
    ("2_tax/08_variant_tax_mappings.csv", "SKU tax", service_step(import_tax_csv_text, "variant_mappings")),
    ("3_pricing/01_currencies.csv", "currencies", service_step(import_pricing_csv_text, "currencies")),
    ("3_pricing/02_customer_price_groups.csv", "customer groups", service_step(import_pricing_csv_text, "customer_price_groups")),
    ("3_pricing/03_price_lists.csv", "price lists", service_step(import_pricing_csv_text, "price_lists")),
    ("3_pricing/04_price_list_items.csv", "prices", service_step(import_pricing_csv_text, "price_list_items")),
    ("3_pricing/05_quantity_price_tiers.csv", "quantity tiers", service_step(import_pricing_csv_text, "quantity_price_tiers")),
    ("3_pricing/06_pricing_rules.csv", "pricing rules", service_step(import_pricing_csv_text, "pricing_rules")),
    ("4_inventory/01_warehouses.csv", "godowns", inventory_step("warehouses")),
    ("4_inventory/02_warehouse_locations.csv", "storage areas", inventory_step("warehouse_locations")),
    ("4_inventory/03_stock_policies.csv", "stock policies", inventory_step("stock_policies")),
    ("4_inventory/04_suppliers.csv", "suppliers", inventory_step("suppliers")),
    ("4_inventory/05_opening_stock_count.csv", "opening stock (blank rows skipped)", inventory_step("inventory_levels")),
    ("4_inventory/06_reorder_rules.csv", "reorder rules", inventory_step("reorder_rules")),
    ("5_compatibility/01_compatibility_types.csv", "compatibility types", service_step(import_compatibility_csv_text, "types")),
    ("5_compatibility/02_compatibility_rules.csv", "compatibility rules", service_step(import_compatibility_csv_text, "rules")),
    *SPEC_STEPS,
]
# Site pages: only when they do not exist yet, so a run never wipes text typed in admin.
SITE = [
    ("6_site/01_about_settings.csv", "about page settings", AboutSettings, admin_step(AboutSettings)),
    ("6_site/02_policy_pages.csv", "policy pages", Page, admin_step(Page)),
]


class Failed(Exception):
    pass


def run_all(request) -> int:
    """Run every step; return the number of errors."""
    total = 0
    if SPECS_ONLY:
        return run_steps(SPEC_STEPS, request)
    if PRINT_ONLY:
        return run_steps(PRINT_STEPS, request)
    # Step 0: the new database starts with godown AVN-WH-001; the launch code is W-0001.
    if not Warehouse.objects.filter(code="W-0001").exists():
        renamed = Warehouse.objects.filter(code="AVN-WH-001").update(code="W-0001")
        print(f"  {'OK ':4} godown code AVN-WH-001 -> W-0001" if renamed else "  --   no AVN-WH-001 to rename")
    steps = list(STEPS)
    for rel, label, model, func in SITE:
        if model.objects.exists():
            print(f"  SKIP {label}: already in the shop (edit it in admin)")
        else:
            steps.append((rel, label, func))
    if PrintMaterial.objects.exists():
        print("  SKIP print options: already in the shop (edit them in admin)")
    else:
        steps += PRINT_STEPS
    return total + run_steps(steps, request)


def run_steps(steps, request) -> int:
    total = 0
    for rel, label, func in steps:
        path = DATA / rel
        if not path.exists():
            print(f"  ERR  {label}: file missing: {rel}")
            total += 1
            continue
        count, errors = func(path.read_text(encoding="utf-8-sig"), request)
        print(f"  {'OK ' if not errors else 'ERR'}  {label}: {count} rows" + (f", {len(errors)} errors" if errors else ""))
        for err in errors[:10]:
            print(f"         {err}")
        total += len(errors)
    return total


def main() -> None:
    db = connection.settings_dict
    print(f"Database: {db.get('NAME')} on {db.get('HOST') or 'localhost'}")
    print(f"Files:    {DATA}")
    if SPECS_ONLY:
        print("Only the specifications (7_specs).")
        if not Product.objects.exists():
            sys.exit("STOPPED: the shop has no products yet. Run the full import first.")
    elif PRINT_ONLY:
        print("Only the print options (8_print_options).")
        if PrintMaterial.objects.exists() and not FORCE:
            sys.exit("STOPPED: the shop already has print materials. Edit them in admin, or set AVN_IMPORT_FORCE=1 (-Force).")
    elif ProductVariant.objects.exists() and not FORCE:
        sys.exit(
            f"STOPPED: the shop already has {ProductVariant.objects.count()} SKUs. A second import "
            "would overwrite changes made in admin. Set AVN_IMPORT_FORCE=1 (-Force) to load again."
        )
    user = get_user_model().objects.filter(is_superuser=True, is_active=True).first()
    if user is None:
        sys.exit("STOPPED: create the admin user first (manage.py createsuperuser).")
    request = RequestFactory().post("/")
    request.user = user

    print("\nCheck (nothing is saved):")
    try:
        with transaction.atomic():
            errors = run_all(request)
            raise Failed
    except Failed:
        pass
    if errors:
        sys.exit(f"\nSTOPPED: the check found {errors} errors. Nothing was saved.")
    print("Check passed: 0 errors.")
    if DRY:
        print("Check only (-DryRun): nothing was saved.")
        return

    print("\nImport:")
    try:
        with transaction.atomic():
            errors = run_all(request)
            if errors:
                raise Failed
    except Failed:
        sys.exit(f"\nSTOPPED: {errors} errors. Nothing was saved.")
    if SPECS_ONLY:
        print(f"\nDONE. Specification values in the shop: {AttributeValue.objects.count()}.")
        return
    if PRINT_ONLY:
        print(f"\nDONE. Print materials in the shop: {PrintMaterial.objects.count()}.")
        return
    print(
        f"\nDONE. Products {Product.objects.count()}, SKUs {ProductVariant.objects.count()}, "
        f"brands {Brand.objects.count()}, categories {Category.objects.count()}, "
        f"godowns {', '.join(Warehouse.objects.values_list('code', flat=True))}."
    )


if __name__ == "__main__":
    main()

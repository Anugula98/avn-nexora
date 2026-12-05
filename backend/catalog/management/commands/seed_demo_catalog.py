from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from catalog.models import (
    Brand,
    BundleItem,
    Category,
    Product,
    ProductCompatibility,
    ProductVariant,
)
from catalog.services import set_product_attribute, update_product_search_vector
from inventory.models import Warehouse
from inventory.services import adjust_stock


class Command(BaseCommand):
    help = "Seed clearly marked demo catalog products across all 6 types (dev/test only)."

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("Demo data must never be loaded when DEBUG=False.")

        bambu, _ = Brand.objects.get_or_create(slug="bambu-lab", defaults={"name": "Bambu Lab"})
        creality, _ = Brand.objects.get_or_create(slug="creality", defaults={"name": "Creality"})
        esun, _ = Brand.objects.get_or_create(slug="esun", defaults={"name": "eSUN"})

        printers_cat, _ = Category.objects.get_or_create(
            slug="3d-printers", defaults={"name": "3D Printers", "meta_title": "3D Printers"}
        )
        scanners_cat, _ = Category.objects.get_or_create(
            slug="3d-scanners", defaults={"name": "3D Scanners"}
        )
        filaments_cat, _ = Category.objects.get_or_create(
            slug="filaments", defaults={"name": "Filaments"}
        )
        resins_cat, _ = Category.objects.get_or_create(slug="resins", defaults={"name": "Resins"})
        acc_cat, _ = Category.objects.get_or_create(
            slug="accessories", defaults={"name": "Accessories"}
        )
        spares_cat, _ = Category.objects.get_or_create(
            slug="spare-parts", defaults={"name": "Spare Parts"}
        )

        wh, _ = Warehouse.objects.get_or_create(
            code="BLR-01",
            defaults={
                "name": "Bengaluru Central Hub",
                "city": "Bengaluru",
                "state": "Karnataka",
                "pin_code": "560001",
            },
        )

        # 1. Printer
        printer, _ = Product.objects.get_or_create(
            slug="demo-nexora-x1-printer",
            defaults={
                "name": "[DEMO] Nexora X1 CoreXY Printer",
                "product_type": Product.TYPE_PRINTER,
                "brand": bambu,
                "category": printers_cat,
                "short_description": "High-speed CoreXY 3D printer for engineering polymers.",
                "is_demo": True,
            },
        )
        p_var, _ = ProductVariant.objects.get_or_create(
            sku="DEMO-PRN-X1",
            defaults={
                "product": printer,
                "title": "Standard 256mm",
                "price_inr": Decimal("89999.00"),
                "gst_rate": Decimal("18.00"),
                "hsn_code": "8477",
            },
        )
        set_product_attribute(printer, "build_volume", "Build Volume", "256 x 256 x 256", "mm")
        set_product_attribute(printer, "nozzle_size", "Nozzle Size", "0.4", "mm")
        adjust_stock(variant_id=p_var.pk, warehouse=wh, quantity_delta=10, reason="Demo seed")
        update_product_search_vector(printer.pk)

        # 2. Scanner
        scanner, _ = Product.objects.get_or_create(
            slug="demo-ferret-3d-scanner",
            defaults={
                "name": "[DEMO] Ferret Pro 3D Scanner",
                "product_type": Product.TYPE_SCANNER,
                "brand": creality,
                "category": scanners_cat,
                "short_description": "0.1mm accuracy handheld wireless 3D scanner.",
                "is_demo": True,
            },
        )
        s_var, _ = ProductVariant.objects.get_or_create(
            sku="DEMO-SCN-F1",
            defaults={
                "product": scanner,
                "title": "Wireless Kit",
                "price_inr": Decimal("32499.00"),
                "gst_rate": Decimal("18.00"),
                "hsn_code": "9031",
            },
        )
        set_product_attribute(scanner, "accuracy", "Accuracy", "0.1", "mm")
        adjust_stock(variant_id=s_var.pk, warehouse=wh, quantity_delta=6, reason="Demo seed")
        update_product_search_vector(scanner.pk)

        # 3. Filament (with multiple colour swatches)
        filament, _ = Product.objects.get_or_create(
            slug="demo-pla-plus-filament",
            defaults={
                "name": "[DEMO] eSUN PLA+ 1.75mm Filament",
                "product_type": Product.TYPE_FILAMENT,
                "brand": esun,
                "category": filaments_cat,
                "short_description": "Tough PLA+ filament 1kg spool.",
                "is_demo": True,
            },
        )
        for sku, title, colour, hex_code, price in [
            ("DEMO-FIL-BLK", "Graphite Black 1kg", "Black", "#121316", Decimal("1299.00")),
            ("DEMO-FIL-CYN", "Electric Cyan 1kg", "Cyan", "#00E5FF", Decimal("1399.00")),
            ("DEMO-FIL-SLV", "Metallic Silver 1kg", "Silver", "#C0C5CE", Decimal("1449.00")),
        ]:
            f_var, _ = ProductVariant.objects.get_or_create(
                sku=sku,
                defaults={
                    "product": filament,
                    "title": title,
                    "price_inr": price,
                    "gst_rate": Decimal("18.00"),
                    "hsn_code": "3916",
                    "colour": colour,
                    "colour_hex": hex_code,
                    "material": "PLA+",
                },
            )
            adjust_stock(variant_id=f_var.pk, warehouse=wh, quantity_delta=25, reason="Demo seed")
        set_product_attribute(filament, "material", "Material", "PLA+")
        set_product_attribute(filament, "diameter", "Diameter", "1.75", "mm")
        set_product_attribute(filament, "weight", "Weight", "1000", "g")
        update_product_search_vector(filament.pk)

        # 4. Resin
        resin, _ = Product.objects.get_or_create(
            slug="demo-abs-like-resin",
            defaults={
                "name": "[DEMO] ABS-Like Photopolymer Resin",
                "product_type": Product.TYPE_RESIN,
                "brand": esun,
                "category": resins_cat,
                "short_description": "405nm UV curing engineering resin 1kg.",
                "is_demo": True,
            },
        )
        r_var, _ = ProductVariant.objects.get_or_create(
            sku="DEMO-RES-GRY",
            defaults={
                "product": resin,
                "title": "Industrial Grey 1kg",
                "price_inr": Decimal("2499.00"),
                "gst_rate": Decimal("18.00"),
                "hsn_code": "3907",
                "colour": "Grey",
                "material": "ABS-Like Resin",
            },
        )
        adjust_stock(variant_id=r_var.pk, warehouse=wh, quantity_delta=15, reason="Demo seed")
        update_product_search_vector(resin.pk)

        # 5. Accessory
        accessory, _ = Product.objects.get_or_create(
            slug="demo-pei-build-plate",
            defaults={
                "name": "[DEMO] Textured PEI Spring Steel Plate",
                "product_type": Product.TYPE_ACCESSORY,
                "brand": bambu,
                "category": acc_cat,
                "short_description": "256x256mm magnetic textured PEI sheet.",
                "is_demo": True,
            },
        )
        a_var, _ = ProductVariant.objects.get_or_create(
            sku="DEMO-ACC-PEI",
            defaults={
                "product": accessory,
                "title": "256x256mm",
                "price_inr": Decimal("1899.00"),
                "gst_rate": Decimal("18.00"),
                "hsn_code": "8477",
            },
        )
        adjust_stock(variant_id=a_var.pk, warehouse=wh, quantity_delta=20, reason="Demo seed")
        update_product_search_vector(accessory.pk)

        # 6. Spare Part + Compatibility
        spare, _ = Product.objects.get_or_create(
            slug="demo-hardened-nozzle-04",
            defaults={
                "name": "[DEMO] Hardened Steel Nozzle 0.4mm",
                "product_type": Product.TYPE_SPARE_PART,
                "brand": bambu,
                "category": spares_cat,
                "short_description": "Abrasion-resistant nozzle for carbon fiber filaments.",
                "is_demo": True,
            },
        )
        sp_var, _ = ProductVariant.objects.get_or_create(
            sku="DEMO-SPR-NZ04",
            defaults={
                "product": spare,
                "title": "0.4mm Hardened",
                "price_inr": Decimal("999.00"),
                "gst_rate": Decimal("18.00"),
                "hsn_code": "8477",
            },
        )
        adjust_stock(variant_id=sp_var.pk, warehouse=wh, quantity_delta=30, reason="Demo seed")
        ProductCompatibility.objects.get_or_create(
            source_product=spare,
            target_product=printer,
            defaults={"notes": "Direct drop-in hotend nozzle"},
        )
        update_product_search_vector(spare.pk)

        # Bundle
        bundle, _ = Product.objects.get_or_create(
            slug="demo-starter-bundle",
            defaults={
                "name": "[DEMO] Nexora X1 Maker Starter Bundle",
                "product_type": Product.TYPE_PRINTER,
                "brand": bambu,
                "category": printers_cat,
                "short_description": "Printer + PEI Plate + Hardened Nozzle bundle.",
                "is_demo": True,
                "is_bundle": True,
                "bundle_discount_percent": Decimal("5.00"),
            },
        )
        BundleItem.objects.get_or_create(
            bundle_product=bundle, variant=p_var, defaults={"quantity": 1}
        )
        BundleItem.objects.get_or_create(
            bundle_product=bundle, variant=a_var, defaults={"quantity": 1}
        )

        self.stdout.write(self.style.SUCCESS("Seeded demo catalog across all 6 product types."))

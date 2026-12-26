from __future__ import annotations

import os
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError

from printing.models import (
    PersonalisedProductType,
    PrintColor,
    PrintDeliveryOption,
    PrinterProfile,
    PrintFinishOption,
    PrintInfillOption,
    PrintLayerHeight,
    PrintMaterial,
)


class Command(BaseCommand):
    help = "Seed demo 3D printing materials, options, and printer profiles (non-production only)."

    def handle(self, *args, **options) -> None:
        settings_mod = os.environ.get("DJANGO_SETTINGS_MODULE", "")
        if "production" in settings_mod and os.environ.get("ALLOW_DEMO_SEED") != "True":
            raise CommandError("seed_printing_options is disabled in production settings.")

        pla, _ = PrintMaterial.objects.get_or_create(
            code="pla",
            defaults={
                "name": "PLA",
                "description": "Standard rigid prototyping filament.",
                "note": "Easy, everyday",
                "density_g_cm3": Decimal("1.24"),
                "supports_allowed": True,
                "sort_order": 1,
            },
        )
        petg, _ = PrintMaterial.objects.get_or_create(
            code="petg",
            defaults={
                "name": "PETG",
                "description": "Durable, moisture-resistant functional parts.",
                "note": "Tough",
                "density_g_cm3": Decimal("1.27"),
                "supports_allowed": True,
                "sort_order": 2,
            },
        )
        resin, _ = PrintMaterial.objects.get_or_create(
            code="standard-resin",
            defaults={
                "name": "Standard Resin",
                "description": "High-detail SLA/MSLA photopolymer.",
                "supports_allowed": True,
                "sort_order": 3,
            },
        )

        for name, hex_code, mats in (
            ("Graphite Black", "#111827", [pla, petg, resin]),
            ("Neutral White", "#F8FAFC", [pla, petg]),
            ("Electric Cyan", "#06B6D4", [pla]),
            ("Translucent Grey", "#94A3B8", [resin]),
        ):
            color, _ = PrintColor.objects.get_or_create(name=name, defaults={"hex_code": hex_code})
            color.materials.add(*mats)

        for label, height, mats in (
            ("0.05 mm (Ultra Fine)", Decimal("0.050"), [resin]),
            ("0.12 mm (Fine)", Decimal("0.120"), [pla, petg]),
            ("0.20 mm (Standard)", Decimal("0.200"), [pla, petg]),
            ("0.28 mm (Draft)", Decimal("0.280"), [pla, petg]),
        ):
            lh, _ = PrintLayerHeight.objects.get_or_create(
                label=label, defaults={"height_mm": height}
            )
            lh.materials.add(*mats)

        for label, pct, mats in (
            ("20% (Standard)", 20, [pla, petg]),
            ("50% (Strong)", 50, [pla, petg]),
            ("100% (Solid)", 100, [pla, petg, resin]),
        ):
            inf, _ = PrintInfillOption.objects.get_or_create(
                label=label, defaults={"percentage": pct}
            )
            inf.materials.add(*mats)

        for name, desc, mats in (
            ("As Printed", "Support removal only.", [pla, petg, resin]),
            ("Sanded & Primed", "Smoothed surface ready for painting.", [pla, resin]),
        ):
            fin, _ = PrintFinishOption.objects.get_or_create(
                name=name, defaults={"description": desc}
            )
            fin.materials.add(*mats)

        PrintDeliveryOption.objects.get_or_create(
            code="standard",
            defaults={
                "name": "Standard Delivery",
                "estimated_days_label": "5-7 business days",
                "sort_order": 1,
            },
        )
        PrintDeliveryOption.objects.get_or_create(
            code="express",
            defaults={
                "name": "Express Priority",
                "estimated_days_label": "2-3 business days",
                "sort_order": 2,
            },
        )
        PrinterProfile.objects.get_or_create(
            name="Bambu Lab H2D",
            defaults={
                "build_volume_x_mm": 350,
                "build_volume_y_mm": 320,
                "build_volume_z_mm": 325,
                "is_active": True,
            },
        )
        for idx, (code, name, desc, schema) in enumerate(
            [
                (
                    "statues",
                    "Statues",
                    "Custom 3D printed statues.",
                    [{"key": "height_mm", "label": "Height (mm)", "required": True}],
                ),
                (
                    "busts",
                    "Busts",
                    "Portrait busts from reference photos.",
                    [{"key": "height_mm", "label": "Height (mm)", "required": True}],
                ),
                (
                    "keychains",
                    "Keychains",
                    "Custom logo and name keychains.",
                    [{"key": "engraving_text", "label": "Text", "required": False}],
                ),
                (
                    "nameplates",
                    "Nameplates",
                    "Desk and door nameplates.",
                    [{"key": "name_text", "label": "Nameplate Text", "required": True}],
                ),
                (
                    "corporate_gifts",
                    "Corporate Gifts",
                    "Branded corporate giveaways.",
                    [{"key": "company_name", "label": "Company Name", "required": True}],
                ),
                (
                    "miniatures",
                    "Miniatures",
                    "Tabletop and collectible miniatures.",
                    [{"key": "scale", "label": "Scale (e.g. 28mm)", "required": True}],
                ),
                (
                    "home_decor",
                    "Home Decor",
                    "Custom lamps, planters, and decor.",
                    [{"key": "finish_note", "label": "Style Note", "required": False}],
                ),
            ],
            start=1,
        ):
            PersonalisedProductType.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "description": desc,
                    "option_schema": schema,
                    "sort_order": idx,
                },
            )
        self.stdout.write(self.style.SUCCESS("Seeded printing options and printer profile."))

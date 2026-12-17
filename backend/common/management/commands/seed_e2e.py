"""Seed the disposable end-to-end database with clearly marked DEMO data.

Refuses to run unless DJANGO_SETTINGS_MODULE is config.settings.e2e. Accounts come from
frontend/e2e/fixtures/demo-users.json, which the Playwright specs read too. Every e-mail ends
in @demo.avnnexora.invalid.
"""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

USERS_FILE = Path(settings.BASE_DIR).parent / "frontend" / "e2e" / "fixtures" / "demo-users.json"
STOCK_PER_VARIANT = 1000


class Command(BaseCommand):
    help = "Seed DEMO catalogue, stock and role accounts for the e2e stack (e2e settings only)."

    def handle(self, *args: Any, **options: Any) -> None:
        if not getattr(settings, "E2E", False):
            raise CommandError("seed_e2e only runs with config.settings.e2e.")
        if not settings.DEBUG:
            raise CommandError("Run with E2E_SEED=1 (the demo seeders require DEBUG).")

        call_command("seed_demo_catalog")
        call_command("seed_printing_options")
        call_command("seed_storefront", publish=True)
        self._stock()
        self._workshop()
        self._print_pricing()
        self._users()
        self.stdout.write(self.style.SUCCESS("E2E demo data ready."))

    def _stock(self) -> None:
        from inventory.services import adjust_stock

        warehouse_model = apps.get_model("inventory", "Warehouse")
        variant_model = apps.get_model("catalog", "ProductVariant")
        warehouse = warehouse_model.objects.filter(is_active=True).first()
        if warehouse is None:
            warehouse = warehouse_model.objects.create(
                name="DEMO E2E Warehouse", code="DEMO-E2E", is_default=True, is_active=True
            )
        for variant in variant_model.objects.all():
            adjust_stock(
                variant_id=variant.pk,
                warehouse=warehouse,
                quantity_delta=STOCK_PER_VARIANT,
                reason="DEMO e2e seed",
            )

    def _workshop(self) -> None:
        """Seed demo printers and a PLA spool for parallel operator console jobs."""
        Printer = apps.get_model("manufacturing", "Printer")
        Spool = apps.get_model("manufacturing", "Spool")
        for printer_name in ("DEMO Printer 1", "DEMO Printer 2"):
            Printer.objects.update_or_create(
                name=printer_name,
                defaults={
                    "model_name": "DEMO CoreXY",
                    "build_volume_x_mm": 256,
                    "build_volume_y_mm": 256,
                    "build_volume_z_mm": 256,
                    "nozzle_sizes_mm": [0.4],
                    "supported_materials": ["pla", "petg"],
                    "status": "available",
                },
            )
        Spool.objects.update_or_create(
            spool_code="DEMO-SPOOL-PLA-1",
            defaults={
                "material_code": "pla",
                "color_name": "DEMO Black",
                "starting_weight_g": 100000,
                "remaining_weight_g": 100000,
            },
        )

    def _print_pricing(self) -> None:
        """A demo print pricing version, so quotes carry an automatic estimate."""
        from pricing.models import PricingConfigVersion
        from pricing.services import create_new_pricing_version

        if PricingConfigVersion.objects.filter(is_active=True).exists():
            return
        create_new_pricing_version(
            actor=None,
            data={
                "notes": "DEMO e2e pricing",
                "machine_rate_per_hour_inr": Decimal("60.00"),
                "material_rates": [
                    {
                        "material_code": code,
                        "material_name": name,
                        "density_g_per_cm3": Decimal(density),
                        "rate_per_gram_inr": Decimal("2.5000"),
                        "throughput_cm3_per_hour": Decimal("12.00"),
                    }
                    for code, name, density in (
                        ("pla", "DEMO PLA", "1.2400"),
                        ("petg", "DEMO PETG", "1.2700"),
                        ("standard-resin", "DEMO Resin", "1.1000"),
                    )
                ],
            },
        )

    def _users(self) -> None:
        data = json.loads(USERS_FILE.read_text(encoding="utf-8"))
        group_model = apps.get_model("auth", "Group")
        user_model = get_user_model()
        for spec in data["users"].values():
            user, _ = user_model.objects.get_or_create(email=spec["email"])
            user.full_name = spec["full_name"]
            user.is_active = True
            user.is_email_verified = True
            user.is_staff = spec["role"] != "Customer"
            user.mfa_secret = spec["mfa_secret"]
            user.mfa_enabled = bool(spec["mfa_secret"])
            user.set_password(data["password"])
            user.save()
            user.groups.set([group_model.objects.get(name=spec["role"])])

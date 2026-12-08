from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from catalog.services import get_all_variant_policy_inputs

PRODUCT_TYPE_POLICY_MAP: dict[str, tuple[str, str]] = {
    "printer": ("serial-tracked", "PRN"),
    "scanner": ("serial-tracked", "SCN"),
    "filament": ("batch-tracked", "FIL"),
    "resin": ("batch-tracked", "RES"),
    "accessory": ("ready-stock", "ACC"),
    "spare_part": ("ready-stock", "SPR"),
    "printed_product": ("made-to-order", "FG"),
    "service": ("service-capacity", "RECV"),
}


class Command(BaseCommand):
    help = (
        "Generate SKU-populated review CSV templates for operations sign-off "
        "without inventing stock counts, costs, or supplier details."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--output-dir",
            default="data/inventory_review",
            help="Directory where review CSV files will be written.",
        )
        parser.add_argument(
            "--warehouse-code",
            default="AVN-WH-001",
            help="Target warehouse code (default: AVN-WH-001).",
        )
        parser.add_argument(
            "--product-master",
            default="",
            help=(
                "Optional path to a product master CSV (with sku, product_type, "
                "product_name, variant_title) instead of querying the local DB."
            ),
        )

    def _load_sku_rows(self, product_master_path: str) -> list[dict[str, str]]:
        if product_master_path:
            src = Path(product_master_path)
            if not src.exists():
                raise CommandError(f"Product master file not found: {product_master_path}")
            rows: list[dict[str, str]] = []
            with src.open("r", encoding="utf-8-sig", newline="") as fh:
                for row in csv.DictReader(fh):
                    sku = (row.get("sku") or row.get("variant_sku") or "").strip()
                    if not sku:
                        continue
                    rows.append(
                        {
                            "sku": sku,
                            "product_type": (row.get("product_type") or "").strip(),
                            "product_name": (row.get("product_name") or "").strip(),
                            "variant_title": (row.get("variant_title") or "").strip(),
                        }
                    )
            return rows

        return get_all_variant_policy_inputs()

    def handle(self, *args: Any, **options: Any) -> None:
        out_dir = Path(options["output_dir"])
        out_dir.mkdir(parents=True, exist_ok=True)
        wh_code: str = options["warehouse_code"]
        sku_rows = self._load_sku_rows(options["product_master"])

        if not sku_rows:
            raise CommandError("No SKUs found to generate review CSVs.")

        # 1. sku_policy_review.csv
        policy_path = out_dir / "sku_policy_review.csv"
        with policy_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(
                [
                    "variant_sku",
                    "product_name",
                    "variant_title",
                    "product_type",
                    "warehouse_code",
                    "recommended_location_code",
                    "recommended_stock_policy_code",
                    "requires_batch_tracking",
                    "requires_serial_tracking",
                    "ops_approved",
                ]
            )
            for item in sku_rows:
                ptype = item["product_type"]
                policy_code, loc_code = PRODUCT_TYPE_POLICY_MAP.get(
                    ptype, ("ready-stock", "RECV")
                )
                writer.writerow(
                    [
                        item["sku"],
                        item["product_name"],
                        item["variant_title"],
                        ptype,
                        wh_code,
                        loc_code,
                        policy_code,
                        "true" if policy_code == "batch-tracked" else "false",
                        "true" if policy_code == "serial-tracked" else "false",
                        "false",
                    ]
                )

        # 2. inventory_levels.csv (quantity_on_hand=0 placeholder for physical count entry)
        levels_path = out_dir / "inventory_levels.csv"
        with levels_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(
                [
                    "variant_sku",
                    "warehouse_code",
                    "location_code",
                    "stock_policy_code",
                    "quantity_on_hand",
                    "idempotency_key",
                ]
            )
            for item in sku_rows:
                policy_code, loc_code = PRODUCT_TYPE_POLICY_MAP.get(
                    item["product_type"], ("ready-stock", "RECV")
                )
                writer.writerow(
                    [
                        item["sku"],
                        wh_code,
                        loc_code,
                        policy_code,
                        "0",
                        f"open-{wh_code}-{loc_code}-{item['sku']}",
                    ]
                )

        # 3. reorder_rules.csv (inactive until operations fills thresholds)
        reorder_path = out_dir / "reorder_rules.csv"
        with reorder_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(
                [
                    "variant_sku",
                    "warehouse_code",
                    "minimum_stock",
                    "maximum_stock",
                    "reorder_point",
                    "reorder_quantity",
                    "safety_stock",
                    "lead_time_days",
                    "preferred_supplier_code",
                    "auto_replenishment_enabled",
                    "is_active",
                ]
            )
            for item in sku_rows:
                writer.writerow(
                    [
                        item["sku"],
                        wh_code,
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "false",
                        "false",
                    ]
                )

        # 4. supplier_products.csv (blank supplier & cost columns for procurement entry)
        sup_prod_path = out_dir / "supplier_products.csv"
        with sup_prod_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(
                [
                    "supplier_code",
                    "variant_sku",
                    "supplier_sku",
                    "procurement_price",
                    "currency_code",
                    "minimum_order_quantity",
                    "lead_time_days",
                    "is_preferred",
                    "is_active",
                ]
            )
            for item in sku_rows:
                writer.writerow(
                    ["", item["sku"], "", "", "INR", "", "", "false", "false"]
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Generated 4 review CSV files for {len(sku_rows)} SKUs in {out_dir}"
            )
        )

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.attribute_csv import VALID_ATTRIBUTE_CSV_TYPES, import_attribute_csv_text
from catalog.models import (
    AttributeDefinition,
    AttributeGroup,
    AttributeOption,
    AttributeValue,
    ProductTypeAttribute,
    VariantAttributeValue,
)


class Command(BaseCommand):
    help = "Import or export dynamic attribute metadata and values via CSV."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--type",
            required=True,
            choices=sorted(VALID_ATTRIBUTE_CSV_TYPES),
            help="Target dataset type to import or export.",
        )
        parser.add_argument(
            "--file",
            default="",
            help="Path to the CSV file (required for import; optional for --export).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate all rows inside a rolled-back transaction without persisting.",
        )
        parser.add_argument(
            "--overwrite-empty",
            action="store_true",
            help="Delete existing attribute values when the CSV value cell is blank.",
        )
        parser.add_argument(
            "--export",
            action="store_true",
            help="Export existing records of --type to CSV instead of importing.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        dataset_type: str = options["type"]
        file_path: str = options["file"]
        dry_run: bool = options["dry_run"]
        overwrite_empty: bool = options["overwrite_empty"]
        do_export: bool = options["export"]

        if do_export:
            csv_text = self._export_csv(dataset_type)
            if file_path:
                Path(file_path).write_text(csv_text, encoding="utf-8")
                self.stdout.write(self.style.SUCCESS(f"Exported {dataset_type} to {file_path}"))
            else:
                self.stdout.write(csv_text)
            return

        if not file_path:
            raise CommandError("--file is required when importing.")
        path = Path(file_path)
        if not path.exists():
            raise CommandError(f"File not found: {file_path}")

        content = path.read_text(encoding="utf-8-sig")
        with transaction.atomic():
            processed, errors = import_attribute_csv_text(
                dataset_type, content, overwrite_empty=overwrite_empty
            )
            if dry_run:
                transaction.set_rollback(True)

        for err in errors:
            self.stderr.write(self.style.WARNING(err))

        mode_label = "DRY-RUN validated" if dry_run else "Imported"
        self.stdout.write(
            self.style.SUCCESS(
                f"{mode_label} {processed} {dataset_type} row(s) with {len(errors)} error(s)."
            )
        )
        if errors and dry_run:
            raise CommandError("Dry-run completed with validation errors.")

    def _export_csv(self, dataset_type: str) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf)

        if dataset_type == "groups":
            writer.writerow(["code", "name", "description", "position", "is_active"])
            for g in AttributeGroup.objects.order_by("position", "name"):
                writer.writerow([g.code, g.name, g.description, g.position, g.is_active])
        elif dataset_type == "definitions":
            writer.writerow(
                [
                    "code",
                    "name",
                    "group_code",
                    "description",
                    "data_type",
                    "unit",
                    "default_value",
                    "validation_rules",
                    "is_filterable",
                    "is_searchable",
                    "is_comparable",
                    "is_variant_attribute",
                    "is_visible",
                    "is_active",
                    "position",
                ]
            )
            for d in AttributeDefinition.objects.select_related("group").order_by(
                "position", "code"
            ):
                writer.writerow(
                    [
                        d.code,
                        d.name,
                        d.group.code if d.group else "",
                        d.description,
                        d.data_type,
                        d.unit,
                        d.default_value,
                        json.dumps(d.validation_rules or {}),
                        d.is_filterable,
                        d.is_searchable,
                        d.is_comparable,
                        d.is_variant_attribute,
                        d.is_visible,
                        d.is_active,
                        d.position,
                    ]
                )
        elif dataset_type == "options":
            writer.writerow(
                ["attribute_code", "code", "label", "value", "colour_hex", "position", "is_active"]
            )
            for o in AttributeOption.objects.select_related("attribute").order_by(
                "attribute__code", "position"
            ):
                writer.writerow(
                    [
                        o.attribute.code,
                        o.code,
                        o.label,
                        o.value,
                        o.colour_hex,
                        o.position,
                        o.is_active,
                    ]
                )
        elif dataset_type == "mappings":
            writer.writerow(
                ["product_type", "attribute_code", "is_required", "position", "is_active"]
            )
            for m in ProductTypeAttribute.objects.select_related("attribute").order_by(
                "product_type", "position"
            ):
                writer.writerow(
                    [m.product_type, m.attribute.code, m.is_required, m.position, m.is_active]
                )
        elif dataset_type == "product_values":
            writer.writerow(["product_slug", "attribute_code", "value"])
            for av in AttributeValue.objects.select_related("product", "definition").order_by(
                "product__slug", "definition__code"
            ):
                writer.writerow([av.product.slug, av.definition.code, av.value])
        else:
            writer.writerow(["variant_sku", "attribute_code", "value"])
            for vv in VariantAttributeValue.objects.select_related("variant", "attribute").order_by(
                "variant__sku", "attribute__code"
            ):
                writer.writerow([vv.variant.sku, vv.attribute.code, vv.value])

        return buf.getvalue()

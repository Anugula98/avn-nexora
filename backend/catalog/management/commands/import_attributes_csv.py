from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.attribute_services import validate_attribute_value
from catalog.models import (
    AttributeDefinition,
    AttributeGroup,
    AttributeOption,
    AttributeValue,
    Product,
    ProductTypeAttribute,
    ProductVariant,
    VariantAttributeValue,
)

VALID_TYPES = {
    "groups",
    "definitions",
    "options",
    "mappings",
    "product_values",
    "variant_values",
}


def _parse_bool(raw: Any, default: bool = False) -> bool:
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "y"}


def _parse_int(raw: Any, default: int = 0) -> int:
    text = str(raw or "").strip()
    return int(text) if text else default


def _resolve_definition(code: str, product_type: str = "") -> AttributeDefinition | None:
    qs = AttributeDefinition.objects.filter(code=code)
    if product_type:
        match = qs.filter(product_type=product_type).first()
        if match:
            return match
    return qs.order_by("product_type").first()


class Command(BaseCommand):
    help = "Import or export dynamic attribute metadata and values via CSV."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--type",
            required=True,
            choices=sorted(VALID_TYPES),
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
        reader = csv.DictReader(io.StringIO(content))
        if not reader.fieldnames:
            raise CommandError("CSV file has no headers.")

        errors: list[str] = []
        processed = 0

        with transaction.atomic():
            for idx, row in enumerate(reader, start=2):
                try:
                    did_write = self._import_row(dataset_type, row, overwrite_empty=overwrite_empty)
                    if did_write:
                        processed += 1
                except (ValidationError, ValueError, KeyError) as exc:
                    msg = exc.messages[0] if isinstance(exc, ValidationError) else str(exc)
                    errors.append(f"Row {idx}: {msg}")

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

    def _import_row(self, dataset_type: str, row: dict[str, Any], *, overwrite_empty: bool) -> bool:
        if dataset_type == "groups":
            code = (row.get("code") or "").strip()
            name = (row.get("name") or "").strip()
            if not code or not name:
                raise ValueError("code and name are required.")
            AttributeGroup.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "description": (row.get("description") or "").strip(),
                    "position": _parse_int(row.get("position"), 0),
                    "is_active": _parse_bool(row.get("is_active"), True),
                },
            )
            return True

        if dataset_type == "definitions":
            code = (row.get("code") or "").strip()
            name = (row.get("name") or "").strip()
            if not code or not name:
                raise ValueError("code and name are required.")
            group = None
            if group_code := (row.get("group_code") or "").strip():
                group = AttributeGroup.objects.filter(code=group_code).first()
                if group is None:
                    raise ValueError(f"Unknown group_code '{group_code}'.")
            raw_rules = (row.get("validation_rules") or "{}").strip()
            rules = json.loads(raw_rules) if raw_rules else {}
            if not isinstance(rules, dict):
                raise ValueError("validation_rules must be a JSON object.")
            AttributeDefinition.objects.update_or_create(
                product_type=(row.get("product_type") or "").strip(),
                code=code,
                defaults={
                    "name": name,
                    "group": group,
                    "description": (row.get("description") or "").strip(),
                    "data_type": (
                        row.get("data_type") or AttributeDefinition.DATA_TYPE_TEXT
                    ).strip(),
                    "unit": (row.get("unit") or "").strip(),
                    "default_value": (row.get("default_value") or "").strip(),
                    "validation_rules": rules,
                    "is_filterable": _parse_bool(row.get("is_filterable"), False),
                    "is_searchable": _parse_bool(row.get("is_searchable"), False),
                    "is_comparable": _parse_bool(row.get("is_comparable"), True),
                    "is_variant_attribute": _parse_bool(row.get("is_variant_attribute"), False),
                    "is_visible": _parse_bool(row.get("is_visible"), True),
                    "is_active": _parse_bool(row.get("is_active"), True),
                    "position": _parse_int(row.get("position"), 0),
                },
            )
            return True

        if dataset_type == "options":
            attr_code = (row.get("attribute_code") or "").strip()
            code = (row.get("code") or "").strip()
            label = (row.get("label") or "").strip()
            value = (row.get("value") or label).strip()
            defn = _resolve_definition(attr_code)
            if defn is None:
                raise ValueError(f"Unknown attribute_code '{attr_code}'.")
            if not code or not label:
                raise ValueError("code and label are required.")
            AttributeOption.objects.update_or_create(
                attribute=defn,
                code=code,
                defaults={
                    "label": label,
                    "value": value,
                    "colour_hex": (row.get("colour_hex") or "").strip(),
                    "position": _parse_int(row.get("position"), 0),
                    "is_active": _parse_bool(row.get("is_active"), True),
                },
            )
            return True

        if dataset_type == "mappings":
            product_type = (row.get("product_type") or "").strip()
            attr_code = (row.get("attribute_code") or "").strip()
            defn = _resolve_definition(attr_code, product_type=product_type)
            if defn is None:
                raise ValueError(f"Unknown attribute_code '{attr_code}'.")
            if not product_type:
                raise ValueError("product_type is required.")
            ProductTypeAttribute.objects.update_or_create(
                product_type=product_type,
                attribute=defn,
                defaults={
                    "is_required": _parse_bool(row.get("is_required"), False),
                    "position": _parse_int(row.get("position"), 0),
                    "is_active": _parse_bool(row.get("is_active"), True),
                },
            )
            return True

        if dataset_type == "product_values":
            slug = (row.get("product_slug") or "").strip()
            attr_code = (row.get("attribute_code") or "").strip()
            raw_val = (row.get("value") or "").strip()
            product = Product.objects.filter(slug=slug).first()
            if product is None:
                raise ValueError(f"Unknown product_slug '{slug}'.")
            defn = _resolve_definition(attr_code, product_type=product.product_type)
            if defn is None:
                raise ValueError(f"Unknown attribute_code '{attr_code}'.")
            if not raw_val:
                if overwrite_empty:
                    AttributeValue.objects.filter(product=product, definition=defn).delete()
                    return True
                return False
            normalized = validate_attribute_value(defn, raw_val)
            AttributeValue.objects.update_or_create(
                product=product,
                definition=defn,
                defaults={"value": normalized},
            )
            return True

        # variant_values
        sku = (row.get("variant_sku") or "").strip()
        attr_code = (row.get("attribute_code") or "").strip()
        raw_val = (row.get("value") or "").strip()
        variant = ProductVariant.objects.select_related("product").filter(sku=sku).first()
        if variant is None:
            raise ValueError(f"Unknown variant_sku '{sku}'.")
        defn = _resolve_definition(attr_code, product_type=variant.product.product_type)
        if defn is None:
            raise ValueError(f"Unknown attribute_code '{attr_code}'.")
        if not raw_val:
            if overwrite_empty:
                VariantAttributeValue.objects.filter(variant=variant, attribute=defn).delete()
                return True
            return False
        normalized = validate_attribute_value(defn, raw_val)
        VariantAttributeValue.objects.update_or_create(
            variant=variant,
            attribute=defn,
            defaults={"value": normalized},
        )
        return True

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

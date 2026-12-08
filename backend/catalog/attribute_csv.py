from __future__ import annotations

import csv
import io
import json
from typing import Any

from django.core.exceptions import ValidationError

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

VALID_ATTRIBUTE_CSV_TYPES = {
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


def import_attribute_csv_row(
    dataset_type: str,
    row: dict[str, Any],
    *,
    overwrite_empty: bool = False,
) -> bool:
    """Import a single CSV dictionary row for the specified attribute dataset type."""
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


def import_attribute_csv_text(
    dataset_type: str,
    csv_text: str,
    *,
    overwrite_empty: bool = False,
) -> tuple[int, list[str]]:
    """Parse CSV text and import rows for a dynamic attribute dataset type."""
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        return 0, ["CSV file has no headers."]
    processed = 0
    errors: list[str] = []
    for idx, row in enumerate(reader, start=2):
        try:
            if import_attribute_csv_row(dataset_type, row, overwrite_empty=overwrite_empty):
                processed += 1
        except (ValidationError, ValueError, KeyError, json.JSONDecodeError) as exc:
            msg = exc.messages[0] if isinstance(exc, ValidationError) else str(exc)
            errors.append(f"Row {idx}: {msg}")
    return processed, errors

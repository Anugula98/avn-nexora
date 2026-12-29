from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db.models import Q

from catalog.models import (
    AttributeDefinition,
    AttributeValue,
    Product,
    ProductTypeAttribute,
    ProductVariant,
    VariantAttributeValue,
)

_URL_VALIDATOR = URLValidator()
_RANGE_SPLIT_RE = re.compile(r"\s*(?:\.\.|to|-)\s*", re.IGNORECASE)
_LEGACY_FILTERABLE_CODES = {
    "diameter",
    "spool_weight",
    "finish",
    "technology",
    "build_volume",
    "nozzle_size",
    "supported_materials",
    "enclosure",
}

AUTHORITATIVE_PRODUCT_FIELDS = {
    "warranty_months": "warranty_months",
    "lead_time_days": "lead_time_days",
    "min_order_quantity": "min_order_quantity",
    "weight_grams": "weight_grams",
    "dimensions_cm": "dimensions_cm",
}

AUTHORITATIVE_VARIANT_FIELDS = {
    "colour": "colour",
    "color": "colour",
    "colour_hex": "colour_hex",
    "color_hex": "colour_hex",
    "material": "material",
}


def parse_multi_select(raw: Any) -> list[str]:
    if isinstance(raw, list | tuple):
        return [str(item).strip() for item in raw if str(item).strip()]
    text = str(raw or "").strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        except json.JSONDecodeError:
            pass
    return [part.strip() for part in text.split(",") if part.strip()]


def _validate_numeric_bounds(num: Decimal, rules: dict[str, Any], name: str) -> None:
    if "min" in rules and rules["min"] is not None:
        if num < Decimal(str(rules["min"])):
            raise ValidationError(f"{name} must be >= {rules['min']}.")
    if "max" in rules and rules["max"] is not None:
        if num > Decimal(str(rules["max"])):
            raise ValidationError(f"{name} must be <= {rules['max']}.")


def validate_attribute_value(definition: AttributeDefinition, raw_value: Any) -> str:
    """Validate and normalize an attribute value according to definition.data_type and rules."""
    if raw_value is None:
        raise ValidationError(f"{definition.name} cannot be null.")

    data_type = definition.data_type
    rules = definition.validation_rules if isinstance(definition.validation_rules, dict) else {}

    if data_type == AttributeDefinition.DATA_TYPE_INTEGER:
        if isinstance(raw_value, bool):
            raise ValidationError(f"{definition.name} must be an integer.")
        text = str(raw_value).strip()
        try:
            parsed_int = int(text)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"{definition.name} must be a valid integer.") from exc
        _validate_numeric_bounds(Decimal(parsed_int), rules, definition.name)
        return str(parsed_int)

    if data_type == AttributeDefinition.DATA_TYPE_DECIMAL:
        if isinstance(raw_value, bool):
            raise ValidationError(f"{definition.name} must be a decimal number.")
        text = str(raw_value).strip()
        try:
            parsed_dec = Decimal(text)
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValidationError(f"{definition.name} must be a valid decimal.") from exc
        if not parsed_dec.is_finite():
            raise ValidationError(f"{definition.name} must be a finite number.")
        _validate_numeric_bounds(parsed_dec, rules, definition.name)
        return format(parsed_dec.normalize(), "f") if "." in text else str(parsed_dec)

    if data_type == AttributeDefinition.DATA_TYPE_BOOLEAN:
        if isinstance(raw_value, bool):
            return "true" if raw_value else "false"
        lowered = str(raw_value).strip().lower()
        if lowered in {"true", "1", "yes", "y"}:
            return "true"
        if lowered in {"false", "0", "no", "n"}:
            return "false"
        raise ValidationError(f"{definition.name} must be a boolean (true/false).")

    if data_type == AttributeDefinition.DATA_TYPE_SINGLE_SELECT:
        text = str(raw_value).strip()
        if not text:
            raise ValidationError(f"{definition.name} requires a non-empty selection.")
        options = list(definition.options.filter(is_active=True))
        if options:
            lookup: dict[str, str] = {}
            for opt in options:
                lookup[opt.value.lower()] = opt.value
                lookup[opt.code.lower()] = opt.value
                lookup[opt.label.lower()] = opt.value
            matched = lookup.get(text.lower())
            if matched is None:
                allowed = ", ".join(opt.value for opt in options)
                raise ValidationError(f"{definition.name} must be one of: {allowed}.")
            return matched
        return text

    if data_type == AttributeDefinition.DATA_TYPE_MULTI_SELECT:
        items = parse_multi_select(raw_value)
        if not items:
            raise ValidationError(f"{definition.name} requires at least one selection.")
        options = list(definition.options.filter(is_active=True))
        if options:
            lookup = {}
            for opt in options:
                lookup[opt.value.lower()] = opt.value
                lookup[opt.code.lower()] = opt.value
                lookup[opt.label.lower()] = opt.value
            normalized: list[str] = []
            for item in items:
                matched = lookup.get(item.lower())
                if matched is None:
                    allowed = ", ".join(opt.value for opt in options)
                    raise ValidationError(
                        f"Invalid option '{item}' for {definition.name}. Allowed: {allowed}."
                    )
                if matched not in normalized:
                    normalized.append(matched)
            return ", ".join(normalized)
        return ", ".join(dict.fromkeys(items))

    if data_type == AttributeDefinition.DATA_TYPE_RANGE:
        if isinstance(raw_value, dict) and "min" in raw_value and "max" in raw_value:
            low_raw, high_raw = raw_value["min"], raw_value["max"]
        else:
            parts = _RANGE_SPLIT_RE.split(str(raw_value).strip(), maxsplit=1)
            if len(parts) != 2 or not parts[0] or not parts[1]:
                raise ValidationError(
                    f"{definition.name} must be a range formatted as 'min-max'."
                )
            low_raw, high_raw = parts[0], parts[1]
        try:
            low = Decimal(str(low_raw))
            high = Decimal(str(high_raw))
        except (InvalidOperation, ValueError) as exc:
            raise ValidationError(f"{definition.name} range bounds must be numeric.") from exc
        if low > high:
            raise ValidationError(f"{definition.name} range min cannot exceed max.")
        return f"{low_raw}-{high_raw}"

    if data_type == AttributeDefinition.DATA_TYPE_JSON:
        if isinstance(raw_value, dict | list):
            return json.dumps(raw_value)
        text = str(raw_value).strip()
        try:
            parsed_json = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"{definition.name} must be valid JSON.") from exc
        return json.dumps(parsed_json)

    if data_type == AttributeDefinition.DATA_TYPE_URL:
        text = str(raw_value).strip()
        _URL_VALIDATOR(text)
        return text

    # Default: text
    text = str(raw_value).strip()
    if "min_length" in rules and len(text) < int(rules["min_length"]):
        raise ValidationError(
            f"{definition.name} must be at least {rules['min_length']} characters."
        )
    if "max_length" in rules and len(text) > int(rules["max_length"]):
        raise ValidationError(
            f"{definition.name} must be at most {rules['max_length']} characters."
        )
    if "pattern" in rules and rules["pattern"]:
        if not re.match(str(rules["pattern"]), text):
            raise ValidationError(f"{definition.name} does not match required format.")
    return text


def get_or_create_attribute_definition(
    *,
    code: str,
    name: str = "",
    product_type: str = "",
    unit: str = "",
    data_type: str = AttributeDefinition.DATA_TYPE_TEXT,
    is_required: bool = False,
) -> AttributeDefinition:
    """Resolve an existing shared or product-type definition, creating if absent."""
    definition = (
        AttributeDefinition.objects.filter(
            Q(product_type="") | Q(product_type=product_type),
            code=code,
        )
        .order_by("product_type")
        .first()
    )
    if definition is None:
        definition = AttributeDefinition.objects.create(
            product_type="",
            code=code,
            name=name or code.replace("_", " ").title(),
            unit=unit,
            data_type=data_type,
            is_filterable=code in _LEGACY_FILTERABLE_CODES,
        )
    if product_type:
        ProductTypeAttribute.objects.get_or_create(
            product_type=product_type,
            attribute=definition,
            defaults={
                "is_required": is_required,
                "position": definition.position or definition.sort_order or 0,
                "is_active": True,
            },
        )
    return definition


def _authoritative_value(
    code: str, product: Product, variant: ProductVariant | None
) -> str | None:
    if code in AUTHORITATIVE_VARIANT_FIELDS and variant is not None:
        raw = getattr(variant, AUTHORITATIVE_VARIANT_FIELDS[code], "")
        if raw not in (None, ""):
            return str(raw)
    if code in AUTHORITATIVE_PRODUCT_FIELDS:
        raw = getattr(product, AUTHORITATIVE_PRODUCT_FIELDS[code], None)
        if raw not in (None, "", 0):
            return str(raw)
    return None


def _scale(definition: AttributeDefinition) -> tuple[float | None, float | None]:
    """The lowest and highest value the attribute's rules allow, for a bar on the product page."""
    rules = definition.validation_rules if isinstance(definition.validation_rules, dict) else {}

    def bound(name: str) -> float | None:
        try:
            return float(rules[name])
        except (KeyError, TypeError, ValueError):
            return None

    return bound("min"), bound("max")


def type_attributes(product_type: str) -> list[ProductTypeAttribute]:
    return list(
        ProductTypeAttribute.objects.filter(
            product_type=product_type,
            is_active=True,
            attribute__is_active=True,
        )
        .select_related("attribute__group")
        .order_by("position", "attribute__position", "attribute__sort_order", "attribute__name")
    )


def _prefetched(record: Product | ProductVariant, name: str) -> list[Any] | None:
    found = getattr(record, "_prefetched_objects_cache", {}).get(name)
    return None if found is None else list(found)


def resolve_loaded_attributes(
    product: Product,
    variant: ProductVariant | None,
    type_mappings: list[ProductTypeAttribute],
) -> list[dict[str, Any]]:
    """``resolve_product_attributes`` for a page whose view has prefetched all the values.

    One product page needs this once per colour; without the loaded values each colour would
    ask the database three times.
    """
    product_values = _prefetched(product, "attributes")
    variant_values = [] if variant is None else _prefetched(variant, "attribute_values")
    if product_values is None or variant_values is None:
        return resolve_product_attributes(product, variant)
    return _resolve(
        product,
        variant,
        type_mappings,
        {av.definition_id: av for av in product_values},
        {vv.attribute_id: vv for vv in variant_values},
    )


def resolve_product_attributes(
    product: Product,
    variant: ProductVariant | None = None,
) -> list[dict[str, Any]]:
    """Resolve attributes for a product and optional variant with inheritance."""
    product_values = {
        av.definition_id: av
        for av in AttributeValue.objects.filter(product=product)
        .select_related("definition__group")
        .order_by("definition__position", "definition__sort_order", "definition__name")
    }
    variant_values: dict[int, VariantAttributeValue] = {}
    if variant is not None:
        variant_values = {
            vv.attribute_id: vv
            for vv in VariantAttributeValue.objects.filter(variant=variant).select_related(
                "attribute__group"
            )
        }
    return _resolve(
        product, variant, type_attributes(product.product_type), product_values, variant_values
    )


def _resolve(
    product: Product,
    variant: ProductVariant | None,
    type_mappings: list[ProductTypeAttribute],
    product_values: dict[int, AttributeValue],
    variant_values: dict[int, VariantAttributeValue],
) -> list[dict[str, Any]]:
    ordered_defs: list[tuple[AttributeDefinition, int, bool]] = []
    seen_ids: set[int] = set()
    for mapping in type_mappings:
        seen_ids.add(mapping.attribute_id)
        ordered_defs.append((mapping.attribute, mapping.position, mapping.is_required))

    for av in product_values.values():
        if av.definition_id not in seen_ids and av.definition.is_active:
            seen_ids.add(av.definition_id)
            ordered_defs.append(
                (av.definition, av.definition.position or av.definition.sort_order, False)
            )

    for vv in variant_values.values():
        if vv.attribute_id not in seen_ids and vv.attribute.is_active:
            seen_ids.add(vv.attribute_id)
            ordered_defs.append(
                (vv.attribute, vv.attribute.position or vv.attribute.sort_order, False)
            )

    resolved: list[dict[str, Any]] = []
    for defn, map_pos, is_required in ordered_defs:
        source = ""
        value: str | None = None
        if defn.pk in variant_values:
            value = variant_values[defn.pk].value
            source = "variant"
        elif defn.pk in product_values:
            value = product_values[defn.pk].value
            source = "product"
        else:
            auth_val = _authoritative_value(defn.code, product, variant)
            if auth_val is not None:
                value = auth_val
                source = "authoritative"
            elif defn.default_value:
                value = defn.default_value
                source = "default"

        if value in (None, ""):
            continue

        group = defn.group
        scale_min, scale_max = _scale(defn)
        resolved.append(
            {
                "code": defn.code,
                "name": defn.name,
                "value": value,
                "unit": defn.unit,
                "data_type": defn.data_type,
                "group_code": group.code if group else "technical-specifications",
                "group_name": group.name if group else "Technical Specifications",
                "group_position": group.position if group else 20,
                "position": map_pos,
                "is_required": is_required,
                "is_filterable": defn.is_filterable,
                "is_searchable": defn.is_searchable,
                "is_comparable": defn.is_comparable,
                "is_variant_attribute": defn.is_variant_attribute,
                "is_visible": defn.is_visible,
                "scale_min": scale_min,
                "scale_max": scale_max,
                "source": source,
            }
        )

    return resolved


def group_resolved_attributes(
    resolved: list[dict[str, Any]],
    *,
    include_hidden: bool = False,
) -> list[dict[str, Any]]:
    """Group resolved attribute entries by AttributeGroup position and name."""
    groups: dict[str, dict[str, Any]] = {}
    for item in resolved:
        if not include_hidden and not item.get("is_visible", True):
            continue
        gcode = str(item.get("group_code") or "technical-specifications")
        if gcode not in groups:
            groups[gcode] = {
                "code": gcode,
                "name": str(item.get("group_name") or "Technical Specifications"),
                "position": int(item.get("group_position", 20)),
                "attributes": [],
            }
        groups[gcode]["attributes"].append(item)

    return sorted(groups.values(), key=lambda g: (g["position"], g["name"]))


def validate_required_attributes(product: Product) -> None:
    """Validate that all required attributes for product.product_type have values."""
    required_mappings = list(
        ProductTypeAttribute.objects.filter(
            product_type=product.product_type,
            is_required=True,
            is_active=True,
            attribute__is_active=True,
        ).select_related("attribute")
    )
    if not required_mappings:
        return

    variants = list(product.variants.filter(is_active=True))
    first_variant = variants[0] if variants else None
    resolved_codes = {
        entry["code"] for entry in resolve_product_attributes(product, first_variant)
    }

    missing = [
        m.attribute.name
        for m in required_mappings
        if m.attribute.code not in resolved_codes
    ]
    if missing:
        raise ValidationError(
            f"Missing required attributes for {product.product_type}: {', '.join(missing)}."
        )


def get_dynamic_attribute_facets(
    product_type: str = "",
    category_slug: str = "",
) -> dict[str, Any]:
    """Build dynamic filter definitions, options, and numeric bounds for storefront."""
    defs_qs = AttributeDefinition.objects.filter(
        Q(is_filterable=True) | Q(code__in=_LEGACY_FILTERABLE_CODES),
        is_active=True,
    ).prefetch_related("options")
    if product_type:
        mapped_ids = ProductTypeAttribute.objects.filter(
            product_type=product_type, is_active=True
        ).values_list("attribute_id", flat=True)
        defs_qs = defs_qs.filter(Q(pk__in=mapped_ids) | Q(product_type=product_type))

    val_qs = AttributeValue.objects.filter(product__is_active=True)
    if product_type:
        val_qs = val_qs.filter(product__product_type=product_type)
    if category_slug:
        val_qs = val_qs.filter(
            Q(product__category__slug=category_slug)
            | Q(product__category__parent__slug=category_slug)
        )

    values_by_code: dict[str, set[str]] = {}
    for row in val_qs.values("definition__code", "value"):
        code = row["definition__code"]
        val = str(row["value"] or "").strip()
        if val:
            values_by_code.setdefault(code, set()).add(val)

    legacy_flat: dict[str, list[str]] = {}
    rich_facets: list[dict[str, Any]] = []

    for defn in defs_qs.order_by("position", "sort_order", "name"):
        distinct_vals = sorted(values_by_code.get(defn.code, set()))
        options = [
            {
                "code": opt.code,
                "label": opt.label,
                "value": opt.value,
                "colour_hex": opt.colour_hex,
            }
            for opt in defn.options.all()
            if opt.is_active
        ]
        if not distinct_vals and not options:
            continue

        legacy_flat[defn.code] = distinct_vals or [o["value"] for o in options]
        facet_entry: dict[str, Any] = {
            "code": defn.code,
            "name": defn.name,
            "unit": defn.unit,
            "data_type": defn.data_type,
            "values": legacy_flat[defn.code],
            "options": options,
        }
        if defn.data_type in (
            AttributeDefinition.DATA_TYPE_INTEGER,
            AttributeDefinition.DATA_TYPE_DECIMAL,
        ):
            numeric_vals: list[float] = []
            for v in distinct_vals:
                try:
                    numeric_vals.append(float(v))
                except ValueError:
                    continue
            if numeric_vals:
                facet_entry["min"] = min(numeric_vals)
                facet_entry["max"] = max(numeric_vals)
        rich_facets.append(facet_entry)

    return {"legacy": legacy_flat, "rich": rich_facets}

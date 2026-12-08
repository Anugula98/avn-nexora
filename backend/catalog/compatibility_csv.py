from __future__ import annotations

import csv
import io
import json
from typing import Any

from django.core.exceptions import ValidationError
from django.utils import timezone

from catalog.compatibility_services import (
    invalidate_compatibility_cache,
    validate_rule_conditions,
)
from catalog.models import (
    CompatibilityRule,
    CompatibilityType,
    Product,
    ProductCompatibility,
    ProductVariant,
    VariantCompatibility,
    VerificationStatusChoices,
)

VALID_COMPAT_CSV_TYPES = {
    "types",
    "product_compatibilities",
    "variant_compatibilities",
    "rules",
}


def _parse_bool(raw: Any, default: bool = False) -> bool:
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "y"}


def _parse_int(raw: Any, default: int = 100) -> int:
    text = str(raw or "").strip()
    return int(text) if text else default


def _parse_verification(raw_status: Any) -> str:
    val = (str(raw_status or "").strip().lower()) or VerificationStatusChoices.PENDING
    valid = {c[0] for c in VerificationStatusChoices.choices}
    if val not in valid:
        raise ValueError(f"Invalid verification_status '{val}'. Allowed: {sorted(valid)}.")
    return val


def import_compatibility_csv_row(dataset_type: str, row: dict[str, Any]) -> bool:
    """Import one row for types, product_compatibilities, variant_compatibilities, or rules."""
    if dataset_type == "types":
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        if not code or not name:
            raise ValueError("code and name are required.")
        CompatibilityType.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "description": (row.get("description") or "").strip(),
                "is_symmetric": _parse_bool(row.get("is_symmetric"), False),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "product_compatibilities":
        src_slug = (row.get("source_product_slug") or "").strip()
        tgt_slug = (row.get("target_product_slug") or "").strip()
        type_code = (row.get("compatibility_type_code") or "compatible_with").strip()
        src = Product.objects.filter(slug=src_slug).first()
        tgt = Product.objects.filter(slug=tgt_slug).first()
        if src is None:
            raise ValueError(f"Unknown source_product_slug '{src_slug}'.")
        if tgt is None:
            raise ValueError(f"Unknown target_product_slug '{tgt_slug}'.")
        if src.pk == tgt.pk:
            raise ValueError("Self-referencing compatibility is not allowed.")
        ctype = CompatibilityType.objects.filter(code=type_code).first()
        if ctype is None:
            raise ValueError(f"Unknown compatibility_type_code '{type_code}'.")
        v_status = _parse_verification(row.get("verification_status"))
        v_source = (row.get("verification_source") or "").strip()
        # Never automatically activate unverified compatibility records
        requested_active = _parse_bool(row.get("is_active"), False)
        is_active = requested_active and (v_status == VerificationStatusChoices.VERIFIED)
        ProductCompatibility.objects.update_or_create(
            source_product=src,
            target_product=tgt,
            compatibility_type=ctype,
            defaults={
                "notes": (row.get("notes") or "").strip(),
                "verification_status": v_status,
                "verification_source": v_source,
                "verified_at": timezone.now()
                if v_status == VerificationStatusChoices.VERIFIED
                else None,
                "is_active": is_active,
            },
        )
        return True

    if dataset_type == "variant_compatibilities":
        src_sku = (row.get("source_variant_sku") or "").strip()
        tgt_sku = (row.get("target_variant_sku") or "").strip()
        type_code = (row.get("compatibility_type_code") or "compatible_with").strip()
        src_v = ProductVariant.objects.filter(sku=src_sku).first()
        tgt_v = ProductVariant.objects.filter(sku=tgt_sku).first()
        if src_v is None:
            raise ValueError(f"Unknown source_variant_sku '{src_sku}'.")
        if tgt_v is None:
            raise ValueError(f"Unknown target_variant_sku '{tgt_sku}'.")
        if src_v.pk == tgt_v.pk:
            raise ValueError("Self-referencing variant compatibility is not allowed.")
        ctype = CompatibilityType.objects.filter(code=type_code).first()
        if ctype is None:
            raise ValueError(f"Unknown compatibility_type_code '{type_code}'.")
        v_status = _parse_verification(row.get("verification_status"))
        v_source = (row.get("verification_source") or "").strip()
        requested_active = _parse_bool(row.get("is_active"), False)
        is_active = requested_active and (v_status == VerificationStatusChoices.VERIFIED)
        VariantCompatibility.objects.update_or_create(
            source_variant=src_v,
            target_variant=tgt_v,
            compatibility_type=ctype,
            defaults={
                "notes": (row.get("notes") or "").strip(),
                "verification_status": v_status,
                "verification_source": v_source,
                "verified_at": timezone.now()
                if v_status == VerificationStatusChoices.VERIFIED
                else None,
                "is_active": is_active,
            },
        )
        return True

    # rules
    code = (row.get("code") or "").strip()
    name = (row.get("name") or "").strip()
    src_pt = (row.get("source_product_type") or "").strip()
    tgt_pt = (row.get("target_product_type") or "").strip()
    type_code = (row.get("compatibility_type_code") or "compatible_with").strip()
    valid_pts = {c[0] for c in Product.PRODUCT_TYPES}
    if src_pt not in valid_pts or tgt_pt not in valid_pts:
        raise ValueError(f"Invalid product type pair '{src_pt}' -> '{tgt_pt}'.")
    ctype = CompatibilityType.objects.filter(code=type_code).first()
    if ctype is None:
        raise ValueError(f"Unknown compatibility_type_code '{type_code}'.")
    if not code or not name:
        raise ValueError("code and name are required.")
    raw_cond = (row.get("conditions") or "").strip()
    conditions = validate_rule_conditions(json.loads(raw_cond))
    CompatibilityRule.objects.update_or_create(
        code=code,
        defaults={
            "name": name,
            "description": (row.get("description") or "").strip(),
            "source_product_type": src_pt,
            "target_product_type": tgt_pt,
            "compatibility_type": ctype,
            "conditions": conditions,
            "priority": _parse_int(row.get("priority"), 100),
            "is_active": _parse_bool(row.get("is_active"), True),
        },
    )
    return True


def import_compatibility_csv_text(dataset_type: str, csv_text: str) -> tuple[int, list[str]]:
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        return 0, ["CSV file has no headers."]
    processed = 0
    errors: list[str] = []
    for idx, row in enumerate(reader, start=2):
        try:
            if import_compatibility_csv_row(dataset_type, row):
                processed += 1
        except (ValidationError, ValueError, KeyError, json.JSONDecodeError) as exc:
            msg = exc.messages[0] if isinstance(exc, ValidationError) else str(exc)
            errors.append(f"Row {idx}: {msg}")
    if processed:
        invalidate_compatibility_cache()
    return processed, errors


def export_compatibility_csv_text(dataset_type: str) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    if dataset_type == "types":
        writer.writerow(["code", "name", "description", "is_symmetric", "is_active"])
        for t in CompatibilityType.objects.order_by("name"):
            writer.writerow([t.code, t.name, t.description, t.is_symmetric, t.is_active])
    elif dataset_type == "product_compatibilities":
        writer.writerow(
            [
                "source_product_slug",
                "target_product_slug",
                "compatibility_type_code",
                "verification_status",
                "verification_source",
                "notes",
                "is_active",
            ]
        )
        for pc in ProductCompatibility.objects.select_related(
            "source_product", "target_product", "compatibility_type"
        ):
            writer.writerow(
                [
                    pc.source_product.slug,
                    pc.target_product.slug,
                    pc.compatibility_type.code if pc.compatibility_type else "compatible_with",
                    pc.verification_status,
                    pc.verification_source,
                    pc.notes,
                    pc.is_active,
                ]
            )
    elif dataset_type == "variant_compatibilities":
        writer.writerow(
            [
                "source_variant_sku",
                "target_variant_sku",
                "compatibility_type_code",
                "verification_status",
                "verification_source",
                "notes",
                "is_active",
            ]
        )
        for vc in VariantCompatibility.objects.select_related(
            "source_variant", "target_variant", "compatibility_type"
        ):
            writer.writerow(
                [
                    vc.source_variant.sku,
                    vc.target_variant.sku,
                    vc.compatibility_type.code,
                    vc.verification_status,
                    vc.verification_source,
                    vc.notes,
                    vc.is_active,
                ]
            )
    else:
        writer.writerow(
            [
                "code",
                "name",
                "description",
                "source_product_type",
                "target_product_type",
                "compatibility_type_code",
                "conditions",
                "priority",
                "is_active",
            ]
        )
        for r in CompatibilityRule.objects.select_related("compatibility_type").order_by(
            "priority", "code"
        ):
            writer.writerow(
                [
                    r.code,
                    r.name,
                    r.description,
                    r.source_product_type,
                    r.target_product_type,
                    r.compatibility_type.code,
                    json.dumps(r.conditions),
                    r.priority,
                    r.is_active,
                ]
            )
    return buf.getvalue()

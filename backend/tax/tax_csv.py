from __future__ import annotations

import csv
import io
import json
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ValidationError

from catalog.models import Product, ProductVariant
from tax.models import (
    HSNCode,
    ProductTaxMapping,
    SACCode,
    TaxCategory,
    TaxJurisdiction,
    TaxRate,
    TaxRule,
    TaxVerificationStatus,
    VariantTaxMapping,
)
from tax.services import invalidate_tax_cache

VALID_TAX_CSV_TYPES = {
    "categories",
    "rates",
    "hsn",
    "sac",
    "jurisdictions",
    "rules",
    "product_mappings",
    "variant_mappings",
}


def _parse_bool(raw: Any, default: bool = False) -> bool:
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "y"}


def _parse_date(raw: Any, required: bool = False) -> date | None:
    text = str(raw or "").strip()
    if not text:
        if required:
            raise ValueError("Date value is required (YYYY-MM-DD).")
        return None
    return date.fromisoformat(text)


def _parse_decimal(raw: Any, default: str = "0.00") -> Decimal:
    text = str(raw or "").strip() or default
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal '{text}'.") from exc


def _parse_verification(raw: Any) -> str:
    val = str(raw or "").strip().lower() or TaxVerificationStatus.PENDING
    valid = {c[0] for c in TaxVerificationStatus.choices}
    if val not in valid:
        raise ValueError(f"Invalid verification_status '{val}'. Allowed: {sorted(valid)}.")
    return val


def import_tax_csv_row(dataset_type: str, row: dict[str, Any]) -> bool:
    if dataset_type == "categories":
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        if not code or not name:
            raise ValueError("code and name are required.")
        TaxCategory.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "description": (row.get("description") or "").strip(),
                "tax_treatment": (row.get("tax_treatment") or "taxable").strip(),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "rates":
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        cat_code = (row.get("tax_category_code") or "").strip()
        cat = TaxCategory.objects.filter(code=cat_code).first()
        if cat is None:
            raise ValueError(f"Unknown tax_category_code '{cat_code}'.")
        v_status = _parse_verification(row.get("verification_status"))
        req_active = _parse_bool(row.get("is_active"), False)
        is_active = req_active and (v_status == TaxVerificationStatus.VERIFIED)
        TaxRate.objects.update_or_create(
            code=code,
            defaults={
                "name": name or code,
                "tax_category": cat,
                "gst_rate": _parse_decimal(row.get("gst_rate")),
                "cgst_rate": _parse_decimal(row.get("cgst_rate")),
                "sgst_rate": _parse_decimal(row.get("sgst_rate")),
                "utgst_rate": _parse_decimal(row.get("utgst_rate")),
                "igst_rate": _parse_decimal(row.get("igst_rate")),
                "cess_rate": _parse_decimal(row.get("cess_rate")),
                "effective_from": _parse_date(row.get("effective_from"), required=True),
                "effective_to": _parse_date(row.get("effective_to"), required=False),
                "notification_reference": (row.get("notification_reference") or "").strip(),
                "source_url": (row.get("source_url") or "").strip(),
                "verification_status": v_status,
                "is_active": is_active,
            },
        )
        return True

    if dataset_type in {"hsn", "sac"}:
        code = (row.get("code") or "").strip()
        cat_code = (row.get("tax_category_code") or "").strip()
        cat = TaxCategory.objects.filter(code=cat_code).first()
        if cat is None:
            raise ValueError(f"Unknown tax_category_code '{cat_code}'.")
        v_status = _parse_verification(row.get("verification_status"))
        req_active = _parse_bool(row.get("is_active"), False)
        is_active = req_active and (v_status == TaxVerificationStatus.VERIFIED)
        model_cls: type[HSNCode] | type[SACCode] = HSNCode if dataset_type == "hsn" else SACCode
        model_cls.objects.update_or_create(
            code=code,
            defaults={
                "description": (row.get("description") or "").strip(),
                "tax_category": cat,
                "effective_from": _parse_date(row.get("effective_from"), required=True),
                "effective_to": _parse_date(row.get("effective_to"), required=False),
                "source_reference": (row.get("source_reference") or "").strip(),
                "verification_status": v_status,
                "is_active": is_active,
            },
        )
        return True

    if dataset_type == "jurisdictions":
        state_code = (row.get("state_code") or "").strip()
        state_name = (row.get("state_name") or "").strip()
        if not state_code or not state_name:
            raise ValueError("state_code and state_name are required.")
        TaxJurisdiction.objects.update_or_create(
            state_code=state_code,
            defaults={
                "country_code": (row.get("country_code") or "IN").strip().upper(),
                "state_name": state_name,
                "jurisdiction_type": (row.get("jurisdiction_type") or "state").strip(),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "rules":
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        if not code or not name:
            raise ValueError("code and name are required.")
        conditions = json.loads((row.get("conditions") or "{}").strip() or "{}")
        TaxRule.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "description": (row.get("description") or "").strip(),
                "priority": int((row.get("priority") or "100").strip()),
                "conditions": conditions,
                "tax_treatment": (row.get("tax_treatment") or "taxable").strip(),
                "effective_from": _parse_date(row.get("effective_from"), required=True),
                "effective_to": _parse_date(row.get("effective_to"), required=False),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "product_mappings":
        slug = (row.get("product_slug") or "").strip()
        product = Product.objects.filter(slug=slug).first()
        if product is None:
            raise ValueError(f"Unknown product_slug '{slug}'.")
        cat = TaxCategory.objects.filter(code=(row.get("tax_category_code") or "").strip()).first()
        if cat is None:
            raise ValueError("Unknown tax_category_code.")
        hsn = None
        if h_code := (row.get("hsn_code") or "").strip():
            hsn = HSNCode.objects.filter(code=h_code).first()
            if hsn is None:
                raise ValueError(f"Unknown hsn_code '{h_code}'.")
        sac = None
        if s_code := (row.get("sac_code") or "").strip():
            sac = SACCode.objects.filter(code=s_code).first()
            if sac is None:
                raise ValueError(f"Unknown sac_code '{s_code}'.")
        eff_from = _parse_date(row.get("effective_from"), required=True)
        assert eff_from is not None
        existing_verified = ProductTaxMapping.objects.filter(
            product=product,
            effective_from=eff_from,
            verification_status=TaxVerificationStatus.VERIFIED,
            is_active=True,
        ).exists()
        if existing_verified:
            raise ValueError(
                f"Product '{slug}' already has a verified active mapping for {eff_from}."
            )
        v_status = _parse_verification(row.get("verification_status"))
        req_active = _parse_bool(row.get("is_active"), False)
        ProductTaxMapping.objects.update_or_create(
            product=product,
            effective_from=eff_from,
            defaults={
                "hsn_code": hsn,
                "sac_code": sac,
                "tax_category": cat,
                "price_includes_tax": _parse_bool(row.get("price_includes_tax"), True),
                "effective_to": _parse_date(row.get("effective_to"), required=False),
                "verification_status": v_status,
                "is_active": req_active and (v_status == TaxVerificationStatus.VERIFIED),
            },
        )
        return True

    # variant_mappings
    sku = (row.get("variant_sku") or "").strip()
    variant = ProductVariant.objects.select_related("product").filter(sku=sku).first()
    if variant is None:
        raise ValueError(f"Unknown variant_sku '{sku}'.")
    cat = TaxCategory.objects.filter(code=(row.get("tax_category_code") or "").strip()).first()
    if cat is None:
        raise ValueError("Unknown tax_category_code.")
    hsn = None
    if h_code := (row.get("hsn_code") or "").strip():
        hsn = HSNCode.objects.filter(code=h_code).first()
        if hsn is None:
            raise ValueError(f"Unknown hsn_code '{h_code}'.")
    sac = None
    if s_code := (row.get("sac_code") or "").strip():
        sac = SACCode.objects.filter(code=s_code).first()
        if sac is None:
            raise ValueError(f"Unknown sac_code '{s_code}'.")
    eff_from = _parse_date(row.get("effective_from"), required=True)
    assert eff_from is not None
    existing_verified = VariantTaxMapping.objects.filter(
        variant=variant,
        effective_from=eff_from,
        verification_status=TaxVerificationStatus.VERIFIED,
        is_active=True,
    ).exists()
    if existing_verified:
        raise ValueError(
            f"Variant '{sku}' already has a verified active mapping for {eff_from}."
        )
    v_status = _parse_verification(row.get("verification_status"))
    req_active = _parse_bool(row.get("is_active"), False)
    VariantTaxMapping.objects.update_or_create(
        variant=variant,
        effective_from=eff_from,
        defaults={
            "hsn_code": hsn,
            "sac_code": sac,
            "tax_category": cat,
            "price_includes_tax": _parse_bool(row.get("price_includes_tax"), True),
            "effective_to": _parse_date(row.get("effective_to"), required=False),
            "verification_status": v_status,
            "is_active": req_active and (v_status == TaxVerificationStatus.VERIFIED),
        },
    )
    return True


def import_tax_csv_text(dataset_type: str, csv_text: str) -> tuple[int, list[str]]:
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        return 0, ["CSV file has no headers."]
    processed = 0
    errors: list[str] = []
    for idx, row in enumerate(reader, start=2):
        try:
            if import_tax_csv_row(dataset_type, row):
                processed += 1
        except (ValidationError, ValueError, KeyError, json.JSONDecodeError) as exc:
            msg = exc.messages[0] if isinstance(exc, ValidationError) else str(exc)
            errors.append(f"Row {idx}: {msg}")
    if processed:
        invalidate_tax_cache()
    return processed, errors


def export_tax_csv_text(dataset_type: str) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    if dataset_type == "categories":
        writer.writerow(["code", "name", "description", "tax_treatment", "is_active"])
        for c in TaxCategory.objects.all():
            writer.writerow([c.code, c.name, c.description, c.tax_treatment, c.is_active])
    elif dataset_type == "rates":
        writer.writerow(
            [
                "code",
                "name",
                "tax_category_code",
                "gst_rate",
                "cgst_rate",
                "sgst_rate",
                "utgst_rate",
                "igst_rate",
                "cess_rate",
                "effective_from",
                "effective_to",
                "notification_reference",
                "source_url",
                "verification_status",
                "is_active",
            ]
        )
        for r in TaxRate.objects.select_related("tax_category"):
            writer.writerow(
                [
                    r.code,
                    r.name,
                    r.tax_category.code,
                    r.gst_rate,
                    r.cgst_rate,
                    r.sgst_rate,
                    r.utgst_rate,
                    r.igst_rate,
                    r.cess_rate,
                    r.effective_from,
                    r.effective_to or "",
                    r.notification_reference,
                    r.source_url,
                    r.verification_status,
                    r.is_active,
                ]
            )
    elif dataset_type in {"hsn", "sac"}:
        writer.writerow(
            [
                "code",
                "description",
                "tax_category_code",
                "effective_from",
                "effective_to",
                "source_reference",
                "verification_status",
                "is_active",
            ]
        )
        qs = (HSNCode if dataset_type == "hsn" else SACCode).objects.select_related("tax_category")
        for obj in qs:
            writer.writerow(
                [
                    obj.code,
                    obj.description,
                    obj.tax_category.code,
                    obj.effective_from,
                    obj.effective_to or "",
                    obj.source_reference,
                    obj.verification_status,
                    obj.is_active,
                ]
            )
    elif dataset_type == "jurisdictions":
        writer.writerow(
            ["country_code", "state_code", "state_name", "jurisdiction_type", "is_active"]
        )
        for j in TaxJurisdiction.objects.all():
            writer.writerow(
                [j.country_code, j.state_code, j.state_name, j.jurisdiction_type, j.is_active]
            )
    elif dataset_type == "rules":
        writer.writerow(
            [
                "code",
                "name",
                "description",
                "priority",
                "conditions",
                "tax_treatment",
                "effective_from",
                "effective_to",
                "is_active",
            ]
        )
        for rule in TaxRule.objects.all():
            writer.writerow(
                [
                    rule.code,
                    rule.name,
                    rule.description,
                    rule.priority,
                    json.dumps(rule.conditions),
                    rule.tax_treatment,
                    rule.effective_from,
                    rule.effective_to or "",
                    rule.is_active,
                ]
            )
    elif dataset_type == "product_mappings":
        writer.writerow(
            [
                "product_slug",
                "hsn_code",
                "sac_code",
                "tax_category_code",
                "price_includes_tax",
                "effective_from",
                "effective_to",
                "verification_status",
                "is_active",
            ]
        )
        for pm in ProductTaxMapping.objects.select_related(
            "product", "hsn_code", "sac_code", "tax_category"
        ):
            writer.writerow(
                [
                    pm.product.slug,
                    pm.hsn_code.code if pm.hsn_code else "",
                    pm.sac_code.code if pm.sac_code else "",
                    pm.tax_category.code,
                    pm.price_includes_tax,
                    pm.effective_from,
                    pm.effective_to or "",
                    pm.verification_status,
                    pm.is_active,
                ]
            )
    else:
        writer.writerow(
            [
                "variant_sku",
                "hsn_code",
                "sac_code",
                "tax_category_code",
                "price_includes_tax",
                "effective_from",
                "effective_to",
                "verification_status",
                "is_active",
            ]
        )
        for vm in VariantTaxMapping.objects.select_related(
            "variant", "hsn_code", "sac_code", "tax_category"
        ):
            writer.writerow(
                [
                    vm.variant.sku,
                    vm.hsn_code.code if vm.hsn_code else "",
                    vm.sac_code.code if vm.sac_code else "",
                    vm.tax_category.code,
                    vm.price_includes_tax,
                    vm.effective_from,
                    vm.effective_to or "",
                    vm.verification_status,
                    vm.is_active,
                ]
            )
    return buf.getvalue()

from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from audit.services import record_audit_event
from catalog.models import Product, ProductVariant
from tax.models import (
    JurisdictionTypeChoices,
    ProductTaxMapping,
    TaxCategory,
    TaxJurisdiction,
    TaxRate,
    TaxTreatmentChoices,
    TaxVerificationStatus,
    VariantTaxMapping,
)
from tax.states import state_key

PAISA = Decimal("0.01")
HUNDRED = Decimal("100")
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_GSTIN_CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
TAX_CACHE_VERSION_KEY = "tax:config:version"


class TaxClassificationError(ValidationError):
    """Raised when a taxable product/variant lacks a valid verified tax classification."""


def round_paisa(amount: Decimal) -> Decimal:
    return amount.quantize(PAISA, rounding=ROUND_HALF_UP)


def get_tax_cache_version() -> int:
    ver = cache.get(TAX_CACHE_VERSION_KEY)
    if ver is None:
        cache.set(TAX_CACHE_VERSION_KEY, 1, timeout=None)
        return 1
    return int(ver)


def invalidate_tax_cache() -> None:
    try:
        cache.incr(TAX_CACHE_VERSION_KEY)
    except ValueError:
        cache.set(TAX_CACHE_VERSION_KEY, 2, timeout=None)


def _gstin_checksum_valid(gstin: str) -> bool:
    factor = 2
    total = 0
    for ch in reversed(gstin[:-1]):
        idx = _GSTIN_CHARSET.index(ch)
        prod = idx * factor
        total += (prod // 36) + (prod % 36)
        factor = 1 if factor == 2 else 2
    check_idx = (36 - (total % 36)) % 36
    return gstin[-1] == _GSTIN_CHARSET[check_idx]


def validate_gstin_format(raw_gstin: str) -> dict[str, Any]:
    """Validate 15-char Indian GSTIN format + checksum + state code (not live GSTN check)."""
    gstin = (raw_gstin or "").strip().upper()
    if not gstin:
        return {
            "gstin": "",
            "valid_format": False,
            "registration_verified": False,
            "error": "GSTIN is empty.",
        }
    if not GSTIN_RE.match(gstin):
        return {
            "gstin": gstin,
            "valid_format": False,
            "registration_verified": False,
            "error": "GSTIN does not match the 15-character Indian GSTIN format.",
        }
    state_code = gstin[:2]
    jurisdiction = TaxJurisdiction.objects.filter(state_code=state_code, is_active=True).first()
    if jurisdiction is None:
        return {
            "gstin": gstin,
            "valid_format": False,
            "registration_verified": False,
            "state_code": state_code,
            "error": f"Unknown GST state code '{state_code}'.",
        }
    checksum_ok = _gstin_checksum_valid(gstin)
    return {
        "gstin": gstin,
        "valid_format": checksum_ok,
        "registration_verified": False,
        "state_code": state_code,
        "state_name": jurisdiction.state_name,
        "jurisdiction_type": jurisdiction.jurisdiction_type,
        "error": "" if checksum_ok else "GSTIN check digit mismatch.",
    }


def _active_rate_for_category(tax_category: TaxCategory, on_date: date) -> TaxRate | None:
    return (
        TaxRate.objects.filter(
            tax_category=tax_category,
            is_active=True,
            verification_status=TaxVerificationStatus.VERIFIED,
            effective_from__lte=on_date,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=on_date))
        .order_by("-effective_from")
        .first()
    )


def resolve_tax_for_item(
    *,
    product: Product | None = None,
    variant: ProductVariant | None = None,
    on_date: date | None = None,
    allow_legacy_fallback: bool = True,
) -> dict[str, Any]:
    """Resolve verified tax classification: Variant -> Product -> Legacy -> Unresolved."""
    eff_date = on_date or timezone.localdate()
    if variant is not None and product is None:
        product = variant.product

    ver = get_tax_cache_version()
    cache_key = (
        f"tax:res:v{ver}:{product.pk if product else 0}:{variant.pk if variant else 0}:"
        f"{eff_date.isoformat()}:{int(allow_legacy_fallback)}"
    )
    cached = cache.get(cache_key)
    if cached is not None:
        return dict(cached)

    result = _resolve_uncached(
        product=product,
        variant=variant,
        eff_date=eff_date,
        allow_legacy_fallback=allow_legacy_fallback,
    )
    cache.set(cache_key, result, timeout=300)
    return result


def _resolve_uncached(
    *,
    product: Product | None,
    variant: ProductVariant | None,
    eff_date: date,
    allow_legacy_fallback: bool,
) -> dict[str, Any]:
    # 1. Valid verified SKU-level VariantTaxMapping
    if variant is not None:
        vm = (
            VariantTaxMapping.objects.filter(
                variant=variant,
                is_active=True,
                verification_status=TaxVerificationStatus.VERIFIED,
                effective_from__lte=eff_date,
            )
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=eff_date))
            .select_related("tax_category", "hsn_code", "sac_code")
            .order_by("-effective_from")
            .first()
        )
        if vm is not None:
            return _build_resolved_payload(vm, source="variant_mapping", on_date=eff_date)

    # 2. Valid verified Product-level ProductTaxMapping
    if product is not None:
        pm = (
            ProductTaxMapping.objects.filter(
                product=product,
                is_active=True,
                verification_status=TaxVerificationStatus.VERIFIED,
                effective_from__lte=eff_date,
            )
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=eff_date))
            .select_related("tax_category", "hsn_code", "sac_code")
            .order_by("-effective_from")
            .first()
        )
        if pm is not None:
            return _build_resolved_payload(pm, source="product_mapping", on_date=eff_date)

    # 3. Explicitly configured legacy variant fallback (if HSN & GST rate exist)
    if allow_legacy_fallback and variant is not None and variant.hsn_code:
        gst = Decimal(str(variant.gst_rate))
        half = round_paisa(gst / Decimal("2"))
        return {
            "resolved": True,
            "source": "legacy_variant_field",
            "is_verified": False,
            "tax_treatment": TaxTreatmentChoices.TAXABLE,
            "code_type": "SAC" if (product and product.product_type == "service") else "HSN",
            "hsn_or_sac": variant.hsn_code,
            "tax_category_code": "legacy-standard",
            "gst_rate": str(gst),
            "cgst_rate": str(half),
            "sgst_rate": str(gst - half),
            "utgst_rate": str(gst - half),
            "igst_rate": str(gst),
            "cess_rate": "0.00",
            "price_includes_tax": False,
        }

    # 4. Unresolved classification (never silently apply 0% GST)
    return {
        "resolved": False,
        "source": "unresolved",
        "is_verified": False,
        "tax_treatment": None,
        "code_type": "",
        "hsn_or_sac": "",
        "tax_category_code": "",
        "gst_rate": None,
        "cgst_rate": None,
        "sgst_rate": None,
        "utgst_rate": None,
        "igst_rate": None,
        "cess_rate": "0.00",
        "price_includes_tax": True,
    }


def _build_resolved_payload(
    mapping: ProductTaxMapping | VariantTaxMapping,
    *,
    source: str,
    on_date: date,
) -> dict[str, Any]:
    cat = mapping.tax_category
    rate_obj = _active_rate_for_category(cat, on_date)
    if cat.tax_treatment != TaxTreatmentChoices.TAXABLE:
        gst = cgst = sgst = utgst = igst = cess = Decimal("0.00")
    elif rate_obj is not None:
        gst = rate_obj.gst_rate
        cgst = rate_obj.cgst_rate
        sgst = rate_obj.sgst_rate
        utgst = rate_obj.utgst_rate
        igst = rate_obj.igst_rate
        cess = rate_obj.cess_rate
    else:
        return {
            "resolved": False,
            "source": "missing_verified_rate",
            "is_verified": False,
            "tax_treatment": cat.tax_treatment,
            "code_type": "SAC" if mapping.sac_code_id else "HSN",
            "hsn_or_sac": (
                mapping.sac_code.code
                if mapping.sac_code
                else (mapping.hsn_code.code if mapping.hsn_code else "")
            ),
            "tax_category_code": cat.code,
            "gst_rate": None,
            "cgst_rate": None,
            "sgst_rate": None,
            "utgst_rate": None,
            "igst_rate": None,
            "cess_rate": "0.00",
            "price_includes_tax": mapping.price_includes_tax,
        }

    return {
        "resolved": True,
        "source": source,
        "is_verified": True,
        "tax_treatment": cat.tax_treatment,
        "code_type": "SAC" if mapping.sac_code_id else "HSN",
        "hsn_or_sac": (
            mapping.sac_code.code
            if mapping.sac_code
            else (mapping.hsn_code.code if mapping.hsn_code else "")
        ),
        "tax_category_code": cat.code,
        "gst_rate": str(gst),
        "cgst_rate": str(cgst),
        "sgst_rate": str(sgst),
        "utgst_rate": str(utgst),
        "igst_rate": str(igst),
        "cess_rate": str(cess),
        "price_includes_tax": mapping.price_includes_tax,
    }


def resolve_jurisdiction(state_code_or_name: str) -> TaxJurisdiction | None:
    val = (state_code_or_name or "").strip()
    if not val:
        return None
    return TaxJurisdiction.objects.filter(
        Q(state_code__iexact=val) | Q(state_name__iexact=val),
        is_active=True,
    ).first()


def calculate_gst_breakdown(
    *,
    amount_inr: Decimal,
    gst_rate: Decimal,
    cess_rate: Decimal = Decimal("0.00"),
    price_includes_tax: bool = True,
    seller_state: str = "Karnataka",
    buyer_state: str = "Karnataka",
    tax_treatment: str = TaxTreatmentChoices.TAXABLE,
    discount_inr: Decimal = Decimal("0.00"),
    jurisdictions: tuple[TaxJurisdiction | None, TaxJurisdiction | None] | None = None,
) -> dict[str, Any]:
    """Compute Decimal-exact GST breakdown (inclusive/exclusive, CGST/SGST/UTGST/IGST, Cess).

    ``jurisdictions``: the seller's and the buyer's, when the caller has many lines for them.
    """
    gross_after_discount = max(
        Decimal("0.00"), Decimal(str(amount_inr)) - Decimal(str(discount_inr))
    )
    rate = Decimal(str(gst_rate))
    cess = Decimal(str(cess_rate))

    if tax_treatment != TaxTreatmentChoices.TAXABLE:
        rate = Decimal("0.00")
        cess = Decimal("0.00")

    combined_rate = rate + cess
    if price_includes_tax and combined_rate > 0:
        taxable_amount = round_paisa(
            gross_after_discount * HUNDRED / (HUNDRED + combined_rate)
        )
        total_tax_exact = gross_after_discount - taxable_amount
        cess_amount = round_paisa(taxable_amount * cess / HUNDRED) if cess > 0 else Decimal("0.00")
        gst_amount = max(Decimal("0.00"), total_tax_exact - cess_amount)
        final_total = round_paisa(gross_after_discount)
    else:
        taxable_amount = round_paisa(gross_after_discount)
        gst_amount = round_paisa(taxable_amount * rate / HUNDRED)
        cess_amount = round_paisa(taxable_amount * cess / HUNDRED) if cess > 0 else Decimal("0.00")
        final_total = round_paisa(taxable_amount + gst_amount + cess_amount)

    seller_jur, buyer_jur = jurisdictions or (
        resolve_jurisdiction(seller_state),
        resolve_jurisdiction(buyer_state),
    )
    if seller_jur and buyer_jur:
        same_state = seller_jur.state_code == buyer_jur.state_code
        is_utgst = (
            same_state
            and buyer_jur.jurisdiction_type == JurisdictionTypeChoices.UT_WITHOUT_LEGISLATURE
        )
    else:
        same_state = state_key(seller_state) == state_key(buyer_state)
        is_utgst = False

    cgst_inr = Decimal("0.00")
    sgst_inr = Decimal("0.00")
    utgst_inr = Decimal("0.00")
    igst_inr = Decimal("0.00")

    if same_state:
        half = round_paisa(gst_amount / Decimal("2"))
        cgst_inr = half
        remainder = gst_amount - half
        if is_utgst:
            utgst_inr = remainder
        else:
            sgst_inr = remainder
    else:
        igst_inr = gst_amount

    total_tax = cgst_inr + sgst_inr + utgst_inr + igst_inr + cess_amount
    return {
        "supply_type": "intra_state" if same_state else "inter_state",
        "tax_treatment": tax_treatment,
        "price_includes_tax": price_includes_tax,
        "gst_rate": str(rate),
        "cess_rate": str(cess),
        "taxable_amount_inr": str(taxable_amount),
        "cgst_inr": str(cgst_inr),
        "sgst_inr": str(sgst_inr),
        "utgst_inr": str(utgst_inr),
        "igst_inr": str(igst_inr),
        "cess_inr": str(cess_amount),
        "total_tax_inr": str(total_tax),
        "final_total_inr": str(final_total),
    }


def verify_tax_object(
    obj: Any,
    *,
    verification_status: str,
    actor: Any,
) -> Any:
    old_values = {
        "verification_status": obj.verification_status,
        "is_active": obj.is_active,
    }
    obj.verification_status = verification_status
    obj.is_active = verification_status == TaxVerificationStatus.VERIFIED
    with transaction.atomic():
        obj.save()
        record_audit_event(
            action="update",
            model_name=f"tax.{obj.__class__.__name__}",
            object_id=str(obj.pk),
            actor=actor,
            old_values=old_values,
            new_values={
                "verification_status": obj.verification_status,
                "is_active": obj.is_active,
            },
        )
    invalidate_tax_cache()
    return obj


def get_missing_and_unverified_classifications() -> dict[str, Any]:
    """Return products/variants without verified active tax mappings."""
    verified_prod_ids = set(
        ProductTaxMapping.objects.filter(
            is_active=True, verification_status=TaxVerificationStatus.VERIFIED
        ).values_list("product_id", flat=True)
    )
    unverified_prod_ids = set(
        ProductTaxMapping.objects.exclude(
            verification_status=TaxVerificationStatus.VERIFIED
        ).values_list("product_id", flat=True)
    )
    missing_products = list(
        Product.objects.filter(is_active=True)
        .exclude(pk__in=verified_prod_ids | unverified_prod_ids)
        .values("id", "slug", "name", "product_type")
    )
    unverified_products = list(
        Product.objects.filter(pk__in=unverified_prod_ids).values(
            "id", "slug", "name", "product_type"
        )
    )
    return {
        "missing_product_count": len(missing_products),
        "missing_products": missing_products,
        "unverified_product_count": len(unverified_products),
        "unverified_products": unverified_products,
    }


def generate_gst_sales_report() -> dict[str, Any]:
    """Aggregate sales tax metrics from immutable Invoice & CreditNote snapshots."""
    from invoices.models import CreditNote, Invoice

    invoices = Invoice.objects.all()
    credit_notes = CreditNote.objects.all()

    b2b_count = 0
    b2c_count = 0
    total_taxable = Decimal("0.00")
    total_cgst = Decimal("0.00")
    total_sgst = Decimal("0.00")
    total_igst = Decimal("0.00")
    state_totals: dict[str, dict[str, str]] = {}
    hsn_totals: dict[str, dict[str, str]] = {}

    for inv in invoices:
        taxable = inv.subtotal_inr - inv.discount_inr
        total_taxable += taxable
        total_cgst += inv.cgst_inr
        total_sgst += inv.sgst_inr
        total_igst += inv.igst_inr
        if inv.buyer_gstin:
            b2b_count += 1
        else:
            b2c_count += 1

        st = inv.place_of_supply or "Unknown"
        entry = state_totals.setdefault(
            st,
            {"state": st, "taxable_inr": "0.00", "tax_inr": "0.00", "total_inr": "0.00"},
        )
        entry["taxable_inr"] = str(Decimal(entry["taxable_inr"]) + taxable)
        entry["tax_inr"] = str(Decimal(entry["tax_inr"]) + inv.tax_inr)
        entry["total_inr"] = str(Decimal(entry["total_inr"]) + inv.total_inr)

        for line in inv.lines_snapshot or []:
            code = str(line.get("hsn_code") or "UNCLASSIFIED")
            h_entry = hsn_totals.setdefault(
                code,
                {
                    "hsn_or_sac": code,
                    "taxable_inr": "0.00",
                    "gst_rate": str(line.get("gst_rate", "0")),
                },
            )
            h_entry["taxable_inr"] = str(
                Decimal(h_entry["taxable_inr"]) + Decimal(str(line.get("line_total_inr", "0.00")))
            )

    cn_total = sum((cn.amount_inr for cn in credit_notes), Decimal("0.00"))
    cn_tax = sum((cn.tax_inr for cn in credit_notes), Decimal("0.00"))

    return {
        "disclaimer": "Internal operational GST summary only; not a statutory GST return filing.",
        "invoice_count": b2b_count + b2c_count,
        "b2b_invoice_count": b2b_count,
        "b2c_invoice_count": b2c_count,
        "total_taxable_inr": str(total_taxable),
        "total_cgst_inr": str(total_cgst),
        "total_sgst_utgst_inr": str(total_sgst),
        "total_igst_inr": str(total_igst),
        "total_tax_inr": str(total_cgst + total_sgst + total_igst),
        "credit_note_count": len(credit_notes),
        "credit_note_amount_inr": str(cn_total),
        "credit_note_tax_inr": str(cn_tax),
        "state_summary": list(state_totals.values()),
        "hsn_sac_summary": list(hsn_totals.values()),
    }

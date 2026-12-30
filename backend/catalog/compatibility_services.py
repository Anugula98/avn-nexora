from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from audit.services import record_audit_event
from catalog.attribute_services import parse_multi_select, resolve_product_attributes
from catalog.models import (
    CompatibilityRule,
    CompatibilityType,
    Product,
    ProductCompatibility,
    ProductVariant,
    VariantCompatibility,
    VerificationStatusChoices,
)
from checkout.sellers import sales_gst_rate

ALLOWED_OPERATORS = {
    "eq",
    "neq",
    "gt",
    "gte",
    "lt",
    "lte",
    "in",
    "not_in",
    "contains",
    "intersects",
    "range_contains",
}
_RANGE_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*(?:-|to|\.\.)\s*(-?\d+(?:\.\d+)?)\s*$", re.I)
COMPAT_CACHE_VERSION_KEY = "catalog:compat:version"


def get_compat_cache_version() -> int:
    ver = cache.get(COMPAT_CACHE_VERSION_KEY)
    if ver is None:
        cache.set(COMPAT_CACHE_VERSION_KEY, 1, timeout=None)
        return 1
    return int(ver)


def invalidate_compatibility_cache() -> None:
    try:
        cache.incr(COMPAT_CACHE_VERSION_KEY)
    except ValueError:
        cache.set(COMPAT_CACHE_VERSION_KEY, 2, timeout=None)


def validate_rule_conditions(conditions: Any) -> dict[str, Any]:
    """Validate a CompatibilityRule JSON condition tree safely (no executable code)."""
    if not isinstance(conditions, dict) or not conditions:
        raise ValidationError("Rule conditions must be a non-empty JSON object.")

    if "and" in conditions or "or" in conditions:
        if len(conditions) != 1:
            raise ValidationError("Combinator nodes may only contain 'and' or 'or'.")
        key = "and" if "and" in conditions else "or"
        children = conditions[key]
        if not isinstance(children, list) or not children:
            raise ValidationError(f"'{key}' must be a non-empty list of conditions.")
        for child in children:
            validate_rule_conditions(child)
        return conditions

    source_attr = conditions.get("source_attr")
    operator = conditions.get("operator")
    if not isinstance(source_attr, str) or not source_attr.strip():
        raise ValidationError("Condition requires a non-empty 'source_attr'.")
    if operator not in ALLOWED_OPERATORS:
        raise ValidationError(
            f"Unsupported operator '{operator}'. Allowed: {sorted(ALLOWED_OPERATORS)}."
        )
    if "target_attr" not in conditions and "value" not in conditions:
        raise ValidationError("Condition requires either 'target_attr' or 'value'.")
    return conditions


def _to_decimal(raw: Any) -> Decimal | None:
    try:
        d = Decimal(str(raw).strip())
        return d if d.is_finite() else None
    except (InvalidOperation, ValueError, TypeError):
        return None


def _to_list(raw: Any) -> list[str]:
    if isinstance(raw, list | tuple):
        return [str(x).strip().lower() for x in raw if str(x).strip()]
    return [x.lower() for x in parse_multi_select(raw)]


def _parse_range(raw: Any) -> tuple[Decimal, Decimal] | None:
    if isinstance(raw, dict) and "min" in raw and "max" in raw:
        low = _to_decimal(raw["min"])
        high = _to_decimal(raw["max"])
        if low is not None and high is not None and low <= high:
            return (low, high)
        return None
    m = _RANGE_RE.match(str(raw or ""))
    if not m:
        return None
    low = _to_decimal(m.group(1))
    high = _to_decimal(m.group(2))
    if low is not None and high is not None and low <= high:
        return (low, high)
    return None


def _eval_leaf(
    node: dict[str, Any],
    src_attrs: dict[str, str],
    tgt_attrs: dict[str, str],
) -> str:
    src_key = str(node["source_attr"])
    if src_key not in src_attrs or not str(src_attrs[src_key]).strip():
        return "unknown"
    lhs = src_attrs[src_key]

    if "target_attr" in node and node["target_attr"]:
        tgt_key = str(node["target_attr"])
        if tgt_key not in tgt_attrs or not str(tgt_attrs[tgt_key]).strip():
            return "unknown"
        rhs: Any = tgt_attrs[tgt_key]
    else:
        rhs = node.get("value")
        if rhs is None or (isinstance(rhs, str) and not rhs.strip()):
            return "unknown"

    op = str(node["operator"])
    if op == "eq":
        l_num, r_num = _to_decimal(lhs), _to_decimal(rhs)
        if l_num is not None and r_num is not None:
            return "match" if l_num == r_num else "no_match"
        return "match" if str(lhs).strip().lower() == str(rhs).strip().lower() else "no_match"

    if op == "neq":
        l_num, r_num = _to_decimal(lhs), _to_decimal(rhs)
        if l_num is not None and r_num is not None:
            return "match" if l_num != r_num else "no_match"
        return "match" if str(lhs).strip().lower() != str(rhs).strip().lower() else "no_match"

    if op in {"gt", "gte", "lt", "lte"}:
        l_num, r_num = _to_decimal(lhs), _to_decimal(rhs)
        if l_num is None or r_num is None:
            return "unknown"
        checks = {
            "gt": l_num > r_num,
            "gte": l_num >= r_num,
            "lt": l_num < r_num,
            "lte": l_num <= r_num,
        }
        return "match" if checks[op] else "no_match"

    if op in {"in", "not_in"}:
        lhs_norm = str(lhs).strip().lower()
        rhs_items = _to_list(rhs)
        if not rhs_items:
            return "unknown"
        found = lhs_norm in rhs_items
        if op == "in":
            return "match" if found else "no_match"
        return "match" if not found else "no_match"

    if op == "contains":
        lhs_items = _to_list(lhs)
        rhs_norm = str(rhs).strip().lower()
        if rhs_norm in lhs_items or rhs_norm in str(lhs).lower():
            return "match"
        return "no_match"

    if op == "intersects":
        lhs_set = set(_to_list(lhs))
        rhs_set = set(_to_list(rhs))
        if not lhs_set or not rhs_set:
            return "unknown"
        return "match" if (lhs_set & rhs_set) else "no_match"

    if op == "range_contains":
        bounds = _parse_range(lhs)
        if bounds is None:
            return "unknown"
        low, high = bounds
        rhs_range = _parse_range(rhs)
        if rhs_range is not None:
            return "match" if (rhs_range[0] >= low and rhs_range[1] <= high) else "no_match"
        r_num = _to_decimal(rhs)
        if r_num is None:
            return "unknown"
        return "match" if (low <= r_num <= high) else "no_match"

    return "unknown"


def evaluate_rule_conditions(
    conditions: dict[str, Any],
    src_attrs: dict[str, str],
    tgt_attrs: dict[str, str],
) -> str:
    """Evaluate validated JSON condition tree -> 'match', 'no_match', or 'unknown'."""
    if "and" in conditions:
        results = [
            evaluate_rule_conditions(c, src_attrs, tgt_attrs) for c in conditions["and"]
        ]
        if "no_match" in results:
            return "no_match"
        if "unknown" in results:
            return "unknown"
        return "match"

    if "or" in conditions:
        results = [
            evaluate_rule_conditions(c, src_attrs, tgt_attrs) for c in conditions["or"]
        ]
        if "match" in results:
            return "match"
        if "unknown" in results:
            return "unknown"
        return "no_match"

    return _eval_leaf(conditions, src_attrs, tgt_attrs)


def _attr_map(product: Product, variant: ProductVariant | None = None) -> dict[str, str]:
    resolved = resolve_product_attributes(product, variant)
    out = {item["code"]: str(item["value"]) for item in resolved}
    out.setdefault("brand_slug", product.brand.slug)
    out.setdefault("product_type", product.product_type)
    if variant is not None:
        if variant.material:
            out.setdefault("material", variant.material)
        if variant.colour:
            out.setdefault("colour", variant.colour)
    return out


def check_compatibility(
    source_product: Product,
    target_product: Product,
    source_variant: ProductVariant | None = None,
    target_variant: ProductVariant | None = None,
) -> dict[str, Any]:
    """Resolve compatibility between two products/variants following strict priority order."""
    if source_product.pk == target_product.pk:
        return {
            "status": "incompatible",
            "basis": "self_reference",
            "relationship": CompatibilityType.CODE_NOT_COMPATIBLE_WITH,
            "is_verified": False,
            "reason": "Source and target refer to the same product.",
        }

    ver = get_compat_cache_version()
    cache_key = (
        f"catalog:compat:v{ver}:{source_product.pk}:{source_variant.pk if source_variant else 0}:"
        f"{target_product.pk}:{target_variant.pk if target_variant else 0}"
    )
    cached = cache.get(cache_key)
    if cached is not None:
        return dict(cached)

    result = _compute_compatibility(source_product, target_product, source_variant, target_variant)
    cache.set(cache_key, result, timeout=300)
    return result


def _compute_compatibility(
    source_product: Product,
    target_product: Product,
    source_variant: ProductVariant | None,
    target_variant: ProductVariant | None,
) -> dict[str, Any]:
    # 1 & 2. Verified explicit VariantCompatibility
    if source_variant is not None and target_variant is not None:
        var_links = list(
            VariantCompatibility.objects.filter(
                verification_status=VerificationStatusChoices.VERIFIED,
                is_active=True,
            )
            .filter(
                Q(source_variant=source_variant, target_variant=target_variant)
                | Q(
                    source_variant=target_variant,
                    target_variant=source_variant,
                    compatibility_type__is_symmetric=True,
                )
            )
            .select_related("compatibility_type")
        )
        for link in var_links:
            if link.compatibility_type.code == CompatibilityType.CODE_NOT_COMPATIBLE_WITH:
                return {
                    "status": "incompatible",
                    "basis": "verified_variant",
                    "relationship": link.compatibility_type.code,
                    "is_verified": True,
                    "verification_source": link.verification_source,
                    "notes": link.notes,
                }
        if var_links:
            link = var_links[0]
            return {
                "status": "compatible",
                "basis": "verified_variant",
                "relationship": link.compatibility_type.code,
                "is_verified": True,
                "verification_source": link.verification_source,
                "notes": link.notes,
            }

    # 3 & 4. Verified explicit ProductCompatibility
    prod_links = list(
        ProductCompatibility.objects.filter(
            verification_status=VerificationStatusChoices.VERIFIED,
            is_active=True,
        )
        .filter(
            Q(source_product=source_product, target_product=target_product)
            | Q(
                source_product=target_product,
                target_product=source_product,
                compatibility_type__is_symmetric=True,
            )
        )
        .select_related("compatibility_type")
    )
    for prod_link in prod_links:
        rel_code = (
            prod_link.compatibility_type.code
            if prod_link.compatibility_type
            else CompatibilityType.CODE_COMPATIBLE_WITH
        )
        if rel_code == CompatibilityType.CODE_NOT_COMPATIBLE_WITH:
            return {
                "status": "incompatible",
                "basis": "verified_product",
                "relationship": rel_code,
                "is_verified": True,
                "verification_source": prod_link.verification_source,
                "notes": prod_link.notes,
            }
    if prod_links:
        prod_link = prod_links[0]
        rel_code = (
            prod_link.compatibility_type.code
            if prod_link.compatibility_type
            else CompatibilityType.CODE_COMPATIBLE_WITH
        )
        return {
            "status": "compatible",
            "basis": "verified_product",
            "relationship": rel_code,
            "is_verified": True,
            "verification_source": prod_link.verification_source,
            "notes": prod_link.notes,
        }

    # 5. Compatibility rules (safety negative rules checked before positive rules)
    rules = list(
        CompatibilityRule.objects.filter(
            source_product_type=source_product.product_type,
            target_product_type=target_product.product_type,
            is_active=True,
        )
        .select_related("compatibility_type")
        .order_by("priority", "code")
    )
    if rules:
        src_attrs = _attr_map(source_product, source_variant)
        tgt_attrs = _attr_map(target_product, target_variant)
        negative_rules = [
            r
            for r in rules
            if r.compatibility_type.code == CompatibilityType.CODE_NOT_COMPATIBLE_WITH
        ]
        positive_rules = [
            r
            for r in rules
            if r.compatibility_type.code != CompatibilityType.CODE_NOT_COMPATIBLE_WITH
        ]
        for rule in negative_rules:
            if evaluate_rule_conditions(rule.conditions, src_attrs, tgt_attrs) == "match":
                return {
                    "status": "incompatible",
                    "basis": "rule",
                    "relationship": rule.compatibility_type.code,
                    "is_verified": False,
                    "rule_code": rule.code,
                    "notes": rule.description or rule.name,
                }
        saw_unknown = False
        for rule in positive_rules:
            outcome = evaluate_rule_conditions(rule.conditions, src_attrs, tgt_attrs)
            if outcome == "match":
                return {
                    "status": "potential_compatible",
                    "basis": "rule",
                    "relationship": rule.compatibility_type.code,
                    "is_verified": False,
                    "rule_code": rule.code,
                    "notes": rule.description or rule.name,
                }
            if outcome == "unknown":
                saw_unknown = True
        if saw_unknown:
            return {
                "status": "unknown",
                "basis": "insufficient_data",
                "relationship": None,
                "is_verified": False,
                "notes": "Missing required technical attributes to evaluate rule.",
            }

    # 6. Unknown compatibility
    return {
        "status": "unknown",
        "basis": "no_data",
        "relationship": None,
        "is_verified": False,
        "notes": "No verified compatibility data or matching rule available.",
    }


def _product_card_payload(
    product: Product,
    *,
    relationship: str,
    status_label: str,
    is_verified: bool,
    basis: str,
    verification_source: str = "",
    notes: str = "",
) -> dict[str, Any]:
    first_variant = next((v for v in product.variants.all() if v.is_active), None)
    return {
        "id": product.pk,
        "name": product.name,
        "slug": product.slug,
        "product_type": product.product_type,
        "brand_name": product.brand.name,
        "image_url": product.thumbnail_url or product.image_url,
        "colour_hex": first_variant.colour_hex if first_variant else "",
        "min_price_inr": str(first_variant.effective_price_inr) if first_variant else "0.00",
        "gst_rate": str(sales_gst_rate(first_variant.gst_rate)) if first_variant else "0.00",
        "default_variant_id": first_variant.pk if first_variant else None,
        "relationship": relationship,
        "compatibility_status": status_label,
        "is_verified": is_verified,
        "basis": basis,
        "verification_source": verification_source,
        "notes": notes,
    }


def get_product_compatibility_bundle(product: Product) -> dict[str, Any]:
    """Return verified compatible items, incompatibilities, and rule candidates."""
    outgoing = list(
        ProductCompatibility.objects.filter(
            source_product=product,
            verification_status=VerificationStatusChoices.VERIFIED,
            is_active=True,
            target_product__is_active=True,
        ).select_related("target_product__brand", "compatibility_type").prefetch_related(
            "target_product__variants"
        )
    )
    incoming_sym = list(
        ProductCompatibility.objects.filter(
            target_product=product,
            compatibility_type__is_symmetric=True,
            verification_status=VerificationStatusChoices.VERIFIED,
            is_active=True,
            source_product__is_active=True,
        ).select_related("source_product__brand", "compatibility_type").prefetch_related(
            "source_product__variants"
        )
    )

    verified_items: list[dict[str, Any]] = []
    incompatible_items: list[dict[str, Any]] = []
    seen_target_ids: set[int] = set()

    for link in outgoing:
        rel = (
            link.compatibility_type.code
            if link.compatibility_type
            else CompatibilityType.CODE_COMPATIBLE_WITH
        )
        seen_target_ids.add(link.target_product_id)
        item = _product_card_payload(
            link.target_product,
            relationship=rel,
            status_label=(
                "incompatible"
                if rel == CompatibilityType.CODE_NOT_COMPATIBLE_WITH
                else "compatible"
            ),
            is_verified=True,
            basis="verified_product",
            verification_source=link.verification_source,
            notes=link.notes,
        )
        if rel == CompatibilityType.CODE_NOT_COMPATIBLE_WITH:
            incompatible_items.append(item)
        else:
            verified_items.append(item)

    for link in incoming_sym:
        if link.source_product_id in seen_target_ids:
            continue
        seen_target_ids.add(link.source_product_id)
        rel = (
            link.compatibility_type.code
            if link.compatibility_type
            else CompatibilityType.CODE_COMPATIBLE_WITH
        )
        item = _product_card_payload(
            link.source_product,
            relationship=rel,
            status_label=(
                "incompatible"
                if rel == CompatibilityType.CODE_NOT_COMPATIBLE_WITH
                else "compatible"
            ),
            is_verified=True,
            basis="verified_product",
            verification_source=link.verification_source,
            notes=link.notes,
        )
        if rel == CompatibilityType.CODE_NOT_COMPATIBLE_WITH:
            incompatible_items.append(item)
        else:
            verified_items.append(item)

    # Evaluate active rules for candidate suggestions (bounded to 12 candidates)
    rule_candidates: list[dict[str, Any]] = []
    active_rules = list(
        CompatibilityRule.objects.filter(
            source_product_type=product.product_type,
            is_active=True,
        ).exclude(compatibility_type__code=CompatibilityType.CODE_NOT_COMPATIBLE_WITH)
    )
    if active_rules:
        target_types = {r.target_product_type for r in active_rules}
        candidates = (
            Product.objects.filter(is_active=True, product_type__in=target_types)
            .exclude(pk__in=seen_target_ids | {product.pk})
            .select_related("brand")
            .prefetch_related("variants", "attributes__definition")[:40]
        )
        for cand in candidates:
            res = check_compatibility(product, cand)
            if res["status"] == "potential_compatible":
                rule_candidates.append(
                    _product_card_payload(
                        cand,
                        relationship=str(res.get("relationship") or "compatible_with"),
                        status_label="potential_compatible",
                        is_verified=False,
                        basis="rule",
                        notes=str(res.get("notes") or ""),
                    )
                )
            if len(rule_candidates) >= 12:
                break

    materials = [
        i
        for i in verified_items
        if i["product_type"] in (Product.TYPE_FILAMENT, Product.TYPE_RESIN)
        or i["relationship"] == CompatibilityType.CODE_MATERIAL_FOR
    ]
    accessories = [
        i
        for i in verified_items
        if i["product_type"] == Product.TYPE_ACCESSORY
        or i["relationship"] == CompatibilityType.CODE_ACCESSORY_FOR
    ]
    spare_parts = [
        i
        for i in verified_items
        if i["product_type"] == Product.TYPE_SPARE_PART
        or i["relationship"]
        in (CompatibilityType.CODE_REPLACEMENT_FOR, CompatibilityType.CODE_UPGRADE_FOR)
    ]

    return {
        "product_slug": product.slug,
        "verified_compatible": verified_items,
        "materials": materials,
        "accessories": accessories,
        "spare_parts": spare_parts,
        "rule_candidates": rule_candidates,
        "incompatible": incompatible_items,
    }


def verify_product_compatibility(
    link: ProductCompatibility,
    *,
    verification_status: str,
    verification_source: str,
    actor: Any,
    notes: str = "",
) -> ProductCompatibility:
    old_values = {
        "verification_status": link.verification_status,
        "is_active": link.is_active,
    }
    link.verification_status = verification_status
    if verification_source:
        link.verification_source = verification_source
    if notes:
        link.notes = notes
    link.verified_by = actor if getattr(actor, "is_authenticated", False) else None
    link.verified_at = timezone.now()
    link.is_active = verification_status == VerificationStatusChoices.VERIFIED
    with transaction.atomic():
        link.save()
        record_audit_event(
            action="update",
            model_name="catalog.ProductCompatibility",
            object_id=str(link.pk),
            actor=actor,
            old_values=old_values,
            new_values={
                "verification_status": link.verification_status,
                "verification_source": link.verification_source,
                "is_active": link.is_active,
            },
        )
    invalidate_compatibility_cache()
    return link


def verify_variant_compatibility(
    link: VariantCompatibility,
    *,
    verification_status: str,
    verification_source: str,
    actor: Any,
    notes: str = "",
) -> VariantCompatibility:
    old_values = {
        "verification_status": link.verification_status,
        "is_active": link.is_active,
    }
    link.verification_status = verification_status
    if verification_source:
        link.verification_source = verification_source
    if notes:
        link.notes = notes
    link.verified_by = actor if getattr(actor, "is_authenticated", False) else None
    link.verified_at = timezone.now()
    link.is_active = verification_status == VerificationStatusChoices.VERIFIED
    with transaction.atomic():
        link.save()
        record_audit_event(
            action="update",
            model_name="catalog.VariantCompatibility",
            object_id=str(link.pk),
            actor=actor,
            old_values=old_values,
            new_values={
                "verification_status": link.verification_status,
                "verification_source": link.verification_source,
                "is_active": link.is_active,
            },
        )
    invalidate_compatibility_cache()
    return link


def parse_conditions_json(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return validate_rule_conditions(raw)
    parsed = json.loads(str(raw or "{}"))
    return validate_rule_conditions(parsed)

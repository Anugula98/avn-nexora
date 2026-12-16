from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from audit.services import record_audit_event
from catalog.models import ProductVariant
from checkout.sellers import charges_gst
from pricing.models import (
    CostPrice,
    Currency,
    CustomerPriceGroup,
    PriceHistory,
    PriceList,
    PriceListItem,
    PricingRule,
    QuantityPriceTier,
)
from tax.services import calculate_gst_breakdown, resolve_tax_for_item

PAISA = Decimal("0.01")
HUNDRED = Decimal("100")
PRICING_CACHE_VERSION_KEY = "pricing:master:version"


def round_paisa(val: Decimal) -> Decimal:
    return val.quantize(PAISA, rounding=ROUND_HALF_UP)


def get_pricing_cache_version() -> int:
    ver = cache.get(PRICING_CACHE_VERSION_KEY)
    if ver is None:
        cache.set(PRICING_CACHE_VERSION_KEY, 1, timeout=None)
        return 1
    return int(ver)


def invalidate_pricing_cache() -> None:
    try:
        cache.incr(PRICING_CACHE_VERSION_KEY)
    except ValueError:
        cache.set(PRICING_CACHE_VERSION_KEY, 2, timeout=None)


def _user_is_approved_b2b(user: Any) -> tuple[bool, Any]:
    if not user or not getattr(user, "is_authenticated", False):
        return (False, None)
    from b2b.models import Organisation, OrganisationMembership

    membership = (
        OrganisationMembership.objects.select_related("organisation")
        .filter(
            user=user,
            is_active=True,
            organisation__status=Organisation.STATUS_VERIFIED,
        )
        .first()
    )
    if membership:
        return (True, membership.organisation_id)
    return (False, None)


def _rule_matches(
    rule: PricingRule,
    *,
    variant: ProductVariant,
    quantity: int,
    group_code: str,
) -> bool:
    cond = rule.conditions if isinstance(rule.conditions, dict) else {}
    if "min_quantity" in cond and quantity < int(cond["min_quantity"]):
        return False
    if "product_type" in cond and variant.product.product_type != str(cond["product_type"]):
        return False
    if "brand_slug" in cond and variant.product.brand.slug != str(cond["brand_slug"]):
        return False
    if "customer_group_code" in cond and group_code != str(cond["customer_group_code"]):
        return False
    return True


def resolve_sku_price(
    *,
    variant: ProductVariant,
    quantity: int = 1,
    user: Any = None,
    customer_group_code: str = "",
    seller_state: str = "Karnataka",
    buyer_state: str = "Karnataka",
    on_date: date | None = None,
) -> dict[str, Any]:
    """Deterministic SKU price resolution with B2B gating, tiers, rules, and GST breakdown."""
    eff_date = on_date or timezone.localdate()
    qty = max(1, int(quantity))
    is_approved_b2b, org_id = _user_is_approved_b2b(user)

    ver = get_pricing_cache_version()
    cache_key = (
        f"pricing:res:v{ver}:{variant.pk}:{qty}:{customer_group_code}:"
        f"{int(is_approved_b2b)}:{org_id or 0}:{seller_state}:{buyer_state}:{eff_date.isoformat()}"
    )
    cached = cache.get(cache_key)
    if cached is not None:
        return dict(cached)

    result = _resolve_uncached(
        variant=variant,
        qty=qty,
        is_approved_b2b=is_approved_b2b,
        org_id=org_id,
        customer_group_code=customer_group_code,
        seller_state=seller_state,
        buyer_state=buyer_state,
        eff_date=eff_date,
    )
    cache.set(cache_key, result, timeout=180)
    return result


def _resolve_uncached(
    *,
    variant: ProductVariant,
    qty: int,
    is_approved_b2b: bool,
    org_id: Any,
    customer_group_code: str,
    seller_state: str,
    buyer_state: str,
    eff_date: date,
) -> dict[str, Any]:
    source = "variant_fallback"
    price_list_code = ""
    price_includes_tax = True
    currency_code = "INR"
    unit_price = Decimal(str(variant.effective_price_inr))
    mrp = Decimal(str(variant.mrp_inr)) if variant.mrp_inr is not None else None
    min_selling_price: Decimal | None = None
    matched_item: PriceListItem | None = None
    resolved_group_code = "retail"

    # 1. Approved Organisation-specific price (from B2B module)
    if is_approved_b2b and org_id is not None:
        from b2b.models import OrganisationPriceListItem

        org_item = (
            OrganisationPriceListItem.objects.filter(
                organisation_id=org_id,
                variant_id=variant.pk,
                min_quantity__lte=qty,
                is_active=True,
            )
            .order_by("-min_quantity")
            .first()
        )
        if org_item is not None:
            unit_price = Decimal(str(org_item.negotiated_unit_price_inr))
            source = "customer_specific"
            resolved_group_code = customer_group_code or "corporate"

    # 2. Eligible CustomerPriceGroup price list (if not already customer_specific)
    if source == "variant_fallback" and customer_group_code:
        group = CustomerPriceGroup.objects.filter(
            code=customer_group_code, is_active=True
        ).first()
        if group is not None and (not group.requires_approval or is_approved_b2b):
            plist_item = (
                PriceListItem.objects.filter(
                    price_list__customer_price_group=group,
                    price_list__is_active=True,
                    price_list__effective_from__lte=eff_date,
                    variant=variant,
                    is_active=True,
                    effective_from__lte=eff_date,
                )
                .filter(
                    Q(price_list__effective_to__isnull=True)
                    | Q(price_list__effective_to__gte=eff_date)
                )
                .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=eff_date))
                .select_related("price_list__currency")
                .order_by("price_list__priority", "-effective_from")
                .first()
            )
            if plist_item is not None:
                matched_item = plist_item
                unit_price = plist_item.selling_price
                mrp = plist_item.mrp if plist_item.mrp is not None else mrp
                min_selling_price = plist_item.minimum_selling_price
                price_includes_tax = plist_item.price_list.price_includes_tax
                price_list_code = plist_item.price_list.code
                currency_code = plist_item.price_list.currency.code
                resolved_group_code = group.code
                source = "customer_group"

    # 3. Default Retail PriceList
    if source == "variant_fallback":
        default_item = (
            PriceListItem.objects.filter(
                price_list__is_default=True,
                price_list__is_active=True,
                price_list__effective_from__lte=eff_date,
                variant=variant,
                is_active=True,
                effective_from__lte=eff_date,
            )
            .filter(
                Q(price_list__effective_to__isnull=True)
                | Q(price_list__effective_to__gte=eff_date)
            )
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=eff_date))
            .select_related("price_list__currency")
            .order_by("-effective_from")
            .first()
        )
        if default_item is not None:
            matched_item = default_item
            unit_price = default_item.selling_price
            mrp = default_item.mrp if default_item.mrp is not None else mrp
            min_selling_price = default_item.minimum_selling_price
            price_includes_tax = default_item.price_list.price_includes_tax
            price_list_code = default_item.price_list.code
            currency_code = default_item.price_list.currency.code
            source = "default_price_list"

    # Apply QuantityPriceTier if matched_item has an eligible tier
    applied_tier: dict[str, Any] | None = None
    if matched_item is not None:
        tier = (
            QuantityPriceTier.objects.filter(
                price_list_item=matched_item,
                is_active=True,
                effective_from__lte=eff_date,
                minimum_quantity__lte=qty,
            )
            .filter(Q(maximum_quantity__isnull=True) | Q(maximum_quantity__gte=qty))
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=eff_date))
            .order_by("-minimum_quantity")
            .first()
        )
        if tier is not None:
            if (
                tier.pricing_method == QuantityPriceTier.METHOD_FIXED
                and tier.fixed_unit_price is not None
            ):
                unit_price = tier.fixed_unit_price
            else:
                unit_price = round_paisa(
                    unit_price * (HUNDRED - tier.discount_percentage) / HUNDRED
                )
            applied_tier = {
                "minimum_quantity": tier.minimum_quantity,
                "maximum_quantity": tier.maximum_quantity,
                "pricing_method": tier.pricing_method,
            }

    # Apply active PricingRules respecting stacking
    rules = list(
        PricingRule.objects.filter(is_active=True, effective_from__lte=eff_date)
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=eff_date))
        .order_by("priority", "code")
    )
    applied_rules: list[str] = []
    for rule in rules:
        if not _rule_matches(
            rule, variant=variant, quantity=qty, group_code=resolved_group_code
        ):
            continue
        act = rule.actions if isinstance(rule.actions, dict) else {}
        if "discount_percentage" in act:
            pct = Decimal(str(act["discount_percentage"]))
            unit_price = round_paisa(unit_price * (HUNDRED - pct) / HUNDRED)
            applied_rules.append(rule.code)
        elif "fixed_discount" in act:
            unit_price = max(Decimal("0.00"), unit_price - Decimal(str(act["fixed_discount"])))
            applied_rules.append(rule.code)
        if not rule.is_stackable and applied_rules:
            break

    if min_selling_price is not None and unit_price < min_selling_price:
        unit_price = min_selling_price

    # Integrate with centralized GST tax resolution
    tax_info = resolve_tax_for_item(product=variant.product, variant=variant, on_date=eff_date)
    gst_rate = Decimal(str(tax_info["gst_rate"])) if tax_info["resolved"] else Decimal("0.00")
    cess_rate = Decimal(str(tax_info.get("cess_rate") or "0.00"))
    if not charges_gst():
        gst_rate = cess_rate = Decimal("0.00")
    line_gross = round_paisa(unit_price * qty)

    gst_breakdown = (
        calculate_gst_breakdown(
            amount_inr=line_gross,
            gst_rate=gst_rate,
            cess_rate=cess_rate,
            price_includes_tax=price_includes_tax,
            seller_state=seller_state,
            buyer_state=buyer_state,
            tax_treatment=str(tax_info.get("tax_treatment") or "taxable"),
        )
        if tax_info["resolved"]
        else None
    )

    discount_vs_mrp_pct = "0.00"
    if mrp and mrp > unit_price and mrp > 0:
        discount_vs_mrp_pct = str(round_paisa((mrp - unit_price) * HUNDRED / mrp))

    return {
        "sku": variant.sku,
        "quantity": qty,
        "currency": currency_code,
        "source": source,
        "price_list_code": price_list_code,
        "customer_group": resolved_group_code,
        "unit_price": str(unit_price),
        "mrp": str(mrp) if mrp is not None else None,
        "discount_vs_mrp_percent": discount_vs_mrp_pct,
        "line_gross": str(line_gross),
        "price_includes_tax": price_includes_tax,
        "applied_tier": applied_tier,
        "applied_rules": applied_rules,
        "tax_resolved": tax_info["resolved"],
        "gst_breakdown": gst_breakdown,
    }


def calculate_sku_margin(
    *,
    variant: ProductVariant,
    selling_price_incl_gst: Decimal | None = None,
    gst_rate_override: Decimal | None = None,
    on_date: date | None = None,
) -> dict[str, Any]:
    """Admin-only margin & contribution calculator (never expose to storefront users)."""
    eff_date = on_date or timezone.localdate()
    cost_obj = (
        CostPrice.objects.filter(
            variant=variant, is_active=True, effective_from__lte=eff_date
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=eff_date))
        .order_by("-effective_from")
        .first()
    )
    total_cost = cost_obj.total_cost if cost_obj is not None else Decimal("0.00")

    sell = (
        Decimal(str(selling_price_incl_gst))
        if selling_price_incl_gst is not None
        else variant.effective_price_inr
    )
    if gst_rate_override is not None:
        gst_rate = Decimal(str(gst_rate_override))
    elif not charges_gst():
        gst_rate = Decimal("0.00")
    else:
        tax_info = resolve_tax_for_item(product=variant.product, variant=variant, on_date=eff_date)
        gst_rate = Decimal(str(tax_info["gst_rate"])) if tax_info["resolved"] else variant.gst_rate

    rev_excl_gst = round_paisa(sell * HUNDRED / (HUNDRED + gst_rate)) if gst_rate > 0 else sell
    gst_collected = sell - rev_excl_gst
    contribution = rev_excl_gst - total_cost
    margin_pct = (
        round_paisa(contribution * HUNDRED / rev_excl_gst)
        if rev_excl_gst > 0
        else Decimal("0.00")
    )

    return {
        "sku": variant.sku,
        "selling_price_incl_gst": str(sell),
        "gst_rate": str(gst_rate),
        "revenue_excl_gst": str(rev_excl_gst),
        "gst_collected": str(gst_collected),
        "has_cost_record": cost_obj is not None,
        "total_estimated_cost": str(total_cost),
        "estimated_contribution": str(contribution),
        "contribution_margin_percent": str(margin_pct),
    }


def update_price_list_item_with_history(
    *,
    price_list: PriceList,
    variant: ProductVariant,
    new_selling_price: Decimal,
    new_mrp: Decimal | None = None,
    minimum_selling_price: Decimal | None = None,
    effective_from: date | None = None,
    effective_to: date | None = None,
    reason: str = "",
    actor: Any = None,
) -> PriceListItem:
    """Create or update a PriceListItem and record immutable PriceHistory + AuditLog."""
    eff_from = effective_from or timezone.localdate()
    existing = PriceListItem.objects.filter(
        price_list=price_list, variant=variant, effective_from=eff_from
    ).first()
    prev_price = existing.selling_price if existing else None
    prev_mrp = existing.mrp if existing else None

    with transaction.atomic():
        if existing is not None:
            existing.selling_price = new_selling_price
            existing.mrp = new_mrp
            existing.minimum_selling_price = minimum_selling_price
            existing.effective_to = effective_to
            existing.is_active = True
            existing.save()
            item = existing
        else:
            item = PriceListItem.objects.create(
                price_list=price_list,
                variant=variant,
                selling_price=new_selling_price,
                mrp=new_mrp,
                minimum_selling_price=minimum_selling_price,
                effective_from=eff_from,
                effective_to=effective_to,
                is_active=True,
            )

        if prev_price != new_selling_price or prev_mrp != new_mrp:
            PriceHistory.objects.create(
                variant=variant,
                price_list=price_list,
                previous_price=prev_price,
                new_price=new_selling_price,
                previous_mrp=prev_mrp,
                new_mrp=new_mrp,
                change_reason=reason,
                changed_by=actor if getattr(actor, "is_authenticated", False) else None,
            )
            record_audit_event(
                action="update" if prev_price is not None else "create",
                model_name="pricing.PriceListItem",
                object_id=str(item.pk),
                actor=actor,
                old_values={"selling_price": str(prev_price)} if prev_price is not None else None,
                new_values={"selling_price": str(new_selling_price), "price_list": price_list.code},
            )
    invalidate_pricing_cache()
    return item


def generate_pricing_profitability_report() -> dict[str, Any]:
    """Generate SKU profitability, low/negative margin, and missing price/cost summary."""
    variants = list(
        ProductVariant.objects.filter(is_active=True).select_related("product__category")
    )
    rows: list[dict[str, Any]] = []
    missing_costs: list[str] = []
    low_margin: list[dict[str, Any]] = []
    negative_margin: list[dict[str, Any]] = []

    for v in variants:
        m = calculate_sku_margin(variant=v)
        rows.append(m)
        if not m["has_cost_record"]:
            missing_costs.append(v.sku)
        else:
            pct = Decimal(m["contribution_margin_percent"])
            if pct < 0:
                negative_margin.append(m)
            elif pct < Decimal("10.00"):
                low_margin.append(m)

    default_list = PriceList.objects.filter(is_default=True, is_active=True).first()
    priced_ids = (
        set(
            PriceListItem.objects.filter(price_list=default_list, is_active=True).values_list(
                "variant_id", flat=True
            )
        )
        if default_list
        else set()
    )
    missing_selling_prices = [v.sku for v in variants if v.pk not in priced_ids]

    return {
        "total_active_skus": len(variants),
        "missing_cost_count": len(missing_costs),
        "missing_cost_skus": missing_costs,
        "missing_selling_price_count": len(missing_selling_prices),
        "missing_selling_price_skus": missing_selling_prices,
        "low_margin_skus": low_margin,
        "negative_margin_skus": negative_margin,
        "sku_margins": rows,
    }


def validate_currency_default() -> Currency | None:
    return Currency.objects.filter(is_default=True, is_active=True).first()

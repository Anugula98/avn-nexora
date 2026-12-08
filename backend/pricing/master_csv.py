from __future__ import annotations

import csv
import io
import json
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ValidationError

from catalog.models import ProductVariant
from pricing.master_services import invalidate_pricing_cache, update_price_list_item_with_history
from pricing.models import (
    CostPrice,
    Currency,
    CurrencyExchangeRate,
    CustomerPriceGroup,
    PriceList,
    PriceListItem,
    PricingRule,
    QuantityPriceTier,
)

VALID_PRICING_CSV_TYPES = {
    "currencies",
    "customer_price_groups",
    "price_lists",
    "price_list_items",
    "quantity_price_tiers",
    "cost_prices",
    "pricing_rules",
    "currency_exchange_rates",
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


def _parse_decimal(raw: Any, *, required: bool = False, default: str = "0.00") -> Decimal | None:
    text = str(raw or "").strip()
    if not text:
        if required:
            raise ValueError("Decimal value is required.")
        return Decimal(default) if default != "" else None
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal '{text}'.") from exc


def import_pricing_csv_row(
    dataset_type: str, row: dict[str, Any], *, actor: Any = None
) -> bool:
    if dataset_type == "currencies":
        code = (row.get("code") or "").strip().upper()
        name = (row.get("name") or "").strip()
        if not code or not name:
            raise ValueError("code and name are required.")
        Currency.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "symbol": (row.get("symbol") or "₹").strip(),
                "decimal_places": int((row.get("decimal_places") or "2").strip()),
                "is_default": _parse_bool(row.get("is_default"), False),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "customer_price_groups":
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        if not code or not name:
            raise ValueError("code and name are required.")
        CustomerPriceGroup.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "description": (row.get("description") or "").strip(),
                "priority": int((row.get("priority") or "100").strip()),
                "requires_approval": _parse_bool(row.get("requires_approval"), False),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "price_lists":
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        curr_code = (row.get("currency_code") or "INR").strip().upper()
        currency = Currency.objects.filter(code=curr_code).first()
        if currency is None:
            raise ValueError(f"Unknown currency_code '{curr_code}'.")
        grp = None
        if g_code := (row.get("customer_group_code") or "").strip():
            grp = CustomerPriceGroup.objects.filter(code=g_code).first()
            if grp is None:
                raise ValueError(f"Unknown customer_group_code '{g_code}'.")
        PriceList.objects.update_or_create(
            code=code,
            defaults={
                "name": name or code,
                "description": (row.get("description") or "").strip(),
                "currency": currency,
                "customer_price_group": grp,
                "priority": int((row.get("priority") or "100").strip()),
                "price_includes_tax": _parse_bool(row.get("price_includes_tax"), True),
                "effective_from": _parse_date(row.get("effective_from"), required=True),
                "effective_to": _parse_date(row.get("effective_to"), required=False),
                "is_default": _parse_bool(row.get("is_default"), False),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "price_list_items":
        pl_code = (row.get("price_list_code") or "").strip()
        sku = (row.get("variant_sku") or "").strip()
        plist = PriceList.objects.filter(code=pl_code).first()
        if plist is None:
            raise ValueError(f"Unknown price_list_code '{pl_code}'.")
        variant = ProductVariant.objects.filter(sku=sku).first()
        if variant is None:
            raise ValueError(f"Unknown variant_sku '{sku}'.")
        sell = _parse_decimal(row.get("selling_price"), required=True)
        assert sell is not None
        mrp = _parse_decimal(row.get("mrp"), default="")
        min_sell = _parse_decimal(row.get("minimum_selling_price"), default="")
        eff_from = _parse_date(row.get("effective_from"), required=True)
        eff_to = _parse_date(row.get("effective_to"), required=False)
        update_price_list_item_with_history(
            price_list=plist,
            variant=variant,
            new_selling_price=sell,
            new_mrp=mrp,
            minimum_selling_price=min_sell,
            effective_from=eff_from,
            effective_to=eff_to,
            reason=(row.get("change_reason") or "CSV price import").strip(),
            actor=actor,
        )
        return True

    if dataset_type == "quantity_price_tiers":
        pl_code = (row.get("price_list_code") or "").strip()
        sku = (row.get("variant_sku") or "").strip()
        pli = PriceListItem.objects.filter(
            price_list__code=pl_code, variant__sku=sku, is_active=True
        ).first()
        if pli is None:
            raise ValueError(f"No active PriceListItem for '{pl_code}' / '{sku}'.")
        min_qty = int((row.get("minimum_quantity") or "").strip())
        max_raw = (row.get("maximum_quantity") or "").strip()
        max_qty = int(max_raw) if max_raw else None
        method = (row.get("pricing_method") or QuantityPriceTier.METHOD_DISCOUNT).strip()
        disc = _parse_decimal(row.get("discount_percentage"), default="0.00")
        assert disc is not None
        fixed = _parse_decimal(row.get("fixed_unit_price"), default="")
        QuantityPriceTier.objects.update_or_create(
            price_list_item=pli,
            minimum_quantity=min_qty,
            defaults={
                "maximum_quantity": max_qty,
                "pricing_method": method,
                "discount_percentage": disc,
                "fixed_unit_price": fixed,
                "effective_from": _parse_date(row.get("effective_from"), required=True),
                "effective_to": _parse_date(row.get("effective_to"), required=False),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "cost_prices":
        sku = (row.get("variant_sku") or "").strip()
        variant = ProductVariant.objects.filter(sku=sku).first()
        if variant is None:
            raise ValueError(f"Unknown variant_sku '{sku}'.")
        curr_code = (row.get("currency_code") or "INR").strip().upper()
        currency = Currency.objects.filter(code=curr_code).first()
        if currency is None:
            raise ValueError(f"Unknown currency_code '{curr_code}'.")
        eff_from = _parse_date(row.get("effective_from"), required=True)
        CostPrice.objects.update_or_create(
            variant=variant,
            currency=currency,
            effective_from=eff_from,
            defaults={
                "procurement_cost": _parse_decimal(row.get("procurement_cost")) or Decimal("0.00"),
                "manufacturing_cost": _parse_decimal(row.get("manufacturing_cost"))
                or Decimal("0.00"),
                "packaging_cost": _parse_decimal(row.get("packaging_cost")) or Decimal("0.00"),
                "shipping_cost": _parse_decimal(row.get("shipping_cost")) or Decimal("0.00"),
                "handling_cost": _parse_decimal(row.get("handling_cost")) or Decimal("0.00"),
                "other_cost": _parse_decimal(row.get("other_cost")) or Decimal("0.00"),
                "effective_to": _parse_date(row.get("effective_to"), required=False),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "pricing_rules":
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        if not code or not name:
            raise ValueError("code and name are required.")
        conditions = json.loads((row.get("conditions") or "{}").strip() or "{}")
        actions = json.loads((row.get("actions") or "{}").strip() or "{}")
        PricingRule.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "description": (row.get("description") or "").strip(),
                "conditions": conditions,
                "actions": actions,
                "priority": int((row.get("priority") or "100").strip()),
                "is_stackable": _parse_bool(row.get("is_stackable"), False),
                "effective_from": _parse_date(row.get("effective_from"), required=True),
                "effective_to": _parse_date(row.get("effective_to"), required=False),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    # currency_exchange_rates
    src = Currency.objects.filter(code=(row.get("source_currency") or "").strip().upper()).first()
    tgt = Currency.objects.filter(code=(row.get("target_currency") or "").strip().upper()).first()
    if src is None or tgt is None:
        raise ValueError("Unknown source_currency or target_currency.")
    rate = _parse_decimal(row.get("exchange_rate"), required=True)
    assert rate is not None
    eff_from = _parse_date(row.get("effective_from"), required=True)
    CurrencyExchangeRate.objects.update_or_create(
        source_currency=src,
        target_currency=tgt,
        effective_from=eff_from,
        defaults={
            "exchange_rate": rate,
            "source_reference": (row.get("source_reference") or "").strip(),
            "effective_to": _parse_date(row.get("effective_to"), required=False),
            "is_active": _parse_bool(row.get("is_active"), False),
        },
    )
    return True


def import_pricing_csv_text(
    dataset_type: str, csv_text: str, *, actor: Any = None
) -> tuple[int, list[str]]:
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        return 0, ["CSV file has no headers."]
    processed = 0
    errors: list[str] = []
    for idx, row in enumerate(reader, start=2):
        try:
            if import_pricing_csv_row(dataset_type, row, actor=actor):
                processed += 1
        except (ValidationError, ValueError, KeyError, json.JSONDecodeError) as exc:
            msg = exc.messages[0] if isinstance(exc, ValidationError) else str(exc)
            errors.append(f"Row {idx}: {msg}")
    if processed:
        invalidate_pricing_cache()
    return processed, errors


def export_pricing_csv_text(dataset_type: str) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    if dataset_type == "currencies":
        writer.writerow(
            ["code", "name", "symbol", "decimal_places", "is_default", "is_active"]
        )
        for c in Currency.objects.all():
            writer.writerow([c.code, c.name, c.symbol, c.decimal_places, c.is_default, c.is_active])
    elif dataset_type == "customer_price_groups":
        writer.writerow(
            ["code", "name", "description", "priority", "requires_approval", "is_active"]
        )
        for g in CustomerPriceGroup.objects.all():
            writer.writerow(
                [g.code, g.name, g.description, g.priority, g.requires_approval, g.is_active]
            )
    elif dataset_type == "price_lists":
        writer.writerow(
            [
                "code",
                "name",
                "description",
                "currency_code",
                "customer_group_code",
                "priority",
                "price_includes_tax",
                "effective_from",
                "effective_to",
                "is_default",
                "is_active",
            ]
        )
        for pl in PriceList.objects.select_related("currency", "customer_price_group"):
            writer.writerow(
                [
                    pl.code,
                    pl.name,
                    pl.description,
                    pl.currency.code,
                    pl.customer_price_group.code if pl.customer_price_group else "",
                    pl.priority,
                    pl.price_includes_tax,
                    pl.effective_from,
                    pl.effective_to or "",
                    pl.is_default,
                    pl.is_active,
                ]
            )
    elif dataset_type == "price_list_items":
        writer.writerow(
            [
                "price_list_code",
                "variant_sku",
                "selling_price",
                "mrp",
                "minimum_selling_price",
                "effective_from",
                "effective_to",
                "is_active",
            ]
        )
        for pli in PriceListItem.objects.select_related("price_list", "variant"):
            writer.writerow(
                [
                    pli.price_list.code,
                    pli.variant.sku,
                    pli.selling_price,
                    pli.mrp if pli.mrp is not None else "",
                    pli.minimum_selling_price if pli.minimum_selling_price is not None else "",
                    pli.effective_from,
                    pli.effective_to or "",
                    pli.is_active,
                ]
            )
    elif dataset_type == "quantity_price_tiers":
        writer.writerow(
            [
                "price_list_code",
                "variant_sku",
                "minimum_quantity",
                "maximum_quantity",
                "pricing_method",
                "discount_percentage",
                "fixed_unit_price",
                "effective_from",
                "effective_to",
                "is_active",
            ]
        )
        for t in QuantityPriceTier.objects.select_related(
            "price_list_item__price_list", "price_list_item__variant"
        ):
            writer.writerow(
                [
                    t.price_list_item.price_list.code,
                    t.price_list_item.variant.sku,
                    t.minimum_quantity,
                    t.maximum_quantity or "",
                    t.pricing_method,
                    t.discount_percentage,
                    t.fixed_unit_price if t.fixed_unit_price is not None else "",
                    t.effective_from,
                    t.effective_to or "",
                    t.is_active,
                ]
            )
    elif dataset_type == "cost_prices":
        writer.writerow(
            [
                "variant_sku",
                "currency_code",
                "procurement_cost",
                "manufacturing_cost",
                "packaging_cost",
                "shipping_cost",
                "handling_cost",
                "other_cost",
                "effective_from",
                "effective_to",
                "is_active",
            ]
        )
        for cp in CostPrice.objects.select_related("variant", "currency"):
            writer.writerow(
                [
                    cp.variant.sku,
                    cp.currency.code,
                    cp.procurement_cost,
                    cp.manufacturing_cost,
                    cp.packaging_cost,
                    cp.shipping_cost,
                    cp.handling_cost,
                    cp.other_cost,
                    cp.effective_from,
                    cp.effective_to or "",
                    cp.is_active,
                ]
            )
    elif dataset_type == "pricing_rules":
        writer.writerow(
            [
                "code",
                "name",
                "description",
                "conditions",
                "actions",
                "priority",
                "is_stackable",
                "effective_from",
                "effective_to",
                "is_active",
            ]
        )
        for r in PricingRule.objects.all():
            writer.writerow(
                [
                    r.code,
                    r.name,
                    r.description,
                    json.dumps(r.conditions),
                    json.dumps(r.actions),
                    r.priority,
                    r.is_stackable,
                    r.effective_from,
                    r.effective_to or "",
                    r.is_active,
                ]
            )
    else:
        writer.writerow(
            [
                "source_currency",
                "target_currency",
                "exchange_rate",
                "source_reference",
                "effective_from",
                "effective_to",
                "is_active",
            ]
        )
        for er in CurrencyExchangeRate.objects.select_related("source_currency", "target_currency"):
            writer.writerow(
                [
                    er.source_currency.code,
                    er.target_currency.code,
                    er.exchange_rate,
                    er.source_reference,
                    er.effective_from,
                    er.effective_to or "",
                    er.is_active,
                ]
            )
    return buf.getvalue()

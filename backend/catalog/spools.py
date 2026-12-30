"""How many spools a product holds, and what one spool costs in a pack.

Read only: it repeats the prices of the shop, with GST, and never sets one.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.db.models import Prefetch

from catalog.models import AttributeValue, Product, ProductVariant
from catalog.services import public_products
from checkout.sellers import charges_gst, sales_gst_rate
from inventory.services import get_in_stock_variant_ids

_PACK_WEIGHT = re.compile(r"\(\s*(\d+)\s*[×x]\s*([^)]+?)\s*spools?\s*\)", re.IGNORECASE)
_PACK_NAME = re.compile(r"\s*\b\d+\s*(?:spools?\s*)?packs?\b", re.IGNORECASE)
_FILAMENT = re.compile(r"\s*\bfilaments?\b", re.IGNORECASE)


def _filaments() -> list[Product]:
    return list(
        public_products()
        .filter(product_type=Product.TYPE_FILAMENT, is_demo=False)
        .select_related("brand")
        .prefetch_related(
            Prefetch("variants", queryset=ProductVariant.objects.filter(is_active=True)),
            Prefetch(
                "attributes",
                queryset=AttributeValue.objects.filter(definition__code="net_weight"),
                to_attr="net_weight_values",
            ),
        )
    )


def _net_weight(product: Product) -> str:
    values = getattr(product, "net_weight_values", [])
    return str(values[0].value or "").strip() if values else ""


def spool_count(product: Product) -> int:
    """5 for “5 kg (5 × 1 kg spools)”, 1 for “1 kg”, 0 when the shop cannot know."""
    weight = _net_weight(product)
    if pack := _PACK_WEIGHT.search(weight):
        return int(pack[1])
    if not weight or _PACK_NAME.search(product.name) or product.is_bundle:
        return 0
    return 1


def _label(product: Product) -> str:
    """“PLA+” for both “AVN Nexora PLA+ Filament” and “AVN Nexora PLA+ 5 Spool Pack”."""
    name = product.name.replace(product.brand.name, "") if product.brand else product.name
    return " ".join(_FILAMENT.sub("", _PACK_NAME.sub("", name)).split())


def _lowest_price(product: Product) -> Decimal | None:
    """With GST, as customers pay it."""
    gst = charges_gst()
    prices = [
        (v.effective_price_inr * (100 + sales_gst_rate(v.gst_rate, gst=gst)) / 100).quantize(
            Decimal("0.01"), ROUND_HALF_UP
        )
        for v in product.variants.all()
    ]
    return min(prices) if prices else None


def spool_prices() -> dict[str, Any] | None:
    """The filament with the most pack sizes: one spool, then each pack with its saving."""
    groups: dict[str, dict[int, tuple[Decimal, Product]]] = {}
    for product in _filaments():
        spools, price = spool_count(product), _lowest_price(product)
        if not spools or price is None:
            continue
        sizes = groups.setdefault(_label(product), {})
        if spools not in sizes or price < sizes[spools][0]:
            sizes[spools] = (price, product)
    ready = {label: sizes for label, sizes in groups.items() if 1 in sizes and len(sizes) > 1}
    if not ready:
        return None
    label = min(ready, key=lambda name: (-len(ready[name]), ready[name][1][0], name))
    single, one = ready[label][1]
    stocked = set(get_in_stock_variant_ids())
    return {
        "label": label,
        "spool_size": _net_weight(one),
        "rows": [
            {
                "spools": spools,
                "price_inr": str(price),
                "each_inr": str((price / spools).quantize(Decimal("0.01"))),
                "saving_inr": str(max(single * spools - price, Decimal("0.00"))),
                "name": product.name,
                "slug": product.slug,
                "in_stock": any(variant.pk in stocked for variant in product.variants.all()),
            }
            for spools, (price, product) in sorted(ready[label].items())
        ],
    }


def range_numbers() -> list[dict[str, str]]:
    """Numbers for the About page, counted now. One that cannot be counted is left out."""
    products = _filaments()
    singles = [product for product in products if spool_count(product) == 1]
    numbers: list[dict[str, str]] = []
    if singles:
        numbers.append({"label": "Filament types", "value": str(len(singles))})
        colours = {
            product: len({v.colour.strip().lower() for v in product.variants.all() if v.colour})
            for product in singles
        }
        most = max(singles, key=lambda product: colours[product])
        if colours[most] > 1:
            numbers.append({"label": f"Colours of {_label(most)}", "value": str(colours[most])})
        sizes = {_net_weight(product) for product in singles}
        if len(sizes) == 1:
            numbers.append({"label": "Spool size", "value": sizes.pop()})
    packs = sorted({count for product in products if (count := spool_count(product)) > 1})
    if packs:
        words = [str(count) for count in packs]
        value = " and ".join([", ".join(words[:-1]), words[-1]]) if len(words) > 1 else words[0]
        numbers.append({"label": "Spools in a pack", "value": value})
    return numbers

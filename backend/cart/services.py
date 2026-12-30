from __future__ import annotations

from collections.abc import Iterable
from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from cart.models import Cart, CartItem, WishlistItem
from catalog.services import get_variant_info, get_variant_pictures, get_variants_by_ids
from integrations.shipping import delivery_estimate
from inventory.services import (
    get_held_quantities,
    get_stock_status_map,
    release_reservation,
    reserve_stock,
)
from shipping.areas import free_delivery_from

MAX_ITEM_QUANTITY = 10


def _ensure_session_key(request: HttpRequest) -> str:
    if not request.session.session_key:
        request.session.create()
    return str(request.session.session_key)


def get_or_create_cart(request: HttpRequest) -> Cart:
    if getattr(request.user, "is_authenticated", False):
        cart, _ = Cart.objects.get_or_create(user_id=request.user.pk)
        return cart
    session_key = _ensure_session_key(request)
    cart, _ = Cart.objects.get_or_create(session_key=session_key)
    return cart


def get_existing_cart(request: HttpRequest) -> Cart | None:
    if getattr(request.user, "is_authenticated", False):
        return get_cart_for_owner(user_id=request.user.pk)
    return get_cart_for_owner(session_key=request.session.session_key)


def _clean_personal_text(text: str, *, v_info: dict[str, Any]) -> str:
    """The text for a personalised product; "" for every other product."""
    label = v_info["personal_text_label"]
    if not label:
        return ""
    cleaned = " ".join(text.split())
    if not cleaned:
        raise ValidationError(
            f"{v_info['product_name']} is made with your text. "
            f"Open the product and fill in “{label}”."
        )
    longest = min(int(v_info["personal_text_max"]), 120)
    if len(cleaned) > longest:
        raise ValidationError(f"“{label}” can have at most {longest} characters.")
    if not cleaned.isprintable():
        raise ValidationError(f"“{label}” has a character that we cannot print.")
    return cleaned


def missing_personal_text(items: list[dict[str, Any]]) -> str:
    """Why this cart cannot be ordered yet, or "" when every text is there."""
    for item in items:
        if item["personal_text_label"] and not item["personal_text"]:
            return (
                f"{item['product_name']} is made with your text. Open the product, fill in "
                f"“{item['personal_text_label']}” and add it to your cart again."
            )
    return ""


def pieces_by_variant(items: Iterable[tuple[int, int]]) -> dict[int, int]:
    """All pieces of each variant: with several texts, one product has several cart lines."""
    pieces: dict[int, int] = {}
    for variant_id, quantity in items:
        pieces[variant_id] = pieces.get(variant_id, 0) + quantity
    return pieces


def get_cart_summary(cart: Cart) -> dict[str, Any]:
    """Read cart and re-validate current prices and stock availability."""
    items = list(cart.items.all())
    variant_ids = [item.variant_id for item in items]
    pieces = pieces_by_variant((item.variant_id, item.quantity) for item in items)
    variants_map = get_variants_by_ids(variant_ids)
    stock_map = get_stock_status_map(variant_ids)
    held = get_held_quantities(cart.owner_key()) if items else {}
    pictures = get_variant_pictures(variant_ids) if items else {}

    serialized_items: list[dict[str, Any]] = []
    warnings: list[str] = []
    subtotal = Decimal("0.00")
    weight = 0
    weight_missing = False

    from b2b.services import get_effective_unit_prices

    prices = get_effective_unit_prices(
        {
            variant_id: (quantity, Decimal(str(v_info["price_inr"])))
            for variant_id, quantity in pieces.items()
            if (v_info := variants_map.get(variant_id)) and v_info["is_active"]
        },
        user_id=cart.user_id,
    )
    for item in items:
        v_info = variants_map.get(item.variant_id)
        if not v_info or not v_info["is_active"]:
            warnings.append(f"Item variant #{item.variant_id} is no longer available.")
            continue

        current_price = prices[item.variant_id]
        if current_price != item.unit_price_snapshot:
            warnings.append(
                f"Price for {v_info['sku']} updated from ₹{item.unit_price_snapshot} "
                f"to ₹{current_price}."
            )
            item.unit_price_snapshot = current_price
            item.save(update_fields=["unit_price_snapshot"])

        s_info = stock_map.get(item.variant_id, {"status": "out_of_stock", "available": 0})
        # The cart's own hold is not "available" any more, not even the last piece it holds itself.
        holds_enough = held.get(item.variant_id, 0) >= pieces[item.variant_id]
        line_total = current_price * item.quantity
        subtotal += line_total
        if v_info.get("weight_grams"):
            weight += int(v_info["weight_grams"]) * item.quantity
        else:
            weight_missing = True

        serialized_items.append(
            {
                "line_id": item.pk,
                "variant_id": item.variant_id,
                "sku": v_info["sku"],
                "title": v_info["title"],
                "product_name": v_info["product_name"],
                "product_slug": v_info["product_slug"],
                "quantity": item.quantity,
                "unit_price_inr": str(current_price),
                "gst_rate": str(v_info["gst_rate"]),
                "line_total_inr": str(line_total),
                "stock_status": "in_stock" if holds_enough else s_info["status"],
                "colour_hex": v_info["colour_hex"],
                "personal_text_label": v_info["personal_text_label"],
                "personal_text": item.personal_text if v_info["personal_text_label"] else "",
                **pictures[item.variant_id],
            }
        )

    if problem := missing_personal_text(serialized_items):
        warnings.append(problem)

    free_from = free_delivery_from() if serialized_items else None
    return {
        "cart_id": cart.pk,
        "items": serialized_items,
        "subtotal_inr": str(subtotal),
        "warnings": warnings,
        # The same weight rule as checkout: an item without a weight makes it at least 1 kg.
        "delivery_from_inr": _delivery_from(weight, weight_missing) if serialized_items else None,
        "free_delivery_from_inr": str(free_from) if free_from is not None else None,
    }


def _delivery_from(weight: int, weight_missing: bool) -> str | None:
    price = delivery_estimate(max(weight, 1000) if weight_missing else weight)
    return None if price is None else str(price)


def _hold_again(cart: Cart, variant_id: int) -> None:
    """Hold what the cart still has of a product after one of its lines went."""
    owner_key = cart.owner_key()
    lines = CartItem.objects.filter(cart=cart, variant_id=variant_id)
    left = sum(lines.values_list("quantity", flat=True))
    if left and not get_held_quantities(owner_key).get(variant_id):
        return  # its time ran out: checkout takes what is in stock then
    try:
        if left:
            reserve_stock(variant_id=variant_id, owner_key=owner_key, quantity=left)
            return
    except ValidationError:
        pass  # staff took stock away since: taking a line out must still work
    release_reservation(owner_key=owner_key, variant_id=variant_id)


@transaction.atomic
def add_or_update_cart_item(
    *,
    cart: Cart,
    variant_id: int,
    quantity: int,
    personal_text: str | None = None,
    line_id: int | None = None,
    add: bool = False,
) -> CartItem:
    """Set how many of a product there are, or with ``add`` put that many more in the cart.

    A personalised product has one line per text. ``line_id`` names the line to change; without it
    the text does, and without a text the only line of that product.
    """
    if quantity <= 0 or quantity > MAX_ITEM_QUANTITY:
        raise ValidationError(f"Quantity must be between 1 and {MAX_ITEM_QUANTITY}.")

    v_info = get_variant_info(variant_id)
    if v_info is None:
        raise ValidationError("Variant not found or inactive.")

    # Two texts added at the same moment must both count for the stock that the cart holds.
    Cart.objects.select_for_update().get(pk=cart.pk)
    lines = list(CartItem.objects.filter(cart=cart, variant_id=variant_id))
    line: CartItem | None = None
    if line_id is not None:
        line = next((row for row in lines if row.pk == line_id), None)
        if line is None:
            raise ValidationError("This product is no longer in your cart.")
        text = line.personal_text
        if v_info["personal_text_label"]:
            text = _clean_personal_text(text, v_info=v_info)
    elif personal_text is None and len(lines) > 1 and v_info["personal_text_label"]:
        raise ValidationError(
            f"Your cart has {v_info['product_name']} with several texts. Change it in your cart."
        )
    else:
        kept = lines[0].personal_text if lines else ""
        text = _clean_personal_text(kept if personal_text is None else personal_text, v_info=v_info)
        line = next((row for row in lines if row.personal_text == text), None)

    # A line without a text, from before the product asked for one, or with a text that it no
    # longer asks for: the line with the right text takes its place.
    old = [
        row.pk for row in lines
        if line_id is None
        and row is not line
        and bool(row.personal_text) != bool(v_info["personal_text_label"])
    ]
    CartItem.objects.filter(pk__in=old).delete()
    others = sum(row.quantity for row in lines if row is not line and row.pk not in old)
    already = others + (line.quantity if line else 0)
    if add and line:
        quantity += line.quantity
    if add and already and others + quantity > MAX_ITEM_QUANTITY:
        raise ValidationError(
            f"Your cart already has {already} of {v_info['product_name']}. "
            f"You can order at most {MAX_ITEM_QUANTITY} at a time."
        )
    if others + quantity > MAX_ITEM_QUANTITY:
        raise ValidationError(
            f"You can order at most {MAX_ITEM_QUANTITY} of {v_info['product_name']}, "
            "all texts together."
        )

    try:
        reserve_stock(
            variant_id=variant_id,
            owner_key=cart.owner_key(),
            quantity=others + quantity,
        )
    except ValidationError as exc:
        if not (add and already):
            raise
        raise ValidationError(
            f"There is not enough stock for more. Your cart already has {already} of "
            f"{v_info['product_name']}."
        ) from exc

    if line is None:
        line = CartItem(cart=cart, variant_id=variant_id)
    line.quantity = quantity
    line.unit_price_snapshot = Decimal(str(v_info["price_inr"]))
    line.personal_text = text
    line.save()
    return line


@transaction.atomic
def remove_cart_item(*, cart: Cart, variant_id: int, line_id: int | None = None) -> None:
    """Take a product out of the cart: every line of it, or only ``line_id``."""
    Cart.objects.select_for_update().get(pk=cart.pk)
    lines = CartItem.objects.filter(cart=cart, variant_id=variant_id)
    (lines if line_id is None else lines.filter(pk=line_id)).delete()
    _hold_again(cart, variant_id)


@transaction.atomic
def merge_guest_cart(*, session_key: str | None, user_id: int) -> None:
    """Merge guest session cart items into the authenticated user's cart."""
    if not session_key:
        return
    guest_cart = Cart.objects.filter(session_key=session_key).first()
    if guest_cart is None:
        return

    user_cart, _ = Cart.objects.get_or_create(user_id=user_id)
    for g_item in guest_cart.items.order_by("variant_id", "pk"):  # lock order: inventory.services
        lines = list(CartItem.objects.filter(cart=user_cart, variant_id=g_item.variant_id))
        existing = next(
            (row for row in lines if g_item.personal_text in ("", row.personal_text)), None
        )
        others = sum(row.quantity for row in lines if row is not existing)
        new_qty = min(
            MAX_ITEM_QUANTITY - others,
            (existing.quantity if existing else 0) + g_item.quantity,
        )
        release_reservation(owner_key=guest_cart.owner_key(), variant_id=g_item.variant_id)
        try:
            add_or_update_cart_item(
                cart=user_cart,
                variant_id=g_item.variant_id,
                quantity=new_qty,
                personal_text=g_item.personal_text or None,
                line_id=existing.pk if existing else None,
            )
        except ValidationError:
            pass
    guest_cart.delete()


def handle_user_logged_in(sender: Any, request: HttpRequest, user: Any, **kwargs: Any) -> None:
    if request is not None and hasattr(request, "session"):
        merge_guest_cart(session_key=request.session.session_key, user_id=user.pk)


def list_wishlist(user_id: int) -> list[dict[str, Any]]:
    items = list(WishlistItem.objects.filter(user_id=user_id))
    variants_map = get_variants_by_ids([i.variant_id for i in items])
    stock_map = get_stock_status_map([i.variant_id for i in items])
    pictures = get_variant_pictures(list(variants_map))
    result = []
    for item in items:
        v = variants_map.get(item.variant_id)
        if not v:
            continue
        result.append(
            {
                "variant_id": item.variant_id,
                "sku": v["sku"],
                "title": v["title"],
                "product_name": v["product_name"],
                "product_slug": v["product_slug"],
                "price_inr": str(v["price_inr"]),
                "gst_rate": str(v["gst_rate"]),
                "stock_status": stock_map.get(item.variant_id, {}).get("status", "out_of_stock"),
                **pictures[item.variant_id],
            }
        )
    return result


def add_to_wishlist(*, user_id: int, variant_id: int) -> WishlistItem:
    if get_variant_info(variant_id) is None:
        raise ValidationError("Variant not found or inactive.")
    item, _ = WishlistItem.objects.get_or_create(user_id=user_id, variant_id=variant_id)
    return item


def remove_from_wishlist(*, user_id: int, variant_id: int) -> None:
    WishlistItem.objects.filter(user_id=user_id, variant_id=variant_id).delete()


@transaction.atomic
def save_cart_item_for_later(
    *, cart: Cart, variant_id: int, user_id: int, line_id: int | None = None
) -> None:
    if cart.user_id != user_id:
        raise ValidationError("This cart is not linked to your account.")
    lines = cart.items.filter(variant_id=variant_id)
    if not (lines if line_id is None else lines.filter(pk=line_id)).exists():
        return
    add_to_wishlist(user_id=user_id, variant_id=variant_id)
    remove_cart_item(cart=cart, variant_id=variant_id, line_id=line_id)


def get_cart_for_owner(
    *, user_id: int | None = None, session_key: str | None = None
) -> Cart | None:
    if user_id is not None:
        return Cart.objects.filter(user_id=user_id).first()
    if session_key:
        return Cart.objects.filter(session_key=session_key).first()
    return None


def clear_cart_items(cart_id: int) -> None:
    CartItem.objects.filter(cart_id=cart_id).delete()


@transaction.atomic
def purge_guest_carts(*, older_than: timedelta) -> int:
    """Delete guest carts (no account) untouched for ``older_than``, with their items and holds.

    A cart counts as touched when it or any of its items changed. Returns the carts deleted.
    """
    cutoff = timezone.now() - older_than
    recent = CartItem.objects.filter(updated_at__gte=cutoff).values("cart_id")
    stale = list(
        Cart.objects.filter(user_id__isnull=True, updated_at__lt=cutoff).exclude(pk__in=recent)
    )
    for cart in stale:
        release_reservation(owner_key=cart.owner_key())
    Cart.objects.filter(pk__in=[cart.pk for cart in stale]).delete()
    return len(stale)

"""Every admin list can be filtered, searched by name and opened from the home page's work list."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from django.contrib import admin
from django.contrib.auth.models import Group
from django.db import models
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils import timezone
from unfold.admin import ModelAdmin

from accounts.models import User
from accounts.rbac import (
    ROLE_INVENTORY_MANAGER,
    ROLE_MARKETING,
    ROLE_ORDER_MANAGER,
    ensure_rbac_groups,
)
from audit.models import AuditLog
from catalog.models import Brand, Category, Product, ProductVariant
from checkout.models import Seller
from common.admin_filters import _filtered_fields
from common.dashboard import attention_items
from editorial.models import SocialSettings
from inventory.models import InventoryLevel, Warehouse
from orders.models import Order, OrderNote
from promotions.models import Coupon, CouponRedemption
from shipping.models import DeliverySettings
from support.models import SupportTicket

pytestmark = pytest.mark.django_db
SCREENS = [(m, a) for m, a in admin.site._registry.items() if isinstance(a, ModelAdmin)]


@pytest.fixture
def boss() -> Client:
    user = User.objects.create_superuser(email="boss@avnnexora.in", password="x-Boss-Pass-1")
    client = Client()
    client.force_login(user)
    return client


def _staff(role: str) -> User:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email=f"{role[:5].lower()}@avnnexora.in", password="x", is_staff=True
    )
    user.groups.add(Group.objects.get(name=role))
    return user


def _variant(sku: str = "000123-01", name: str = "Silk Gold PLA") -> ProductVariant:
    brand, _ = Brand.objects.get_or_create(name="B", slug="b")
    category, _ = Category.objects.get_or_create(name="C", slug="c")
    product = Product.objects.create(
        name=name, slug=sku.lower(), product_type="filament", brand=brand, category=category
    )
    return ProductVariant.objects.create(
        product=product, sku=sku, title="1 kg", price_inr=Decimal("899.00")
    )


def _order(email: str = "buyer@example.com", **extra: object) -> Order:
    Seller.objects.get_or_create(defaults={"state_name": "Karnataka"})
    return Order.objects.create(customer_email=email, **extra)


def _shown(client: Client, model: type[models.Model], **query: str) -> list[object]:
    opts = model._meta
    url = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
    response = client.get(url, query)
    assert response.status_code == 200, (url, query)
    return list(response.context["cl"].result_list)


def test_every_choice_and_switch_can_be_filtered() -> None:
    missing = [
        f"{model._meta.label}.{field.name}"
        for model, screen in SCREENS
        for field in model._meta.fields
        if (field.choices or isinstance(field, models.BooleanField))
        and field.name not in _filtered_fields(screen.list_filter)
    ]
    assert missing == []


def test_every_list_opens_searches_and_filters(boss: Client) -> None:
    for model, screen in SCREENS:
        if model in (SocialSettings, DeliverySettings):  # one record: its list leads straight to it
            continue
        _shown(boss, model)
        _shown(boss, model, q="gold 12")
        for item in screen.list_filter:
            if isinstance(item, tuple) and "Range" in item[1].__name__:
                days = {f"{item[0]}_from": "2026-01-01", f"{item[0]}_to": "2026-12-31"}
                _shown(boss, model, **days)


def test_the_last_day_of_a_date_range_counts_in_full(boss: Client) -> None:
    order = _order()
    # 23:30 on 5 March in India
    Order.objects.filter(pk=order.pk).update(created_at=datetime(2026, 3, 5, 18, 0, tzinfo=UTC))
    assert _shown(boss, Order, created_at_from="2026-03-05", created_at_to="2026-03-05") == [order]
    assert _shown(boss, Order, created_at_to="2026-03-04") == []
    assert _shown(boss, Order, created_at_from="2026-03-06") == []
    assert _shown(boss, Order, created_at_from="not a date") == [order]


def test_stock_is_found_and_shown_by_sku_and_product_name(boss: Client) -> None:
    gold, other = _variant(), _variant("000999-01", "Matte Grey PETG")
    house = Warehouse.objects.create(name="Main", code="W1", city="BLR", state="KA", pin_code="1")
    level = InventoryLevel.objects.create(variant_id=gold.pk, warehouse=house)
    InventoryLevel.objects.create(variant_id=other.pk, warehouse=house)
    assert _shown(boss, InventoryLevel, q="000123-01") == [level]
    assert _shown(boss, InventoryLevel, q="silk gold") == [level]
    page = boss.get(reverse("admin:inventory_inventorylevel_changelist")).content.decode()
    assert "000123-01 - Silk Gold PLA" in page


def test_customer_names_stay_hidden_from_staff_without_the_users_screen() -> None:
    buyer = User.objects.create_user(email="secret.buyer@example.com", password="x")
    now = timezone.now()
    coupon = Coupon.objects.create(code="HI", valid_from=now, valid_until=now)
    CouponRedemption.objects.create(
        coupon=coupon, user_id=buyer.pk, customer_email="other@example.com",
        order=_order(),
        discount_inr=0,
    )
    client = Client()
    client.force_login(_staff(ROLE_MARKETING))
    assert _shown(client, CouponRedemption, q="secret.buyer") == []
    assert len(_shown(client, CouponRedemption, q="HI")) == 1


def test_names_of_a_page_are_read_in_one_query(
    boss: Client, django_assert_max_num_queries: object
) -> None:
    house = Warehouse.objects.create(name="Main", code="W1", city="BLR", state="KA", pin_code="1")
    for n in range(8):
        variant = _variant(f"0002{n:02}-01", f"Colour {n}")
        InventoryLevel.objects.create(variant_id=variant.pk, warehouse=house)
    with django_assert_max_num_queries(30) as seen:  # type: ignore[operator]
        _shown(boss, InventoryLevel)
    names = [q for q in seen.captured_queries if 'FROM "catalog_productvariant"' in q["sql"]]
    assert len(names) == 1


def test_products_with_gaps_are_found(boss: Client) -> None:
    bare = _variant().product
    full = _variant("000999-01", "Complete").product
    Product.objects.filter(pk=full.pk).update(
        image_url="https://example.com/a.jpg",
        description="d",
        meta_title="t",
        meta_description="m",
        weight_grams=1000,
    )
    for gap in ("picture", "description", "seo", "weight"):
        assert _shown(boss, Product, missing=gap) == [bare], gap
    full.variants.update(is_active=False)
    assert _shown(boss, Product, missing="variant") == [full]
    assert set(_shown(boss, Product, stock="out")) == {bare, full}
    assert _shown(boss, Product, stock="in") == []


def test_coupon_state_uses_the_switch_the_dates_and_the_limit(boss: Client) -> None:
    now, day = timezone.now(), timedelta(days=1)

    def coupon(code: str, start: datetime, end: datetime, **extra: object) -> Coupon:
        return Coupon.objects.create(code=code, valid_from=start, valid_until=end, **extra)

    live = coupon("LIVE", now - day, now + day)
    coupon("OFF", now - day, now + day, is_active=False)
    later = coupon("LATER", now + day, now + 2 * day)
    ended = coupon("ENDED", now - 2 * day, now - day)
    used = coupon("USED", now - day, now + day, total_limit=1, times_redeemed=1)
    for state, expected in (
        ("live", live),
        ("scheduled", later),
        ("expired", ended),
        ("used_up", used),
    ):
        assert _shown(boss, Coupon, state=state) == [expected], state


def test_bulk_switch_leaves_an_audit_line(boss: Client) -> None:
    brand = Brand.objects.create(name="Acme", slug="acme")
    boss.post(
        reverse("admin:catalog_brand_changelist"),
        {"action": "deactivate_selected", "_selected_action": [str(brand.pk)]},
    )
    line = AuditLog.objects.get(action="deactivate", model_name="catalog.Brand")
    assert (line.object_id, line.actor_email) == (str(brand.pk), "boss@avnnexora.in")


def test_a_product_is_switched_off_in_the_list(boss: Client) -> None:
    product = _variant().product
    data = {
        "form-TOTAL_FORMS": "1",
        "form-INITIAL_FORMS": "1",
        "form-0-id": str(product.pk),
        "form-0-is_featured": "on",
        "_save": "Save",
    }
    boss.post(reverse("admin:catalog_product_changelist"), data)
    product.refresh_from_db()
    assert (product.is_active, product.is_featured) == (False, True)


def test_each_number_on_the_home_page_is_the_length_of_its_list(boss: Client) -> None:
    late = _order(status=Order.STATUS_PAID)
    Order.objects.filter(pk=late.pk).update(created_at=timezone.now() - timedelta(days=3))
    _order("fresh@example.com", status=Order.STATUS_PAID)
    past = timezone.now() - timedelta(hours=1)
    SupportTicket.objects.create(
        customer_email="a@example.com",
        subject="s",
        category="order",
        first_response_due_at=past,
        resolution_due_at=past,
    )
    variant = _variant()
    house = Warehouse.objects.create(name="Main", code="W1", city="BLR", state="KA", pin_code="1")
    InventoryLevel.objects.create(variant_id=variant.pk, warehouse=house)

    request = RequestFactory().get("/admin/")
    request.user = User.objects.get(email="boss@avnnexora.in")
    items = attention_items(request)
    assert {i["label"] for i in items} >= {
        "Orders paid over 2 days ago, not shipped",
        "Tickets past a deadline",
        "Tickets nobody took",
        "Stock rows to reorder",
    }
    for item in items:
        response = boss.get(item["href"])
        assert response.status_code == 200, item
        assert response.context["cl"].result_count == item["count"], item
    assert "Needs attention" in boss.get(reverse("admin:index")).content.decode()


def test_variants_nobody_entered_stock_for_are_reported(boss: Client) -> None:
    missing, zero, plenty = _variant(), _variant("000998-01", "Zero"), _variant("000999-01", "Full")
    hidden = _variant("000997-01", "Hidden")
    Product.objects.filter(pk=hidden.product_id).update(is_active=False)
    house = Warehouse.objects.create(name="Main", code="W1", city="BLR", state="KA", pin_code="1")
    InventoryLevel.objects.create(variant_id=zero.pk, warehouse=house)
    InventoryLevel.objects.create(variant_id=plenty.pk, warehouse=house, quantity_on_hand=500)

    assert _shown(boss, ProductVariant, stock="missing") == [missing]
    assert set(_shown(boss, ProductVariant, stock="restock")) == {missing, zero}
    assert _shown(boss, Product, stock="missing") == [missing.product]

    home = boss.get(reverse("admin:index"))
    items = {i["label"]: i for i in home.context["avn_attention"]}
    item = items["Variants for sale with no stock entered"]
    assert item["count"] == 1
    card = next(k for k in home.context["avn_kpis"] if k["label"] == "Low or No Stock")
    assert card["value"] == "2"
    assert boss.get(card["href"]).context["cl"].result_count == 2

    request = RequestFactory().get("/admin/")
    request.user = _staff(ROLE_INVENTORY_MANAGER)
    link = next(i["href"] for i in attention_items(request) if "no stock entered" in i["label"])
    assert link.startswith(reverse("admin:inventory_inventorylevel_changelist"))


def test_the_work_list_shows_each_role_only_its_own_work() -> None:
    late = _order(status=Order.STATUS_PAID)
    Order.objects.filter(pk=late.pk).update(created_at=timezone.now() - timedelta(days=3))
    request = RequestFactory().get("/admin/")
    request.user = _staff(ROLE_INVENTORY_MANAGER)
    assert attention_items(request) == []


def test_order_managers_leave_notes_that_nobody_edits() -> None:
    order = _order()
    client = Client()
    client.force_login(_staff(ROLE_ORDER_MANAGER))
    session = client.session
    session["two_step"] = "done"
    session.save()
    url = reverse("admin:orders_order_changelist")
    data = {"action": "add_note_action", "_selected_action": [str(order.pk)]}
    assert "Save note" in client.post(url, data).content.decode()
    client.post(url, {**data, "apply": "1", "body": "Call before delivery"})
    note = OrderNote.objects.get()
    assert (note.order, note.author_email) == (order, "order@avnnexora.in")
    change = reverse("admin:orders_order_change", args=[order.pk])
    assert "Call before delivery" in client.get(change).content.decode()
    edit = reverse("admin:orders_ordernote_change", args=[note.pk])
    assert client.post(edit, {"body": "changed"}).status_code == 403

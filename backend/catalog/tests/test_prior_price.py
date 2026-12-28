"""The lowest price in the 30 days before a price reduction (E-Commerce Rules, rule 4(13))."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from audit.models import AuditLog
from catalog.models import ProductVariant, VariantPrice
from common.testing import make_variant

pytestmark = pytest.mark.django_db


def _history(variant, *rows: tuple[str, int]) -> ProductVariant:
    """Prices with how many days ago each began, oldest first; the last one is the present one."""
    VariantPrice.objects.filter(variant=variant).delete()
    for price, days in rows:
        VariantPrice.objects.create(
            variant=variant, price_inr=Decimal(price), since=timezone.now() - timedelta(days=days)
        )
    return ProductVariant.objects.get(pk=variant.pk)


@pytest.mark.parametrize(
    ("rows", "prior"),
    [
        ([("649", 90)], None),  # never cost anything else
        ([("799", 90), ("649", 0)], "799"),
        ([("799", 90), ("649", 60)], "799"),  # the 30 days before the reduction, not before today
        ([("599", 90), ("799", 20), ("649", 0)], "599"),  # 599 still applied 20 to 30 days before
        ([("599", 90), ("799", 40), ("649", 0)], "799"),  # 599 ended more than 30 days before
        ([("799", 20), ("699", 10), ("749", 5), ("649", 0)], "699"),
        ([("649", 90), ("799", 1)], "649"),  # after an increase
    ],
)
def test_prior_price(rows, prior):
    found = _history(make_variant(), *rows).prior_price_inr
    assert found == (Decimal(prior) if prior else None)


def _prices(variant) -> list[str]:
    return [str(row.price_inr) for row in variant.selling_prices.all()]


def test_every_way_to_save_a_price_is_recorded_once():
    variant = make_variant("799.00")
    assert _prices(variant) == ["799.00"]
    variant.save()
    variant.title = "Other"
    variant.save(update_fields=["title"])
    assert _prices(variant) == ["799.00"]
    variant.price_inr = Decimal("699")
    variant.save(update_fields=["price_inr"])  # the bulk discount in Django admin
    ProductVariant.objects.update_or_create(  # the product and price files
        sku=variant.sku, defaults={"price_inr": Decimal("649.00")}
    )
    assert _prices(variant) == ["649.00", "699.00", "799.00"]


def test_the_shop_gets_the_prior_price(client: Client):
    variant = _history(make_variant("649.00"), ("799", 90), ("649", 0))
    url = f"/api/v1/catalog/products/{variant.product.slug}/"
    assert client.get(url).json()["variants"][0]["prior_price_inr"] == "799.00"
    listed = client.get("/api/v1/catalog/products/").json()["results"][0]
    assert listed["variants"][0]["prior_price_inr"] == "799.00"


def test_lists_do_not_ask_the_database_once_per_product(client, django_assert_max_num_queries):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    make_variant()
    client.get("/api/v1/catalog/products/")
    with CaptureQueriesContext(connection) as one:
        client.get("/api/v1/catalog/products/")
    for _ in range(4):
        make_variant()
    with django_assert_max_num_queries(len(one)):
        client.get("/api/v1/catalog/products/")


def test_a_superuser_can_add_an_earlier_price_but_not_the_present_one(client: Client):
    client.force_login(User.objects.create_superuser(email="b@demo.invalid", password="x"))
    variant = _history(make_variant("649.00"), ("649", 5))
    url = reverse("admin:catalog_variantprice_add")

    def add(days: int):
        day = timezone.localtime() - timedelta(days=days)
        return client.post(url, {
            "variant": variant.pk, "price_inr": "799.00",
            "since_0": f"{day:%Y-%m-%d}", "since_1": f"{day:%H:%M:%S}",
        })  # fmt: skip

    assert "before the present price began" in add(1).content.decode()
    assert add(20).status_code == 302
    assert ProductVariant.objects.get(pk=variant.pk).prior_price_inr == Decimal("799.00")
    assert AuditLog.objects.filter(model_name="catalog.VariantPrice").count() == 1
    row = VariantPrice.objects.filter(variant=variant)[0]
    remove = reverse("admin:catalog_variantprice_delete", args=[row.pk])
    assert client.post(remove).status_code == 403

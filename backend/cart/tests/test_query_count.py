"""A fuller cart or a product with more colours asks the database no more often (PROD-013)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from accounts.models import User
from b2b.models import (
    BulkPriceTier,
    Organisation,
    OrganisationMembership,
    OrganisationPriceListItem,
)
from catalog.models import (
    AttributeDefinition,
    AttributeValue,
    Brand,
    Category,
    Product,
    ProductTypeAttribute,
    ProductVariant,
    VariantAttributeValue,
)
from inventory.models import Warehouse
from inventory.services import adjust_stock

pytestmark = pytest.mark.django_db


def _product(colours: int) -> tuple[Product, list[ProductVariant]]:
    kind = Product.TYPE_FILAMENT
    product = Product.objects.create(
        name=f"Filament {colours}",
        slug=f"filament-{colours}",
        product_type=kind,
        brand=Brand.objects.get_or_create(name="Brand", slug="brand")[0],
        category=Category.objects.get_or_create(name="Spools", slug="spools")[0],
    )
    hub, _ = Warehouse.objects.get_or_create(
        code="DEL-01",
        defaults={"name": "Hub", "city": "Delhi", "state": "DL", "pin_code": "110001"},
    )
    weight, _ = AttributeDefinition.objects.get_or_create(
        code="spool_size", defaults={"name": "Spool size", "product_type": kind}
    )
    finish, _ = AttributeDefinition.objects.get_or_create(
        code="finish", defaults={"name": "Finish", "product_type": kind}
    )
    ProductTypeAttribute.objects.get_or_create(product_type=kind, attribute=weight)
    AttributeValue.objects.create(product=product, definition=weight, value="1 kg")
    variants = []
    for number in range(colours):
        variant = ProductVariant.objects.create(
            product=product,
            sku=f"FIL-{colours}-{number}",
            title=f"Colour {number}",
            price_inr=Decimal("1000.00"),
        )
        VariantAttributeValue.objects.create(
            variant=variant, attribute=finish, value=f"Finish {number}"
        )
        adjust_stock(variant_id=variant.pk, warehouse=hub, quantity_delta=20)
        variants.append(variant)
    return product, variants


def _queries(client: Client, path: str) -> tuple[int, Any]:
    client.get(path)  # fills the caches
    with CaptureQueriesContext(connection) as seen:
        answer = client.get(path)
    assert answer.status_code == 200
    return len(seen), answer.json()


def test_a_product_page_with_many_colours() -> None:
    (one, _), (many, _) = _product(1), _product(5)
    client = Client()
    few, _ = _queries(client, f"/api/v1/catalog/products/{one.slug}/")
    same, page = _queries(client, f"/api/v1/catalog/products/{many.slug}/")
    assert same == few

    for number, variant in enumerate(page["variants"]):
        values = {item["code"]: item for item in variant["resolved_attributes"]}
        assert values["finish"]["value"] == f"Finish {number}"
        assert values["finish"]["source"] == "variant"
        assert (values["spool_size"]["value"], values["spool_size"]["source"]) == (
            "1 kg",
            "product",
        )


@pytest.mark.parametrize("company", [False, True])
def test_a_full_cart(company: bool) -> None:
    _, variants = _product(5)
    client = Client()
    user = User.objects.create_user(email="buyer@example.com", password=None)
    client.force_login(user)
    if company:
        organisation = Organisation.objects.create(
            legal_name="Buyer Works", status=Organisation.STATUS_VERIFIED
        )
        OrganisationMembership.objects.create(organisation=organisation, user_id=user.pk)
        OrganisationPriceListItem.objects.create(
            organisation=organisation,
            variant_id=variants[1].pk,
            min_quantity=1,
            negotiated_unit_price_inr=Decimal("700.00"),
        )
    for quantity, price in ((2, "900.00"), (3, "800.00")):
        BulkPriceTier.objects.create(
            variant_id=variants[0].pk, min_quantity=quantity, unit_price_inr=Decimal(price)
        )

    def add(variant: ProductVariant, quantity: int) -> None:
        body = {"variant_id": variant.pk, "quantity": quantity}
        answer = client.post("/api/v1/cart/items/", body, content_type="application/json")
        assert answer.status_code == 200, answer.content

    add(variants[0], 2)
    few, _ = _queries(client, "/api/v1/cart/")
    for variant in variants[1:]:
        add(variant, 3)
    same, cart = _queries(client, "/api/v1/cart/")
    assert same == few

    prices = [Decimal(item["unit_price_inr"]) for item in cart["items"]]
    negotiated = Decimal("700.00") if company else Decimal("1000.00")
    assert prices == [Decimal("900.00"), negotiated, *[Decimal("1000.00")] * 3]

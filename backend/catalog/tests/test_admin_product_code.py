from __future__ import annotations

import re
from decimal import Decimal

import pytest

from accounts.models import User
from catalog.models import Brand, Category, Product, ProductVariant


@pytest.mark.django_db
def test_product_list_shows_the_code_instead_of_the_pk_sorted_by_code(client, settings) -> None:
    settings.ALLOWED_HOSTS = ["*", "testserver", "localhost"]
    brand = Brand.objects.create(name="Code brand", slug="code-brand")
    category = Category.objects.create(name="Code category", slug="code-category")

    def product(name: str, *skus: str) -> Product:
        p = Product.objects.create(
            name=name, slug=name.lower(), product_type="filament", brand=brand, category=category
        )
        for sku in skus:
            ProductVariant.objects.create(product=p, sku=sku, title=sku, price_inr=Decimal("100"))
        return p

    # Created out of order: the list follows the code, not the PK. A draft without SKUs comes last.
    product("Second", "000002-01", "000002-02")
    product("Draft")
    product("First", "000001-01")
    product("Mixed", "000003-01", "OTHER-01")

    client.force_login(
        User.objects.create_superuser(
            email="admin-code@nexora.test", password="StrongPassword123!", full_name="Admin"
        )
    )
    page = client.get("/admin/catalog/product/").content.decode()

    def cells(text: str) -> list[str]:
        return re.findall(rf">\s*({text})\s*<", page)

    assert cells("Code") and not cells("PK")
    assert cells("First|Second|Mixed|Draft") == ["First", "Second", "Mixed", "Draft"]
    assert cells("000001|000002") == ["000001", "000002"]

    # Sorting by the Code column works too.
    assert client.get("/admin/catalog/product/?o=1").status_code == 200

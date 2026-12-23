"""Who can manage banners in Wagtail, and that a link cannot leave the shop unnoticed."""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from wagtail.models import Site

from accounts.rbac import ROLE_CONTENT_EDITOR, ROLE_FINANCE, ROLE_MARKETING, role_group
from banners.models import Banner, validate_link
from catalog.models import Brand, Category, Product, ProductVariant
from editorial.storefront import filament_types
from editorial.tests.test_home_3d import publish_home, storefront

pytestmark = pytest.mark.django_db
LIST = "/cms-admin/snippets/banners/banner/"


def staff(role):
    user = get_user_model().objects.create_user(
        email=f"{role.replace(' ', '-').lower()}@example.com", password=None, is_staff=True
    )
    user.groups.add(role_group(role))
    client = Client(HTTP_HOST=Site.objects.get(is_default_site=True).hostname)
    client.force_login(user)
    return client


@pytest.mark.parametrize("role", [ROLE_CONTENT_EDITOR, ROLE_MARKETING])
def test_editors_add_and_hide_banners_but_do_not_delete_them(role):
    client = staff(role)
    assert client.get(LIST).status_code == 200
    data = {
        "name": "Packs", "placement": "announcement", "order": 1, "is_active": "on",
        "title": "Ask for a quote", "media": "image",
    }  # fmt: skip
    client.post(f"{LIST}add/", data)
    banner = Banner.objects.get()
    client.post(f"{LIST}edit/{banner.pk}/", {**data, "is_active": ""})
    banner.refresh_from_db()
    assert banner.is_active is False
    client.post(f"{LIST}delete/{banner.pk}/")
    assert Banner.objects.count() == 1


def test_other_roles_cannot_open_wagtail():
    assert staff(ROLE_FINANCE).get(LIST).status_code == 302


@pytest.mark.parametrize(
    "link", ["//evil.example", "/\t/evil.example", "/\\evil.example", "http://a.b", "javascript:x"]
)
def test_unsafe_links_are_refused(link):
    with pytest.raises(ValidationError):
        validate_link(link)


def test_the_filament_strip_lists_real_filaments_without_packs(client):
    brand = Brand.objects.create(name="AVN Nexora", slug="avn-nexora-strip")
    picture = "https://res.cloudinary.com/a/image/upload/v1/pla.webp"
    pla = Category.objects.create(name="PLA", slug="pla-strip", menu_image_url=picture)
    for name, kind, demo in [
        ("AVN Nexora PLA Matte Filament", "filament", False),
        ("AVN Nexora PLA Matte 5 Spool Pack", "filament", False),
        ("AVN Nexora Demo Filament", "filament", True),
        ("AVN Nexora Nozzle", "spare_part", False),
    ]:
        product = Product.objects.create(
            name=name, slug=name.lower().replace(" ", "-"), product_type=kind, brand=brand,
            category=pla, is_demo=demo,
        )  # fmt: skip
        for number, colour in enumerate(["#1a1a1a", "#e0202a"]):
            ProductVariant.objects.create(
                product=product, sku=f"{product.pk}-{number}", title=colour, colour_hex=colour,
                price_inr=1,
            )  # fmt: skip
    expected = [{"label": "PLA Matte", "href": "/categories/pla-strip", "hex": "#e0202a"}]
    assert filament_types() == expected
    section = ("section", {"kind": "categories", "title": "Shop by category"})
    site, _home = publish_home(body=[section])
    payload = storefront(client, site)
    assert payload["filaments"] == expected
    cards = next(item for item in payload["sections"] if item["kind"] == "categories")["links"]
    card = next(card for card in cards if card["label"] == "PLA")
    assert card["menu_image"].endswith("/v1/pla.webp")


def test_the_endpoint_needs_no_sign_in():
    assert Client().get(reverse("banner-list")).status_code == 200

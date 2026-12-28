"""Services page, WhatsApp and social pages, Top Brands and the tidier menu."""

from __future__ import annotations

import json
from importlib import import_module

import pytest
from django.apps import apps
from django.core.exceptions import ValidationError
from django.core.management import call_command
from wagtail.images import get_image_model
from wagtail.images.tests.utils import get_test_image_file
from wagtail.models import Site

from catalog.models import Brand
from checkout.sellers import get_default_seller, show_phone
from cms.models import AboutSettings
from cms.policy_values import fill_policy_values
from common.testing import make_variant
from editorial.content_pages import SERVICE_ROWS
from editorial.models import EditorialHomePage, ServicesPage, SocialSettings
from editorial.social import social_links, whatsapp_link

Image = get_image_model()
pytestmark = pytest.mark.django_db
MOVE = import_module("editorial.migrations.0008_menu_services_social")


def _storefront(client) -> dict:
    return client.get("/api/v2/cms/storefront/", HTTP_HOST="localhost").json()


def _hrefs(links: list[dict]) -> list[str]:
    return [link["href"] for link in links]


@pytest.mark.parametrize(
    ("typed", "shown"),
    [
        ("9876543210", "+91 98765 43210"),
        ("09876543210", "+91 98765 43210"),
        ("+91-98765-43210", "+91 98765 43210"),
        ("+1 202 555 0100", "+1 202 555 0100"),
        ("", ""),
    ],
)
def test_phone_numbers_read_the_same_everywhere(typed, shown) -> None:
    assert show_phone(typed) == shown


def test_contacts_in_a_policy_become_links_once() -> None:
    seller = get_default_seller()
    seller.contact_email, seller.contact_phone = "shop@example.com", "9876543210"
    seller.save()
    html = fill_policy_values(
        '<p>{{company_email}} or {{company_phone}}. <a href="mailto:x@example.com">x@example.com'
        "</a>. PIN 560100.</p>",
        html=True,
    )
    assert html == (
        '<p><a href="mailto:shop@example.com">shop@example.com</a> or '
        '<a href="tel:+919876543210">+91 98765 43210</a>. '
        '<a href="mailto:x@example.com">x@example.com</a>. PIN 560100.</p>'
    )


def test_social_names_become_links_and_youtube_asks_to_subscribe() -> None:
    row = SocialSettings(instagram="@avnnexora", youtube="avnnexora", x="")
    row.full_clean()
    row.save()
    assert social_links([]) == [
        {
            "kind": "instagram",
            "label": "Instagram",
            "href": "https://www.instagram.com/avnnexora",
            "follow": "https://www.instagram.com/avnnexora",
        },
        {
            "kind": "youtube",
            "label": "YouTube",
            "href": "https://www.youtube.com/@avnnexora",
            "follow": "https://www.youtube.com/@avnnexora?sub_confirmation=1",
        },
    ]
    with pytest.raises(ValidationError):
        SocialSettings(facebook="javascript:alert(1)").full_clean()


def test_whatsapp_uses_the_sellers_number_unless_it_has_its_own() -> None:
    assert whatsapp_link("") is None
    link = whatsapp_link("+91 98765 43210")
    assert link and link["href"].startswith("https://wa.me/919876543210?text=Hi%20AVN")
    row = SocialSettings.objects.create(whatsapp_number="9123456780", whatsapp_message="")
    link = whatsapp_link("+91 98765 43210")
    assert link and link["href"] == "https://wa.me/919123456780"
    row.whatsapp_visible = False
    row.save()
    assert whatsapp_link("+91 98765 43210") is None


def test_a_new_shop_has_the_services_page_and_menu(client) -> None:
    call_command("seed_storefront", publish=True)
    page = ServicesPage.objects.get()
    page.save_revision().publish()
    data = client.get("/api/v2/cms/services/").json()
    titles = [service["title"] for service in data["services"]]
    assert "Rapid prototyping" in titles and "Vacuum casting" not in titles  # not offered yet
    assert len(data["steps"]) == 4
    navigation = _storefront(client)["navigation"]
    assert navigation[0]["href"] == "/"
    assert "/services" in _hrefs(navigation) and "/orders" not in str(navigation)


def test_top_brands_shows_with_a_second_brand_on_sale(client) -> None:
    call_command("seed_storefront", publish=True)
    first = make_variant()
    Brand.objects.create(name="Empty Brand", slug="empty-brand")
    assert "/brands" not in str(_storefront(client)["navigation"])
    second = make_variant()
    data = _storefront(client)
    entry = next(link for link in data["navigation"] if link["href"] == "/brands")
    assert f"/shop?brand={first.product.brand.slug}" in _hrefs(entry["children"])
    assert f"/shop?brand={second.product.brand.slug}" in _hrefs(entry["children"])
    assert "Empty Brand" not in str(data["brands"])


def test_migration_tidies_the_live_menu_and_the_draft() -> None:
    site = Site.objects.get(is_default_site=True)
    support = {
        "label": "Support",
        "href": "/support",
        "children": [
            {"label": "Compare Products", "href": "/compare"},
            {"label": "Order History", "href": "/orders"},
            {"label": "My Quotations", "href": "/quotes"},
        ],
    }
    links = [
        ("group", {"label": "Shop", "href": "/shop", "children": []}),
        ("group", {"label": "Custom 3D Printing", "href": "/custom-print", "children": []}),
        ("group", {"label": "Corporate Orders", "href": "/b2b", "children": []}),
        ("group", support),
    ]
    home = EditorialHomePage(title="Shop", slug="shop-home", navigation=links, footer=links)
    site.root_page.add_child(instance=home)
    home.save_revision().publish()
    AboutSettings.objects.create(
        social_links=[{"label": "YouTube", "href": "https://youtube.com/@avnnexora"}]
    )
    for _ in range(2):  # the second run changes nothing
        MOVE.tidy_links(apps, None)
        MOVE.add_services(apps, None)
        MOVE.move_social(apps, None)

    home = EditorialHomePage.objects.get(pk=home.pk)
    draft = home.latest_revision.as_object()
    for page in (home, draft):
        assert [str(block.value["href"]) for block in page.navigation] == [
            "/", "/shop", "/services", "/brands", "/support",
        ]
        footer = {block.value["href"]: block.value["children"] for block in page.footer}
        assert [child["href"] for child in footer["/support"]] == ["/quotes"]
        assert [child["href"] for child in footer["/shop"]] == ["/", "/brands"]
        assert [child["href"] for child in footer["/services"]][1:] == ["/custom-print", "/b2b"]
    assert ServicesPage.objects.live().child_of(home).count() == 1
    assert SocialSettings.objects.get().youtube == "https://youtube.com/@avnnexora"


def test_an_empty_menu_stays_empty() -> None:
    assert MOVE.tidy([], footer=False) == []
    assert json.dumps(MOVE.tidy([], footer=True)) == "[]"


def test_a_service_shows_its_labels_and_our_photos(client) -> None:
    call_command("seed_storefront", publish=True)
    page = ServicesPage.objects.get()
    photo = Image.objects.create(title="Bracket", file=get_test_image_file())
    rows = list(page.services.raw_data)
    rows[0]["value"]["pictures"] = [
        {"image": pk, "alt_text": "A grey bracket", "decorative": False}
        for pk in (photo.pk, 999_999)  # the second was deleted
    ]
    page.services = json.dumps(rows)
    page.save()

    shown = client.get("/api/v2/cms/services/", HTTP_HOST="localhost").json()["services"]

    assert [row["title"] for row in shown] == [row[1] for row in SERVICE_ROWS if row[0]]
    assert shown[0]["materials"] == SERVICE_ROWS[0][3]
    assert [picture["alt"] for picture in shown[0]["pictures"]] == ["A grey bracket"]
    assert shown[0]["pictures"][0]["srcset"].count("w") >= 2
    assert shown[1]["pictures"] == []


def test_the_longer_texts_leave_an_edited_page_alone() -> None:
    lengthen = import_module("editorial.migrations.0010_longer_services")
    call_command("seed_storefront")
    page = ServicesPage.objects.get()

    def write(titles):
        blank = {"text": "Old", "link_label": "Go", "href": "/shop", "visible": True}
        page.services = json.dumps(
            [{"type": "service", "value": {**blank, "title": title}} for title in titles]
        )
        page.save()
        lengthen.lengthen(apps, None)
        page.refresh_from_db()
        return [block.value["title"] for block in page.services]

    assert write(["My own service"]) == ["My own service"]
    assert write(lengthen.FIRST_TITLES) == [row[1] for row in SERVICE_ROWS]
    page.save_revision()
    assert write(lengthen.FIRST_TITLES) == lengthen.FIRST_TITLES

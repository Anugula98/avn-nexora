"""The legal name shows only where staff tick it, and the API does not send it anywhere else."""

from __future__ import annotations

import json
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core import mail
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ensure_rbac_groups
from audit.models import AuditLog
from catalog.models import Product
from checkout.models import SHOP_NAME, Seller
from checkout.sellers import get_default_seller, hide_legal_name, seller_snapshot
from checkout.serializers import PublicSellerSerializer, public_seller
from cms.models import Page
from cms.policy_values import fill_policy_values
from common.testing import make_variant
from editorial.models import EditorialHomePage, PolicyPage
from invoices.services import _seller_name
from notifications.models import EmailTemplate
from notifications.services import dispatch_notification
from orders.models import Order

pytestmark = pytest.mark.django_db
LEGAL, COMPANY = "Asha Rao", "Asha & Co"
MAKER = f"{LEGAL}, trading as {COMPANY}, 1 Main Road, Bengaluru 560001"


@pytest.fixture
def seller() -> Seller:
    row = get_default_seller()
    row.legal_name, row.trade_name, row.pan = LEGAL, COMPANY, "AABCA0000A"
    row.contact_email, row.address = "shop@example.com", "1 Main Road,\nBengaluru 560001"
    row.save()
    return row


def _tick(seller: Seller, *places: str) -> None:
    seller.legal_name_places = list(places)
    seller.save()


@pytest.mark.parametrize(
    ("text", "public"),
    [
        (MAKER, f"{COMPANY}, 1 Main Road, Bengaluru 560001"),
        ("Asha & Co, run by ASHA  RAO.", "Asha & Co."),
        ("Asha & Co (Asha Rao), Bengaluru", "Asha & Co, Bengaluru"),
        ("Asha Rao (Asha & Co)", "Asha & Co"),
        ("Asha\nRao", "Asha & Co"),
        ("Natasha Raonic", "Natasha Raonic"),
        ("", ""),
    ],
)
def test_the_company_name_replaces_the_legal_name(seller, text, public) -> None:
    assert hide_legal_name(text, seller, "products") == public
    _tick(seller, "products")
    assert hide_legal_name(text, seller, "products") == text


def test_html_links_and_similar_names_stay_whole(seller) -> None:
    html = '<p>Asha&nbsp;Rao, trading as Asha &amp; Co <a href="/x?n=Asha Rao">a</a></p>'
    assert hide_legal_name(html, seller, "policies", html=True) == (
        '<p>Asha &amp; Co <a href="/x?n=Asha Rao">a</a></p>'
    )
    one_word = Seller(legal_name="Asha", trade_name="Asha Prints")
    text = "Asha Prints, asha@example.com, https://example.com/asha, by Asha."
    assert hide_legal_name(text, one_word, "about") == (
        "Asha Prints, asha@example.com, https://example.com/asha, by Asha Prints."
    )


def test_a_missing_company_name_never_falls_back_to_the_legal_name(seller) -> None:
    seller.trade_name = ""
    assert seller.company_name == SHOP_NAME
    assert PublicSellerSerializer(seller).data["trade_name"] == SHOP_NAME


def test_product_page(seller) -> None:
    product = make_variant().product
    Product.objects.filter(pk=product.pk).update(manufacturer=MAKER, packer_importer=LEGAL)
    url = f"/api/v1/catalog/products/{product.slug}/"
    page = APIClient().get(url)
    assert page.json()["manufacturer"] == f"{COMPANY}, 1 Main Road, Bengaluru 560001"
    assert LEGAL not in page.content.decode()
    _tick(seller, "products")
    assert APIClient().get(url).json()["manufacturer"] == MAKER


def test_staff_read_the_stored_text_so_an_edit_does_not_lose_it(seller) -> None:
    product = make_variant().product
    Product.objects.filter(pk=product.pk).update(manufacturer=MAKER)
    client = APIClient()
    client.force_authenticate(User.objects.create_superuser(email="a@example.com", password="x"))
    url = f"/api/v1/admin/catalog/products/{product.pk}/"
    assert client.get(url).json()["manufacturer"] == MAKER


def _policies() -> None:
    root = EditorialHomePage.get_first_root_node()
    home = EditorialHomePage(title="Shop", slug="shop-legal")
    root.add_child(instance=home)
    text = "<p>{{company_name}}, run by {{legal_name}}.</p><p>This shop is run by Asha Rao.</p>"
    home.add_child(
        instance=PolicyPage(
            title="Terms", slug="terms", policy_text=text, search_description=f"By {LEGAL}"
        )
    )
    Page.objects.create(
        title="Old", slug="old", body=LEGAL, page_type="legal", status=Page.STATUS_PUBLISHED
    )


def test_policy_pages(seller) -> None:
    _policies()
    urls = ["/api/v1/cms/pages/terms/", "/api/v1/cms/pages/old/", "/api/v1/cms/legal/"]
    for url in urls:
        response = APIClient().get(url)
        assert response.status_code == 200
        assert LEGAL not in response.content.decode(), url
    body = APIClient().get(urls[0]).json()["body_html"]
    assert "<p>Asha &amp; Co.</p>" in body
    assert "This shop is run by Asha &amp; Co." in body
    assert LEGAL not in APIClient().get("/api/v2/pages/?fields=*").content.decode()
    _tick(seller, "policies")
    assert "Asha &amp; Co, run by Asha Rao." in APIClient().get(urls[0]).json()["body_html"]
    assert fill_policy_values("{{legal_name}}") == LEGAL


@pytest.mark.parametrize("place", ["footer", "about", "search"])
def test_the_company_details_carry_only_the_ticked_place(seller, place) -> None:
    url = "/api/v1/cms/about/"
    assert LEGAL not in APIClient().get(url).content.decode()
    _tick(seller, place)
    data = APIClient().get(url).json()
    names = data["contact"]["legal_names"]
    assert names == {name: LEGAL if name == place else "" for name in names}
    assert data["structured_data"]["mainEntity"].get("legalName") == (
        LEGAL if place == "search" else None
    )
    assert json.dumps(data).count(LEGAL) == (2 if place == "search" else 1)


def test_order_and_invoice_pages_but_never_the_invoice_itself(seller) -> None:
    assert LEGAL not in str(PublicSellerSerializer(seller).data)
    kept = seller_snapshot(seller)
    old = {name: kept[name] for name in PublicSellerSerializer.Meta.fields} | {"trade_name": ""}
    assert public_seller(old, seller)["trade_name"] == SHOP_NAME
    assert public_seller(old, seller)["legal_name"] == ""
    assert _seller_name(kept) == f"{COMPANY} ({LEGAL})"  # the PDF does not follow the setting
    _tick(seller, "orders")
    assert PublicSellerSerializer(seller).data["legal_name"] == LEGAL
    assert public_seller(old, seller)["legal_name"] == LEGAL


def test_emails(seller) -> None:
    EmailTemplate.objects.update_or_create(
        event_key="order_placed",
        defaults={"subject_template": "From Asha Rao", "body_template": "Hi {customer_name}, "
                  "thanks from Asha Rao."},
    )
    context = {"order_number": "AVN-1", "total_inr": Decimal("5"), "customer_name": "Asha Rao"}

    def send():
        dispatch_notification(
            event_key="order_placed", recipient_email="a@example.com", context=context
        )
        return mail.outbox[-1]

    hidden = send()
    assert hidden.subject == f"From {COMPANY}"
    assert hidden.body.startswith(f"Hi {LEGAL}, thanks from {COMPANY}.")  # a customer keeps theirs
    assert f"\n{COMPANY}\n" in hidden.body
    _tick(seller, "emails")
    shown = send()
    assert f"{COMPANY} ({LEGAL})" in shown.body
    assert "Asha &amp; Co (Asha Rao)" in shown.alternatives[0][0]


def test_staff_tick_the_places_and_it_is_logged(client, seller) -> None:
    ensure_rbac_groups()
    user = User.objects.create_user(email="co@avnnexora.in", password="x-2026-Pass", is_staff=True)
    user.groups.add(Group.objects.get(name=ROLE_FINANCE))
    client.force_login(user)
    url = reverse("admin:checkout_seller_change", args=[seller.pk])
    response = client.get(url)
    assert "Show the legal name in" in response.content.decode()
    form = response.context["adminform"].form
    data = {k: v for k, v in form.initial.items() if v}
    data |= {"tax_registration": "pan", "legal_name_places": ["footer", "policies"]}
    assert client.post(url, data).status_code == 302
    seller.refresh_from_db()
    assert seller.legal_name_places == ["footer", "policies"]
    entry = AuditLog.objects.get(model_name="checkout.Seller", action="update")
    assert entry.new_values["legal_name_places"] == ["footer", "policies"]
    data.pop("legal_name_places")
    assert client.post(url, data).status_code == 302
    seller.refresh_from_db()
    assert seller.legal_name_places == []
    seller.legal_name_places = ["everywhere"]
    with pytest.raises(ValidationError):
        seller.full_clean()


def test_the_email_for_a_return_by_post_names_the_company() -> None:
    from returns.services import _send_it_back_text

    row = get_default_seller()
    row.legal_name, row.trade_name = LEGAL, ""
    row.address = f"{LEGAL}\n1 Test Road"
    text = _send_it_back_text(Order(order_number="T-1", seller=row), ["Vase"])
    assert LEGAL not in text
    assert "AVN Nexora" in text and "1 Test Road" in text
    row.legal_name_places = ["emails"]
    assert LEGAL in _send_it_back_text(Order(order_number="T-1", seller=row), ["Vase"])

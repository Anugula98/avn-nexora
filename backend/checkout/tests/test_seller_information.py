"""Made by us, the Seller information page and the warning about the legal name."""

from __future__ import annotations

import csv
import io
from typing import Any

import pytest
from bs4 import BeautifulSoup
from django.contrib.messages import get_messages
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.management import call_command
from django.test import RequestFactory
from django.urls import reverse
from rest_framework.test import APIClient

from audit.models import AuditLog
from catalog.models import Product
from catalog.services import export_products_csv, import_products_csv
from checkout.models import Seller
from checkout.sellers import get_default_seller, legal_name_warnings
from common.testing import make_variant
from editorial.models import AboutPage, PolicyPage
from editorial.wagtail_hooks import warn_about_the_legal_name
from notifications.models import EmailTemplate

pytestmark = pytest.mark.django_db
LEGAL, COMPANY = "Asha Rao", "Asha & Co"
SELLER_PAGE = "/api/v1/cms/seller/"


@pytest.fixture
def seller() -> Seller:
    row = get_default_seller()
    row.legal_name, row.trade_name, row.pan = LEGAL, COMPANY, "AABCA0000A"
    row.contact_email, row.address = "shop@example.com", "1 Main Road,\nBengaluru 560001"
    row.bank_account_number = "000111222333"
    row.save()
    return row


def _tick(seller: Seller, *places: str) -> None:
    seller.legal_name_places = list(places)
    seller.save()


def _form_data(response) -> dict[str, object]:
    """What the browser would send back from an edit page without any change."""
    data: dict[str, object] = {}
    for field in BeautifulSoup(response.content, "html.parser").select(
        "input[name], textarea[name], select[name]"
    ):
        name, kind = str(field["name"]), field.get("type")
        if "__prefix__" in name or kind in ("submit", "file"):
            continue
        if kind in ("checkbox", "radio") and not field.has_attr("checked"):
            continue
        if field.name == "select":
            data[name] = [o.get("value", "") for o in field.select("option[selected]")]
        elif field.name == "textarea":
            data[name] = field.text.removeprefix("\n")
        else:
            data[name] = field.get("value", "on" if kind == "checkbox" else "")
    data.pop("csrfmiddlewaretoken", None)
    return data


def _warnings(response) -> list[str]:
    return [str(m) for m in get_messages(response.wsgi_request) if m.level_tag == "warning"]


def test_made_by_us_follows_the_seller_record(seller) -> None:
    product = make_variant().product
    Product.objects.filter(pk=product.pk).update(manufacturer="Old text, 9 Old Road")
    url = f"/api/v1/catalog/products/{product.slug}/"

    def shown() -> str:
        return APIClient().get(url).json()["manufacturer"]

    assert shown() == "Old text, 9 Old Road"
    Product.objects.filter(pk=product.pk).update(made_by_us=True)
    assert shown() == f"{COMPANY}, 1 Main Road, Bengaluru 560001"
    seller.address = "2 New Road, Mysuru 570001"
    seller.save()
    assert shown() == f"{COMPANY}, 2 New Road, Mysuru 570001"
    _tick(seller, "products")
    assert shown() == f"{COMPANY} ({LEGAL}), 2 New Road, Mysuru 570001"
    product.refresh_from_db()
    assert product.manufacturer == "Old text, 9 Old Road"  # kept for when the tick goes


def test_staff_tick_many_products_at_once(admin_client, seller) -> None:
    products = [make_variant().product for _ in range(2)]
    url = reverse("admin:catalog_product_changelist")
    data = {"action": "mark_made_by_us", "_selected_action": [p.pk for p in products]}
    admin_client.post(url, data)
    assert Product.objects.filter(made_by_us=True).count() == 2
    entry = AuditLog.objects.get(model_name="catalog.Product", object_id="bulk")
    assert entry.new_values["made_by_us"] is True
    admin_client.post(url, data)  # nothing left to change, nothing more to log
    assert AuditLog.objects.filter(model_name="catalog.Product", object_id="bulk").count() == 1
    admin_client.post(url, data | {"action": "mark_not_made_by_us"})
    assert not Product.objects.filter(made_by_us=True).exists()


def test_the_product_file_has_the_tick_and_an_older_file_keeps_it() -> None:
    header = "product_name,product_type,brand,category,sku,price_inr,gst_rate,hsn_code"
    row = "Vase,printed_product,AVN Nexora,Decor,V-1,449,0,3926"

    def load(more: str = "", cell: str = "") -> dict[str, object]:
        return import_products_csv(csv_text=f"{header}{more}\n{row}{cell}\n", actor=None)

    assert load(",made_by_us", ",true")["errors"] == []
    assert Product.objects.get().made_by_us
    exported = next(csv.DictReader(io.StringIO(export_products_csv())))
    assert exported["made_by_us"] == "true"
    load()
    assert Product.objects.get().made_by_us
    assert load(",made_by_us", ",perhaps")["imported"] == 0
    load(",made_by_us", ",false")
    assert not Product.objects.get().made_by_us


def test_the_seller_page_shows_only_public_details(seller) -> None:
    response = APIClient().get(SELLER_PAGE)
    page = response.json()
    assert page["company_name"] == COMPANY
    assert page["address"] == "1 Main Road, Bengaluru 560001"
    assert (page["email"], page["legal_name"]) == ("shop@example.com", "")
    assert (page["gst_registered"], page["gstin"]) == (False, "")
    assert (page["complaints_name"], page["complaints_email"]) == ("", "")
    body = response.content.decode()
    assert not [secret for secret in (LEGAL, seller.pan, "000111222333") if secret in body]

    _tick(seller, "about", "footer")
    assert APIClient().get(SELLER_PAGE).json()["legal_name"] == ""
    seller.complaints_name, seller.complaints_email = "Ravi, support lead", "ravi@example.com"
    _tick(seller, "seller")
    page = APIClient().get(SELLER_PAGE).json()
    assert page["legal_name"] == LEGAL
    assert page["complaints_name"] == "Ravi, support lead"
    assert page["complaints_email"] == "ravi@example.com"


def test_the_warning_says_what_customers_see(seller) -> None:
    text = f"Sold by {LEGAL}."
    assert legal_name_warnings({"policies": [f"Sold by {COMPANY}.", ""], None: []}) == []
    (hidden,) = legal_name_warnings({"policies": [text]})
    assert "company name instead" in hidden
    (always,) = legal_name_warnings({None: [text]})
    assert "customers will see it here" in always
    _tick(seller, "policies")
    (ticked,) = legal_name_warnings({"policies": [text]})
    assert '"Policy pages" is ticked' in ticked
    # A name split by a tag is not replaced on the page, so it may not be called hidden.
    _tick(seller)
    (split,) = legal_name_warnings({"policies": ["<p>Asha <b>Rao</b></p>"]})
    assert "customers will see it here" in split


def test_no_warning_when_both_names_are_the_same_or_the_company_holds_the_legal_name(
    seller,
) -> None:
    seller.trade_name = LEGAL
    seller.save()
    assert legal_name_warnings({None: [LEGAL]}) == []
    seller.trade_name = f"{LEGAL} Prints"
    seller.save()
    assert legal_name_warnings({None: [f"Made by {LEGAL} Prints"]}) == []
    assert legal_name_warnings({None: [f"Made by {LEGAL}"]}) != []


def test_saving_a_product_warns_and_still_saves(admin_client, seller) -> None:
    product = make_variant(hsn_code="3926").product
    Product.objects.filter(pk=product.pk).update(product_type="printed_product")
    url = reverse("admin:catalog_product_change", args=[product.pk])
    data = _form_data(admin_client.get(url))
    response = admin_client.post(url, data | {"manufacturer": f"{LEGAL}, 1 Main Road"})
    assert response.status_code == 302, response.context["adminform"].form.errors
    assert "company name instead" in " ".join(_warnings(response))
    product.refresh_from_db()
    assert product.manufacturer == f"{LEGAL}, 1 Main Road"
    data = _form_data(admin_client.get(url)) | {"manufacturer": "", "meta_title": f"By {LEGAL}"}
    assert "customers will see it here" in " ".join(_warnings(admin_client.post(url, data)))
    data = _form_data(admin_client.get(url)) | {"meta_title": "Vase"}
    assert _warnings(admin_client.post(url, data)) == []


def test_saving_an_email_warns(admin_client, seller) -> None:
    template, _ = EmailTemplate.objects.update_or_create(
        event_key="welcome", defaults={"subject_template": "Hello", "body_template": "Hello"}
    )
    url = reverse("admin:notifications_emailtemplate_change", args=[template.pk])
    data = _form_data(admin_client.get(url)) | {"body_template": f"Regards, {LEGAL}"}
    response = admin_client.post(url, data)
    assert response.status_code == 302, response.context["errors"]
    assert "company name instead" in " ".join(_warnings(response))


def test_saving_a_page_in_wagtail_warns(admin_client, seller) -> None:
    call_command("seed_storefront", "--publish")
    policy, about = PolicyPage.objects.first(), AboutPage.objects.get()

    def save(page) -> str:
        url = f"/cms-admin/pages/{page.pk}/edit/"
        response = admin_client.post(url, _form_data(admin_client.get(url)))
        assert response.status_code == 302, response.context["form"].errors
        return " ".join(_warnings(response))

    PolicyPage.objects.filter(pk=policy.pk).update(policy_text="<p>Plain</p>")
    policy.refresh_from_db()
    policy.save_revision()
    assert "legal name" not in save(policy)
    policy.policy_text = f"<p>Sold by {LEGAL}</p>"
    policy.save_revision()
    assert "company name instead" in save(policy)
    policy.title = f"Terms of {LEGAL}"
    policy.save_revision()
    assert "customers will see it here" in save(policy)

    # The browser draws the boxes of the About page, so here the step after saving runs alone.
    request: Any = RequestFactory().post("/")
    request.session = {}
    request._messages = FallbackStorage(request)
    about.points = [("point", f"Printed by {LEGAL}")]
    warn_about_the_legal_name(request, about)
    assert "company name instead" in " ".join(map(str, request._messages))

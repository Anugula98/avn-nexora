"""What the product page needs: facts, printer fit, print settings, and "Notify me"."""

from decimal import Decimal

import pytest
from django.core import mail
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.services import export_user_data, request_account_deletion
from catalog.models import (
    AttributeDefinition,
    AttributeGroup,
    AttributeValue,
    Brand,
    Category,
    Product,
    ProductFitNote,
    ProductKeyFact,
    ProductVariant,
    StockAlert,
)
from catalog.stock_alerts import send_due_alerts
from inventory.models import Warehouse
from inventory.services import adjust_stock
from media_master.models import MediaAsset, MediaLink

pytestmark = pytest.mark.django_db
ALERTS = "/api/v1/catalog/stock-alerts/"


@pytest.fixture(autouse=True)
def _empty_cache():
    cache.clear()


@pytest.fixture
def variant() -> ProductVariant:
    product = Product.objects.create(
        name="TPU 95A",
        slug="tpu-95a",
        product_type="filament",
        brand=Brand.objects.create(name="AVN Nexora", slug="avn-nexora"),
        category=Category.objects.create(name="TPU", slug="tpu"),
    )
    return ProductVariant.objects.create(
        product=product,
        sku="TPU-RED",
        title="Red / 1 kg",
        colour="Red",
        price_inr=Decimal("1499"),
        mrp_inr=Decimal("3299"),
    )


def add_stock(variant: ProductVariant, quantity: int = 5) -> None:
    warehouse, _ = Warehouse.objects.get_or_create(
        code="T", defaults={"name": "Test", "is_active": True}
    )
    adjust_stock(variant_id=variant.pk, warehouse=warehouse, quantity_delta=quantity, reason="test")


def detail(variant: ProductVariant) -> dict:
    response = APIClient().get(f"/api/v1/catalog/products/{variant.product.slug}/")
    assert response.status_code == 200
    return response.json()


def ask(variant_id: int, email: str = "buyer@example.com"):
    return APIClient().post(ALERTS, {"variant_id": variant_id, "email": email}, format="json")


def test_a_product_without_the_new_details_has_empty_ones(variant):
    data = detail(variant)
    assert (data["description_heading"], data["key_facts"], data["printer_fit"]) == ("", [], [])


def test_the_api_gives_facts_fit_settings_and_picture_details(variant):
    product = variant.product
    ProductKeyFact.objects.create(product=product, icon="grip", title="Second", position=2)
    ProductKeyFact.objects.create(
        product=product, icon="flex", title="Flexible", note="95A", position=1
    )
    ProductFitNote.objects.create(product=product, kind="warning", title="Dry it", note="Sealed")
    AttributeValue.objects.create(
        product=product,
        definition=AttributeDefinition.objects.create(
            code="nozzle_temperature",
            name="Nozzle",
            group=AttributeGroup.objects.create(code="print-settings", name="Print Settings"),
            data_type="range",
            unit="°C",
            validation_rules={"min": 180, "max": 300},
        ),
        value="210-240",
    )
    asset = MediaAsset.objects.create(
        asset_code="a",
        name="Render",
        secure_url="https://res.cloudinary.com/x/a.webp",
        is_illustration=True,
    )
    MediaLink.objects.create(variant=variant, media_asset=asset, media_role="lifestyle")

    data = detail(variant)
    assert [fact["title"] for fact in data["key_facts"]] == ["Flexible", "Second"]
    assert data["key_facts"][0] == {"icon": "flex", "title": "Flexible", "note": "95A"}
    assert data["printer_fit"] == [{"kind": "warning", "title": "Dry it", "note": "Sealed"}]
    settings = next(g for g in data["grouped_specifications"] if g["code"] == "print-settings")
    nozzle = settings["attributes"][0]
    assert (nozzle["value"], nozzle["unit"]) == ("210-240", "°C")
    assert (nozzle["scale_min"], nozzle["scale_max"]) == (180, 300)
    assert data["media"][0]["is_illustration"] is True
    assert data["media"][0]["role"] == "lifestyle"


def test_a_request_is_saved_once(variant):
    for email in ("Buyer@Example.com", "buyer@example.com"):
        response = ask(variant.pk, email)
        assert response.status_code == 201
        assert response.json() == {"status": "saved"}
    assert [a.email for a in StockAlert.objects.all()] == ["buyer@example.com"]
    with pytest.raises(IntegrityError), transaction.atomic():
        StockAlert.objects.create(variant=variant, email="buyer@example.com")


def test_a_bad_address_an_unknown_and_an_available_variant_are_refused(variant):
    assert ask(variant.pk, "not-an-address").status_code == 400
    assert ask(999_999).status_code == 400
    add_stock(variant)
    response = ask(variant.pk)
    assert response.status_code == 400
    assert "in stock now" in response.json()["detail"]
    variant.is_active = False
    variant.save()
    assert ask(variant.pk).status_code == 400
    assert not StockAlert.objects.exists()


def test_repeated_requests_are_limited(variant):
    codes = [ask(variant.pk, f"b{number}@example.com").status_code for number in range(11)]
    assert codes == [201] * 10 + [429]


def test_one_email_when_the_variant_is_back(variant, settings, django_capture_on_commit_callbacks):
    settings.FRONTEND_URL = "https://shop.example"
    ask(variant.pk)
    assert send_due_alerts() == 0

    add_stock(variant)
    with django_capture_on_commit_callbacks(execute=True):
        assert send_due_alerts() == 1
    assert send_due_alerts() == 0
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["buyer@example.com"]
    assert mail.outbox[0].subject == "Back in stock: TPU 95A (Red / 1 kg)"
    assert "https://shop.example/products/tpu-95a?sku=TPU-RED" in mail.outbox[0].body
    assert StockAlert.objects.get().notified_at is not None

    add_stock(variant, -5)  # sold out again: a new request is a new email
    assert ask(variant.pk).status_code == 201
    assert StockAlert.objects.filter(notified_at=None).count() == 1


def test_a_hidden_product_sends_nothing(variant):
    ask(variant.pk)
    add_stock(variant)
    Product.objects.update(is_active=False)
    assert send_due_alerts() == 0
    assert StockAlert.objects.get().notified_at is None


def test_export_and_deletion_include_the_requests(variant):
    user = User.objects.create_user(email="buyer@example.com", password="StrongPassword!2026")
    ask(variant.pk)
    # The address is not confirmed yet, so it may be someone else's.
    assert export_user_data(user=user)["stock_alerts"] == []
    user.is_email_verified = True
    user.save()
    assert export_user_data(user=user)["stock_alerts"][0]["sku"] == "TPU-RED"
    request_account_deletion(user=user, password="StrongPassword!2026")
    assert not StockAlert.objects.exists()


def test_admin_edits_the_details_and_only_reads_the_requests(variant, admin_client):
    ask(variant.pk)
    page = admin_client.get(reverse("admin:catalog_product_change", args=[variant.product_id]))
    html = page.content.decode()
    for name in ("description_heading", "key_facts-TOTAL_FORMS", "printer_fit-TOTAL_FORMS"):
        assert name in html
    listing = admin_client.get(reverse("admin:catalog_stockalert_changelist"))
    assert "buyer@example.com" in listing.content.decode()
    assert admin_client.get(reverse("admin:catalog_stockalert_add")).status_code == 403


def test_a_copied_product_keeps_its_details(variant, admin_client):
    ProductKeyFact.objects.create(product=variant.product, title="Flexible")
    ProductFitNote.objects.create(product=variant.product, title="Brass nozzle")
    admin_client.post(
        reverse("admin:catalog_product_changelist"),
        {"action": "duplicate_products", "_selected_action": [variant.product_id]},
    )
    copy = Product.objects.get(slug="tpu-95a-copy")
    assert copy.key_facts.get().title == "Flexible"
    assert copy.printer_fit.get().title == "Brass nozzle"

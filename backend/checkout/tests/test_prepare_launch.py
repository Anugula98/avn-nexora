"""One command sets up what the law asks for and lists what only the owner can finish."""

from __future__ import annotations

from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from audit.models import AuditLog
from catalog.models import Brand, Category, Product, ProductVariant
from catalog.services import get_variant_label_data
from checkout.models import Seller
from checkout.sellers import get_default_seller, seller_information
from editorial.models import PolicyPage
from editorial.policy_texts import POLICY_TEXTS
from labels.models import LabelTemplate

pytestmark = [pytest.mark.django_db]
CONTACT = {"complaints_name": "Asha Rao", "complaints_email": "complaints@example.com"}


@pytest.fixture(autouse=True)
def _pages():
    call_command("seed_storefront", publish=True)


@pytest.fixture
def variant() -> ProductVariant:
    product = Product.objects.create(
        name="Rocket Model",
        slug="rocket",
        product_type="printed_product",
        short_description="A display rocket for young space fans.",
        brand=Brand.objects.create(name="AVN", slug="avn"),
        category=Category.objects.create(name="Minis", slug="minis"),
    )
    return ProductVariant.objects.create(
        product=product, sku="ROCKET", title="White", price_inr=Decimal("507.63"), hsn_code="9503"
    )


def run(**options) -> str:
    out = StringIO()
    call_command("prepare_launch", stdout=out, **options)
    return out.getvalue()


def test_it_sets_up_the_seller_the_label_and_the_drafts(variant) -> None:
    Seller.objects.filter(pk=get_default_seller().pk).update(
        legal_name="Asha Rao Kumar", trade_name="Asha Prints", legal_name_places=["emails"]
    )
    run(**CONTACT)
    seller = Seller.objects.get()
    assert seller.legal_name_places[0] == "emails"  # what staff ticked stays
    assert {"products", "policies", "footer", "seller", "orders"} <= set(seller.legal_name_places)
    page = seller_information()
    assert page["legal_name"] == "Asha Rao Kumar"
    assert page["complaints_name"] == "Asha Rao"
    assert LabelTemplate.objects.filter(code="legal-100x150").exists()
    assert PolicyPage.objects.filter(slug__in=POLICY_TEXTS).count() == len(POLICY_TEXTS)
    variant.refresh_from_db()
    assert variant.mrp_inr is None  # only when asked

    draft = PolicyPage.objects.get(slug="fair-shopping").get_latest_revision_as_object()
    draft.policy_text = "<p>Checked on 1 January 2027.</p>"
    draft.save_revision()
    run()  # again: keeps the contact and the draft that staff changed
    assert AuditLog.objects.filter(action="seller.prepared_for_launch").count() == 1
    seller.refresh_from_db()
    assert seller.complaints_email == "complaints@example.com"
    latest = PolicyPage.objects.get(slug="fair-shopping").get_latest_revision_as_object()
    assert latest.policy_text == "<p>Checked on 1 January 2027.</p>"


def test_it_lists_what_is_open(variant) -> None:
    before = Seller.objects.filter(pk=get_default_seller().pk).values().get()
    text = run(check=True)
    for part in (
        "enter the GSTIN",
        "legal name is still the shop name",
        "name of the contact for complaints",
        "publish the draft of",
        "no MRP",
        "HSN code does not fit the kind of product: ROCKET",
        "sounds like a toy, which needs a BIS licence: rocket",
    ):
        assert part in text, part
    assert Seller.objects.values().get() == before  # --check changes nothing
    Seller.objects.update(gstin="29XXXXX0000X1Z4")
    assert "replace the made-up GSTIN" in run(check=True)


def test_the_mrp_is_the_price_with_gst(variant) -> None:
    text = run(fill_mrp=True)
    variant.refresh_from_db()
    assert variant.mrp_inr == Decimal("599.00")
    assert "no MRP" not in text
    Seller.objects.update(gstin="29XXXXX0000X1Z4")
    label = get_variant_label_data(variant.pk)
    assert label is not None and label["selling_price_inr"] == Decimal("599.00")
    ProductVariant.objects.filter(pk=variant.pk).update(mrp_inr=Decimal("550"))
    assert "MRP is below the price with GST: ROCKET" in run(check=True)


def test_a_wrong_email_is_refused() -> None:
    with pytest.raises(CommandError):
        run(complaints_email="nobody")
    assert Seller.objects.filter(complaints_email="nobody").count() == 0

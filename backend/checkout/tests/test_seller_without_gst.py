"""A seller who is not registered for GST may not collect it (launch gate L-75).

Owner, 2026-12-16: sell without GST until registered. An empty GSTIN on the seller is the switch.
Every test here failed before, except the two that keep what a registered seller does.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Product
from catalog.services import compare_products
from checkout.checks import check_seller_details
from checkout.sellers import get_default_seller
from checkout.tests.test_checkout import _setup_checkout_cart
from common.testing import make_order, make_variant, pdf_text
from invoices.models import Invoice
from invoices.services import issue_credit_note, issue_invoice_for_order, render_invoice_pdf
from orders.models import Order
from pricing.master_services import calculate_sku_margin
from printing.models import ModelConfiguration
from quotations.models import QuoteRequest
from quotations.services import send_manual_quote
from quotations.tests.test_quotations_workflow import _setup_configured_model

pytestmark = pytest.mark.django_db

ADDRESS = {
    "recipient_name": "A", "phone": "9999999999", "line1": "MG Rd",
    "city": "Pune", "state": "Maharashtra", "pin_code": "411001",
}


@pytest.fixture(autouse=True)
def private_files(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path


def _gstin(value: str) -> None:
    seller = get_default_seller()
    seller.gstin = value
    seller.save()


def _order(client: APIClient) -> tuple[dict, Order]:
    res = client.post(
        "/api/v1/checkout/sessions/",
        {"customer_email": "c@demo.avnnexora.invalid", "address": ADDRESS},
        format="json",
    )
    assert res.status_code == 201, res.json()
    session = res.json()
    done = client.post(
        f"/api/v1/checkout/sessions/{session['session_token']}/confirm/", {}, format="json"
    )
    assert done.status_code == 200, done.json()
    return session, Order.objects.get()


def test_an_order_has_no_gst_from_cart_to_credit_note() -> None:
    client = APIClient()
    variant = _setup_checkout_cart(client)
    _gstin("")
    assert Decimal(client.get("/api/v1/cart/").json()["items"][0]["gst_rate"]) == 0

    session, order = _order(client)
    assert session["tax_inr"] == session["igst_inr"] == "0.00"
    assert Decimal(session["total_inr"]) == 1000 + Decimal(session["shipping_inr"])
    assert (order.tax_inr, order.lines.get().gst_rate) == (0, 0)
    assert order.total_inr == Decimal(session["total_inr"])

    invoice = issue_invoice_for_order(order_id=order.pk)
    assert (invoice.tax_inr, invoice.total_inr) == (0, order.total_inr)
    text = pdf_text(render_invoice_pdf(invoice, order_number=order.order_number))
    assert "INVOICE" in text
    for word in ("TAX INVOICE", "CGST", "IGST", "0.00%", "Taxable"):
        assert word not in text
    assert "not registered for GST" in text
    note = issue_credit_note(invoice_id=invoice.pk, amount_inr=Decimal("500"), reason="Return")
    assert note.tax_inr == 0

    # The rate stays in the catalogue, for the day the seller registers.
    variant.refresh_from_db()
    assert variant.gst_rate == Decimal("18.00")


def test_the_catalogue_and_the_price_api_show_no_gst() -> None:
    variant = _setup_checkout_cart(APIClient())
    _gstin("")
    client = APIClient()
    product = client.get(f"/api/v1/catalog/products/{variant.product.slug}/").json()
    assert Decimal(product["variants"][0]["gst_rate"]) == 0
    price = client.get(f"/api/v1/pricing/resolve/?sku={variant.sku}").json()
    assert price["gst_breakdown"]["total_tax_inr"] == "0.00"
    assert price["gst_breakdown"]["final_total_inr"] == price["line_gross"]
    tax = client.post(
        "/api/v1/tax/estimate/",
        {"amount_inr": "100", "gst_rate": "18", "price_includes_tax": False},
        format="json",
    ).json()
    assert tax["total_tax_inr"] == "0.00"
    assert calculate_sku_margin(variant=variant)["gst_collected"] == "0.00"
    other = make_variant()
    Product.objects.filter(pk=other.product_id).update(product_type="filament")
    compared = compare_products([variant.product_id, other.product_id])
    assert [Decimal(p["gst_rate"]) for p in compared["products"]] == [0, 0]


def test_a_print_quote_and_estimate_have_no_gst() -> None:
    _gstin("")
    buyer = User.objects.create_user(email="q@demo.avnnexora.invalid", password=None)
    configuration = ModelConfiguration.objects.get(pk=_setup_configured_model(user=buyer))
    quote = QuoteRequest.objects.create(
        customer=buyer, customer_email=buyer.email, configuration_id=configuration.pk,
        model_file_id=configuration.model_file_id, status=QuoteRequest.STATUS_UNDER_REVIEW,
    )
    sent = send_manual_quote(quote=quote, actor=None, final_subtotal_inr=Decimal("1000"))
    assert (sent.gst_rate_percent, sent.gst_amount_inr, sent.final_total_inr) == (0, 0, 1000)

    res = APIClient().post(
        "/api/v1/pricing/estimate/",
        {"volume_cm3": "50", "material_code": "pla", "infill_percent": 20, "quantity": 1},
        format="json",
    )
    assert res.status_code == 200, res.json()
    assert Decimal(res.json()["breakdown"]["gst_amount_inr"]) == 0


def test_new_default_seller_has_no_placeholder_gstin_and_charges_no_gst() -> None:
    from checkout.sellers import charges_gst

    assert not charges_gst()
    seller = get_default_seller()
    assert seller.gstin == ""
    assert not charges_gst()


def test_a_registered_seller_still_charges_gst() -> None:
    client = APIClient()
    _setup_checkout_cart(client)
    _gstin("29AABCA0000A1Z5")
    session, order = _order(client)
    assert session["igst_inr"] == "197.82"  # 18% of 1000 and of 99 delivery
    invoice = issue_invoice_for_order(order_id=order.pk)
    text = pdf_text(render_invoice_pdf(invoice, order_number=order.order_number))
    assert "TAX INVOICE" in text and "18.00%" in text
    assert "Delivery (GST 18%)" in text and "Reverse charge" in text
    assert "27-Maharashtra" in text  # rule 46: the place of supply with its code
    assert invoice.total_inr == order.total_inr


def test_an_order_taken_with_gst_keeps_it_on_the_invoice() -> None:
    client = APIClient()
    _setup_checkout_cart(client)
    _gstin("29AABCA0000A1Z5")
    _, order = _order(client)
    _gstin("")
    invoice = issue_invoice_for_order(order_id=order.pk)
    assert (invoice.tax_inr, invoice.total_inr) == (Decimal("197.82"), order.total_inr)
    text = pdf_text(render_invoice_pdf(invoice, order_number=order.order_number))
    assert "IGST" in text and "197.82" in text


def test_an_empty_gstin_is_not_a_placeholder() -> None:
    _gstin("")
    assert "gstin" not in str(check_seller_details(None, databases=["default"])[0].msg)


def test_the_invoice_email_does_not_say_gst() -> None:
    from notifications.services import get_or_create_template

    template = get_or_create_template("invoice_ready")
    assert "GST" not in template.subject_template + template.body_template
    assert Invoice.objects.count() == 0 and make_order("1.00").tax_inr == 0

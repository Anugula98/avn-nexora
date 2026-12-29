"""A2: the shop's typed client trusts the OpenAPI schema, so real responses must match it.

Each test calls an endpoint and validates the body against the schema published for that
endpoint: a missing field, an undocumented field or a wrong type fails. Endpoints that still
declare a free-form object are refused here, because then the client types check nothing.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import pytest
from django.contrib.auth.models import Group
from django.db import connection
from django.test.utils import CaptureQueriesContext
from drf_spectacular.generators import SchemaGenerator
from jsonschema import Draft4Validator
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ensure_rbac_groups
from checkout.sellers import get_default_seller
from common.testing import make_order, make_variant
from inventory.models import Warehouse
from inventory.services import adjust_stock
from invoices.services import issue_invoice_for_order
from orders.models import OrderAddress, OrderLine
from payments.models import Payment, ReconciliationMismatch
from returns.models import ReturnRequest
from shipping.models import Shipment, TrackingEvent

pytestmark = pytest.mark.django_db

ADDRESS = {
    "recipient_name": "Asha",
    "phone": "9999999999",
    "line1": "MG Road",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pin_code": "560001",
}


@pytest.fixture(scope="module")
def openapi() -> dict[str, Any]:
    return SchemaGenerator().get_schema(request=None, public=True)


def _strict(node: Any) -> Any:
    """OpenAPI 3.0 to JSON Schema: honour `nullable`, and refuse undocumented fields."""
    if isinstance(node, list):
        return [_strict(item) for item in node]
    if not isinstance(node, dict):
        return node
    out = {key: _strict(value) for key, value in node.items() if key != "nullable"}
    if isinstance(out.get("properties"), dict) and "additionalProperties" not in out:
        out["additionalProperties"] = False
    return {"anyOf": [out, {"type": "null"}]} if node.get("nullable") is True else out


def assert_matches(openapi: dict[str, Any], path: str, method: str, response: Any) -> None:
    assert response.status_code < 300, response.json()
    operation = openapi["paths"][f"/api/v1{path}"][method]
    content = operation["responses"][str(response.status_code)]["content"]["application/json"]
    schema = content["schema"]
    assert schema not in ({}, {"type": "object", "additionalProperties": {}}), (
        f"{method.upper()} {path} publishes no response shape"
    )
    document = _strict({**schema, "components": openapi["components"]})
    errors = [
        f"{'/'.join(map(str, error.absolute_path)) or 'body'}: {error.message}"
        for error in Draft4Validator(document).iter_errors(response.json())
    ]
    assert not errors, errors


@pytest.fixture
def customer() -> User:
    return User.objects.create_user(email="contract@demo.avnnexora.invalid", password="x-Pass-2026")


@pytest.fixture
def client(customer: User) -> APIClient:
    api = APIClient()
    api.force_authenticate(user=customer)
    return api


@pytest.fixture
def finance() -> Iterator[APIClient]:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email="contract-fin@demo.avnnexora.invalid", password="x-Pass-2026", is_staff=True
    )
    user.groups.add(Group.objects.get(name=ROLE_FINANCE))
    api = APIClient()
    api.force_authenticate(user=user)
    yield api


@pytest.fixture
def variant() -> Any:
    variant = make_variant("500.00")
    variant.product.product_type = "accessory"
    variant.product.save()
    warehouse = Warehouse.objects.create(
        name="W", code="CT-WH", city="Bengaluru", state="Karnataka", pin_code="560001"
    )
    adjust_stock(
        variant_id=variant.pk, warehouse=warehouse, quantity_delta=20, reason="contract"
    )
    return variant


def _order(customer: User, variant: Any, **extra: Any) -> Any:
    order = make_order(user_id=customer.pk, customer_email=customer.email, **extra)
    OrderAddress.objects.create(order=order, **ADDRESS)
    OrderLine.objects.create(
        order=order,
        variant_id=variant.pk,
        sku=variant.sku,
        name="Filament",
        variant_title="1kg",
        quantity=2,
        unit_price_inr=Decimal("500.00"),
        gst_rate=Decimal("18.00"),
        line_total_inr=Decimal("1000.00"),
    )
    return order


def test_cart_and_wishlist(openapi, client, variant) -> None:
    added = client.post("/api/v1/cart/items/", {"variant_id": variant.pk, "quantity": 2})
    assert added.json()["items"], added.json()
    assert_matches(openapi, "/cart/items/", "post", added)
    assert_matches(openapi, "/cart/", "get", client.get("/api/v1/cart/"))
    assert_matches(openapi, "/cart/badges/", "get", client.get("/api/v1/cart/badges/"))
    wished = client.post("/api/v1/wishlist/", {"variant_id": variant.pk})
    assert wished.json()
    assert_matches(openapi, "/wishlist/", "post", wished)
    assert_matches(openapi, "/wishlist/", "get", client.get("/api/v1/wishlist/"))
    removed = client.delete(f"/api/v1/cart/items/{variant.pk}/")
    assert_matches(openapi, "/cart/items/{variant_id}/", "delete", removed)


def test_checkout_confirmation(openapi, client, customer, variant, settings) -> None:
    settings.PAYMENT_PROVIDER = "fake"
    client.post("/api/v1/cart/items/", {"variant_id": variant.pk, "quantity": 1})
    session = client.post(
        "/api/v1/checkout/sessions/",
        {"customer_email": customer.email, "address": ADDRESS},
        format="json",
    )
    assert_matches(openapi, "/checkout/sessions/", "post", session)
    confirmed = client.post(
        f"/api/v1/checkout/sessions/{session.json()['session_token']}/confirm/", {}, format="json"
    )
    assert_matches(openapi, "/checkout/sessions/{session_token}/confirm/", "post", confirmed)
    number = confirmed.json()["order"]["order_number"]
    again = client.post(f"/api/v1/payments/orders/{number}/initiate/", {}, format="json")
    path = next(p for p in openapi["paths"] if re.fullmatch(r"/api/v1/payments/.*initiate/", p))
    assert_matches(openapi, path.removeprefix("/api/v1"), "post", again)


def test_orders_returns_and_tracking(openapi, client, customer, variant) -> None:
    order = _order(customer, variant, status="delivered")
    assert_matches(openapi, "/orders/", "get", client.get("/api/v1/orders/"))

    tracking_url = f"/api/v1/orders/{order.order_number}/tracking/"
    tracking_path = "/orders/{order_number}/tracking/"
    unshipped = client.post(tracking_url, {}, format="json")
    assert unshipped.json()["shipment"] is None
    assert_matches(openapi, tracking_path, "post", unshipped)
    shipment = Shipment.objects.create(order=order, awb_number="AWB-CT-1", courier="Demo")
    TrackingEvent.objects.create(
        shipment=shipment,
        courier_status="In Transit",
        location="Hub",
        description="",
        event_key="ct-1",
    )
    shipped = client.get(tracking_url)
    assert shipped.json()["shipment"]["events"]
    assert_matches(openapi, tracking_path, "get", shipped)

    created = client.post(
        "/api/v1/returns/",
        {
            "order_id": order.pk,
            "items": [{"variant_id": variant.pk, "quantity": 1}],
            "reason": "Damaged",
        },
        format="json",
    )
    assert_matches(openapi, "/returns/", "post", created)
    assert ReturnRequest.objects.count() == 1
    assert_matches(openapi, "/returns/", "get", client.get("/api/v1/returns/"))


def test_invoices_and_finance(
    openapi, client, customer, finance, variant, tmp_path, settings
) -> None:
    settings.MEDIA_ROOT = tmp_path
    order = _order(customer, variant, status="paid")
    invoice = issue_invoice_for_order(order_id=order.pk)
    listed = client.get("/api/v1/invoices/")
    assert len(listed.json()) == 1
    assert_matches(openapi, "/invoices/", "get", listed)
    link = client.get(f"/api/v1/invoices/{invoice.pk}/download-link/")
    assert_matches(openapi, "/invoices/{invoice_id}/download-link/", "get", link)

    summary = finance.get("/api/v1/admin/invoices/gst-summary/")
    assert_matches(openapi, "/admin/invoices/gst-summary/", "get", summary)
    payment = Payment.objects.create(
        order=order, provider_order_id="order_ct_1", amount_inr=order.total_inr
    )
    ReconciliationMismatch.objects.create(
        payment=payment,
        local_status="created",
        provider_status="captured",
        local_amount_paise=100000,
        provider_amount_paise=100000,
    )
    mismatches = finance.get("/api/v1/admin/payments/reconciliation/")
    assert len(mismatches.json()) == 1
    assert_matches(openapi, "/admin/payments/reconciliation/", "get", mismatches)


def test_my_organisation_without_and_with_membership(openapi, client, customer) -> None:
    path = "/b2b/organisations/me/"
    assert_matches(openapi, path, "get", client.get(f"/api/v1{path}"))
    registered = client.post(
        "/api/v1/b2b/organisations/register/",
        {
            "legal_name": "DEMO Works",
            "gstin": "29ABCDE1234F1Z5",
            "address_line1": "MG Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pin_code": "560001",
        },
        format="json",
    )
    assert registered.status_code == 201, registered.json()
    mine = client.get(f"/api/v1{path}")
    assert mine.json()["membership"]
    assert_matches(openapi, path, "get", mine)


def test_customer_sees_the_seller_but_not_its_private_details(
    client, customer, variant, tmp_path, settings
) -> None:
    settings.MEDIA_ROOT = tmp_path
    seller = get_default_seller()
    seller.trade_name = "DEMO Trade"
    seller.bank_details = "DEMO bank, never public"
    seller.save()
    order = _order(customer, variant, status="paid")
    issue_invoice_for_order(order_id=order.pk)
    expected = {
        "legal_name": "",
        "trade_name": "DEMO Trade",
        "gstin": seller.gstin,
        "state_name": seller.state_name,
        "address": seller.address,
    }
    assert client.get("/api/v1/orders/").json()[0]["seller"] == expected
    assert client.get("/api/v1/invoices/").json()[0]["seller"] == expected

    # An issued invoice keeps the seller it was issued with.
    seller.trade_name = "DEMO Renamed"
    seller.save()
    assert client.get("/api/v1/invoices/").json()[0]["seller"] == expected

    # The legal name is sent only once staff allow it for the order pages.
    seller.legal_name_places = ["orders"]
    seller.save()
    for path in ("/api/v1/orders/", "/api/v1/invoices/"):
        assert client.get(path).json()[0]["seller"]["legal_name"] == seller.legal_name


def test_order_list_reads_sellers_without_one_query_per_order(
    client, customer, variant, django_assert_num_queries
) -> None:
    _order(customer, variant)
    with CaptureQueriesContext(connection) as one:
        client.get("/api/v1/orders/")
    _order(customer, variant)
    _order(customer, variant)
    with django_assert_num_queries(len(one)):
        assert len(client.get("/api/v1/orders/").json()) == 3

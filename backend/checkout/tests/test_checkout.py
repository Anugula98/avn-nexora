from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Brand, Category, Product, ProductVariant
from checkout.models import Seller
from integrations.shipping import FakeShippingProvider, ShippingRateQuote
from inventory.models import Warehouse
from inventory.services import adjust_stock
from orders.models import Order
from payments.models import Payment
from promotions.models import Coupon

pytestmark = pytest.mark.django_db


def _setup_checkout_cart(client: APIClient, qty: int = 1) -> ProductVariant:
    Seller.objects.get_or_create(
        defaults={"state_name": "Karnataka", "state_code": "29"}
    )
    brand = Brand.objects.create(name="ChkBrand", slug=f"chk-brand-{qty}")
    cat = Category.objects.create(name="ChkCat", slug=f"chk-cat-{qty}")
    prod = Product.objects.create(
        name="Chk Filament",
        slug=f"chk-fil-{qty}",
        product_type="filament",
        brand=brand,
        category=cat,
    )
    var = ProductVariant.objects.create(
        product=prod,
        sku=f"CHK-SKU-{prod.pk}",
        title="1kg",
        price_inr=Decimal("1000.00"),
        gst_rate=Decimal("18.00"),
        hsn_code="3916",
    )
    wh = Warehouse.objects.create(
        name="BLR", code=f"CHK-WH-{prod.pk}", city="Bengaluru", state="Karnataka", pin_code="560001"
    )
    adjust_stock(variant_id=var.pk, warehouse=wh, quantity_delta=10)
    res = client.post("/api/v1/cart/items/", {"variant_id": var.pk, "quantity": qty}, format="json")
    assert res.status_code == 200
    return var


def test_same_state_and_cross_state_gst_with_discount() -> None:
    from checkout.sellers import get_default_seller

    seller = get_default_seller()
    seller.gstin = "29AABCA0000A1Z5"
    seller.save(update_fields=["gstin"])
    now = timezone.now()
    Coupon.objects.create(
        code="FLAT100",
        discount_type=Coupon.TYPE_FIXED,
        value=Decimal("100.00"),
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=1),
    )

    client = APIClient()
    _setup_checkout_cart(client, qty=1)

    # Same-state (Karnataka):
    # Subtotal = 1000.00, Discount = 100.00 -> Taxable = 900.00
    # Shipping = 99.00, taxed like the goods
    # GST 18% = 162.00 + 17.82 = 179.82 -> CGST 89.91 + SGST 89.91, IGST 0.00
    # Total = 900.00 + 99.00 + 179.82 = 1178.82
    intra_res = client.post(
        "/api/v1/checkout/sessions/",
        {
            "customer_email": "intra@avnnexora.in",
            "coupon_code": "FLAT100",
            "address": {
                "recipient_name": "A",
                "phone": "9999999999",
                "line1": "MG Rd",
                "city": "Bengaluru",
                "state": "Karnataka",
                "pin_code": "560001",
            },
        },
        format="json",
    )
    assert intra_res.status_code == 201
    intra = intra_res.json()
    assert intra["cgst_inr"] == "89.91"
    assert intra["sgst_inr"] == "89.91"
    assert intra["igst_inr"] == "0.00"
    assert intra["total_inr"] == "1178.82"

    # Cross-state (Maharashtra): IGST = 179.82, CGST = 0.00, SGST = 0.00
    inter_res = client.post(
        "/api/v1/checkout/sessions/",
        {
            "customer_email": "inter@avnnexora.in",
            "coupon_code": "FLAT100",
            "address": {
                "recipient_name": "B",
                "phone": "9999999999",
                "line1": "FC Rd",
                "city": "Pune",
                "state": "Maharashtra",
                "pin_code": "411004",
            },
        },
        format="json",
    )
    assert inter_res.status_code == 201
    inter = inter_res.json()
    assert inter["cgst_inr"] == "0.00"
    assert inter["sgst_inr"] == "0.00"
    assert inter["igst_inr"] == "179.82"
    assert inter["total_inr"] == "1178.82"


def test_price_change_blocks_silent_confirm_and_double_confirm_is_idempotent() -> None:
    client = APIClient()
    var = _setup_checkout_cart(client, qty=2)

    sess_res = client.post(
        "/api/v1/checkout/sessions/",
        {
            "customer_email": "change@avnnexora.in",
            "address": {
                "recipient_name": "C",
                "phone": "9999999999",
                "line1": "1st Main",
                "city": "Bengaluru",
                "state": "Karnataka",
                "pin_code": "560001",
            },
        },
        format="json",
    )
    assert sess_res.status_code == 201
    token = sess_res.json()["session_token"]
    in_days = timedelta(days=sess_res.json()["estimated_days"])
    promised = sess_res.json()["expected_delivery_date"]
    assert promised == (timezone.localdate() + in_days).isoformat()

    # Price changes before confirm
    var.price_inr = Decimal("1200.00")
    var.save(update_fields=["price_inr"])

    conflict = client.post(f"/api/v1/checkout/sessions/{token}/confirm/", {}, format="json")
    assert conflict.status_code == 409
    [change] = conflict.json()["changes"]
    assert change.startswith(var.product.name)
    assert change.endswith("the price changed from ₹1000.00 to ₹1200.00.")
    assert Order.objects.count() == 0

    # Acknowledge changes -> creates 1 order; second confirm returns same order
    ok1 = client.post(
        f"/api/v1/checkout/sessions/{token}/confirm/",
        {"acknowledge_changes": True},
        format="json",
    )
    assert ok1.status_code == 200
    assert ok1.json()["order"]["expected_delivery_date"] == promised
    ok2 = client.post(
        f"/api/v1/checkout/sessions/{token}/confirm/",
        {"acknowledge_changes": True},
        format="json",
    )
    assert ok2.status_code == 200
    assert ok1.json()["order"]["order_number"] == ok2.json()["order"]["order_number"]
    assert ok1.json()["payment"]["provider_order_id"] == ok2.json()["payment"]["provider_order_id"]
    assert Payment.objects.get().provider_order_id == ok1.json()["payment"]["provider_order_id"]
    assert Order.objects.count() == 1


def test_unserviceable_pin_code_blocks_checkout() -> None:
    client = APIClient()
    _setup_checkout_cart(client, qty=3)
    res = client.post(
        "/api/v1/checkout/sessions/",
        {
            "customer_email": "badpin@avnnexora.in",
            "address": {
                "recipient_name": "D",
                "phone": "9999999999",
                "line1": "Nowhere",
                "city": "Unknown",
                "state": "Karnataka",
                "pin_code": "999999",
            },
        },
        format="json",
    )
    assert res.status_code == 400
    assert "unserviceable" in res.json()["detail"].lower()


@pytest.mark.parametrize("save", [True, False])
def test_checkout_saves_the_address_only_when_asked(save: bool) -> None:
    user = User.objects.create_user(email="saver@demo.invalid", password="StrongPassword!2026")
    client = APIClient()
    client.force_authenticate(user=user)
    _setup_checkout_cart(client, qty=1)
    address = {
        "recipient_name": "DEMO Buyer",
        "phone": "9000000000",
        "line1": "1 DEMO Road",
        "line2": "Flat 2",
        "city": "Bengaluru",
        "state": "karnataka",
        "pin_code": "560001",
    }
    session = client.post(
        "/api/v1/checkout/sessions/",
        {"customer_email": user.email, "address": address},
        format="json",
    )
    assert session.status_code == 201
    confirm = f"/api/v1/checkout/sessions/{session.json()['session_token']}/confirm/"
    for _ in range(2):  # a repeated confirm must not add it twice
        assert client.post(confirm, {"save_address": save}, format="json").status_code == 200
    saved = client.get("/api/v1/auth/addresses/").json()
    assert [(row["line2"], row["state"], row["is_default"]) for row in saved] == (
        [("Flat 2", "Karnataka", True)] if save else []
    )


@pytest.mark.parametrize(("field", "value"), [("state", "Karnatka"), ("pin_code", "012345")])
def test_checkout_refuses_a_bad_state_or_pin_code(field: str, value: str) -> None:
    client = APIClient()
    _setup_checkout_cart(client, qty=1)
    address = {
        "recipient_name": "DEMO Buyer",
        "phone": "9000000000",
        "line1": "1 DEMO Road",
        "city": "Bengaluru",
        "state": "Karnataka",
        "pin_code": "560001",
        field: value,
    }
    res = client.post(
        "/api/v1/checkout/sessions/",
        {"customer_email": "guest@demo.invalid", "address": address},
        format="json",
    )
    assert res.status_code == 400


def test_a_total_that_changed_since_the_summary_is_shown_before_the_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The courier went down in between: the order had another total than the customer saw."""
    client = APIClient()
    variant = _setup_checkout_cart(client)
    variant.weight_grams = 4000
    variant.save(update_fields=["weight_grams"])
    body = {
        "customer_email": "total@avnnexora.in",
        "address": {
            "recipient_name": "T",
            "phone": "9999999999",
            "line1": "1st Main",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pin_code": "560001",
        },
    }
    seen = client.post("/api/v1/checkout/sessions/", body, format="json").json()
    assert seen["shipping_inr"] == "199.00"

    def cheaper(*args: object, **kwargs: object) -> list[ShippingRateQuote]:
        return [ShippingRateQuote("Fake", Decimal("99.00"), 3)]

    monkeypatch.setattr(FakeShippingProvider, "get_rates", cheaper)
    confirm = f"/api/v1/checkout/sessions/{seen['session_token']}/confirm/"
    refused = client.post(confirm, {}, format="json")
    assert refused.status_code == 409
    new_total = Decimal(seen["total_inr"]) - 100
    assert refused.json()["changes"] == [
        f"The total changed from \u20b9{seen['total_inr']} to \u20b9{new_total}."
    ]
    assert Order.objects.count() == 0

    accepted = client.post(confirm, {"acknowledge_changes": True}, format="json")
    assert accepted.status_code == 200
    assert Order.objects.get().total_inr == new_total

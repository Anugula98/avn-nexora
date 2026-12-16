"""Staff can limit delivery to chosen PIN codes (L-57). Without a list, the courier decides."""

import pytest
from rest_framework.test import APIClient

from checkout.tests.test_checkout import _setup_checkout_cart
from shipping.models import DeliveryArea

pytestmark = pytest.mark.django_db


def _checkout(pin_code: str) -> tuple[int, dict]:
    client = APIClient()
    _setup_checkout_cart(client, qty=1)
    res = client.post(
        "/api/v1/checkout/sessions/",
        {
            "customer_email": "area@demo.invalid",
            "address": {
                "recipient_name": "D", "phone": "9999999999", "line1": "MG Road",
                "city": "Bengaluru", "state": "Karnataka", "pin_code": pin_code,
            },
        },
        format="json",
    )
    return res.status_code, res.json()


def test_without_a_list_every_pin_the_courier_serves_is_allowed():
    assert _checkout("110001")[0] in (200, 201)


def test_with_a_list_only_those_pin_codes_are_allowed():
    DeliveryArea.objects.create(pin_prefix="560", name="Bengaluru")
    assert _checkout("560034")[0] in (200, 201)


def test_with_a_list_other_pin_codes_are_refused_clearly():
    DeliveryArea.objects.create(pin_prefix="560", name="Bengaluru")
    status, data = _checkout("110001")
    assert status == 400
    assert "do not deliver to PIN code 110001 yet" in data["detail"]


def test_a_switched_off_area_does_not_count():
    DeliveryArea.objects.create(pin_prefix="560", name="Bengaluru", is_active=False)
    assert _checkout("110001")[0] in (200, 201)


@pytest.mark.parametrize("bad", ["", "56a", "5600345"])
def test_a_wrong_prefix_is_refused(bad):
    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        DeliveryArea(pin_prefix=bad, name="x").full_clean()

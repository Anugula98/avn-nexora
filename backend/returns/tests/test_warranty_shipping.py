"""Warranty shipping charge (staff can change it; INR 0 by default) and returnable product types."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from cms.models import Page
from returns.models import ReturnPolicySettings
from returns.services import create_return_request, get_return_policy, register_warranty
from returns.tests.test_returns import _setup_delivered_order

pytestmark = pytest.mark.django_db


def _claim(email: str, serial: str) -> dict:
    user = User.objects.create_user(email=email, password="StrongPassword!2026")
    order, variant, _ = _setup_delivered_order("printer")
    register_warranty(
        order_id=order.pk, variant_id=variant.pk, serial_number=serial, customer_email=email,
        user_id=user.pk, purchased_at=timezone.now(),
    )
    client = APIClient()
    client.force_authenticate(user)
    res = client.post(
        "/api/v1/warranty/claims/",
        {"serial_number": serial, "issue_description": "Does not heat"},
        format="json",
    )
    assert res.status_code == 201, res.json()
    return res.json()


def test_a_warranty_claim_has_no_shipping_charge_by_default(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    assert _claim("w0@demo.invalid", "SN-0")["shipping_charge_inr"] == "0.00"


def test_staff_can_set_the_charge_and_old_claims_keep_theirs(tmp_path, settings):
    from returns.models import WarrantyClaim

    settings.MEDIA_ROOT = tmp_path
    policy = get_return_policy()
    policy.warranty_shipping_inr = Decimal("150.00")
    policy.save()
    claim = _claim("w1@demo.invalid", "SN-1")
    assert claim["shipping_charge_inr"] == "150.00"
    policy.warranty_shipping_inr = Decimal("0.00")
    policy.save()
    assert WarrantyClaim.objects.get(pk=claim["id"]).shipping_charge_inr == Decimal("150.00")


def test_the_warranty_page_states_the_current_charge():
    Page.objects.create(
        title="Warranty", slug="warranty", page_type=Page.TYPE_LEGAL, status=Page.STATUS_PUBLISHED,
        body="We repair it. {{warranty_shipping}}",
    )
    body = APIClient().get("/api/v1/cms/pages/warranty/").json()["body"]
    assert body == "We repair it. We pay the shipping if the warranty covers the fault."

    policy = get_return_policy()
    policy.warranty_shipping_inr = Decimal("150.00")
    policy.save()
    body = APIClient().get("/api/v1/cms/pages/warranty/").json()["body"]
    assert "You pay INR 150.00 for shipping" in body


def test_policy_pages_state_the_settings_that_apply():
    from printing.services import get_storage_settings

    storage = get_storage_settings()
    storage.completed_upload_retention_days = 45
    storage.save()
    page = Page.objects.create(
        title="Privacy", slug="privacy", page_type=Page.TYPE_LEGAL, status=Page.STATUS_PUBLISHED,
        body="Files: {{upload_retention_days}} days. Returns: {{return_window_days}} days.",
    )
    expected = "Files: 45 days. Returns: 7 days."
    assert APIClient().get("/api/v1/cms/pages/privacy/").json()["body"] == expected
    listed = APIClient().get("/api/v1/cms/legal/").json()
    assert [row["body"] for row in listed if row["slug"] == "privacy"] == [expected]
    page.refresh_from_db()
    assert "{{" in page.body  # the editor keeps the placeholder


@pytest.mark.parametrize("product_type", ["filament", "resin", "printed_product"])
def test_the_customer_can_ask_to_return_what_the_policy_covers(tmp_path, settings, product_type):
    settings.MEDIA_ROOT = tmp_path
    order, variant, _ = _setup_delivered_order(product_type)
    ret = create_return_request(
        order_id=order.pk, items=[{"variant_id": variant.pk, "quantity": 1}], reason="Damaged"
    )
    assert ret.status == ret.STATUS_REQUESTED  # staff check seal and condition, then decide


def test_staff_can_still_exclude_a_product_type(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    ReturnPolicySettings.objects.all().delete()
    ReturnPolicySettings.objects.create(eligible_product_types=["printer"])
    order, variant, _ = _setup_delivered_order("filament")
    with pytest.raises(ValidationError, match="not eligible for return"):
        create_return_request(
            order_id=order.pk, items=[{"variant_id": variant.pk, "quantity": 1}], reason="Damaged"
        )

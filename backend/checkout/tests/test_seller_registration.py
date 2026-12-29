"""The seller is registered for GST (GSTIN) or not (PAN): one of them is required."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import Group
from django.contrib.messages import get_messages
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ensure_rbac_groups
from checkout.models import Seller
from checkout.sellers import charges_gst, get_default_seller

pytestmark = pytest.mark.django_db
API = "/api/v1/admin/checkout/seller-settings/"
GSTIN, PAN = "29AABCA0000A1ZT", "AABCA0000A"


def _login(client) -> None:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email="seller-reg@avnnexora.in", password="x-Fin-Pass-2026", is_staff=True
    )
    user.groups.add(Group.objects.get(name=ROLE_FINANCE))
    client.force_login(user)


def _post(client, **changes):
    """Send the seller form in Django admin as it is, with ``changes`` on top."""
    url = reverse("admin:checkout_seller_change", args=[get_default_seller().pk])
    form = client.get(url).context["adminform"].form
    data = {k: v if isinstance(v, list) else v or "" for k, v in form.initial.items()}
    data["tax_registration"] = form.fields["tax_registration"].initial
    data.update(changes)
    return client.post(url, data)


def _errors(response) -> dict:
    return response.context["adminform"].form.errors


def test_the_choice_starts_from_the_current_details(client) -> None:
    _login(client)
    url = reverse("admin:checkout_seller_change", args=[get_default_seller().pk])
    page = client.get(url)
    assert page.context["adminform"].form.fields["tax_registration"].initial == "pan"
    assert b"Not registered: enter the PAN" in page.content
    Seller.objects.filter(pk=get_default_seller().pk).update(gstin=GSTIN, pan=PAN)
    assert client.get(url).context["adminform"].form.fields["tax_registration"].initial == "gstin"


def test_registered_needs_the_gstin_and_fills_in_the_pan(client) -> None:
    _login(client)
    assert "gstin" in _errors(_post(client, tax_registration="gstin", gstin=""))
    response = _post(client, tax_registration="gstin", gstin=GSTIN.lower(), pan="")
    assert response.status_code == 302
    seller = get_default_seller()
    assert (seller.gstin, seller.pan) == (GSTIN, PAN)
    assert charges_gst()
    shown = [str(m) for m in get_messages(response.wsgi_request)]
    assert "GST is now added to new orders." in shown


def test_not_registered_needs_the_pan_and_drops_the_gstin(client) -> None:
    Seller.objects.filter(pk=get_default_seller().pk).update(gstin=GSTIN, pan=PAN)
    _login(client)
    assert "pan" in _errors(_post(client, tax_registration="pan", pan=""))
    # The GSTIN is still in its field: choosing Not registered must clear it anyway.
    response = _post(client, tax_registration="pan", gstin=GSTIN, pan=PAN)
    assert response.status_code == 302
    seller = get_default_seller()
    assert (seller.gstin, seller.pan) == ("", PAN)
    assert not charges_gst()
    assert "New orders are now sold without GST." in [
        str(m) for m in get_messages(response.wsgi_request)
    ]


def test_no_warning_when_the_registration_stays(client) -> None:
    Seller.objects.filter(pk=get_default_seller().pk).update(pan=PAN)
    _login(client)
    response = _post(client, tax_registration="pan", legal_name="Same Ltd")
    assert response.status_code == 302
    shown = " ".join(str(m) for m in get_messages(response.wsgi_request))
    assert "changed successfully" in shown and "GST" not in shown


def test_a_typo_in_the_gstin_is_refused(client) -> None:
    _login(client)
    errors = _errors(_post(client, tax_registration="gstin", gstin="29AABCA0000A1Z5"))
    assert "check the GSTIN for a typo" in str(errors["gstin"])


def test_the_api_fills_in_the_pan_too() -> None:
    ensure_rbac_groups()
    user = User.objects.create_user(email="seller-api@avnnexora.in", password="x-Fin-Pass-2026")
    user.groups.add(Group.objects.get(name=ROLE_FINANCE))
    api = APIClient()
    api.force_authenticate(user)
    response = api.patch(API, {"gstin": GSTIN}, format="json")
    assert response.status_code == 200, response.content
    assert response.json()["pan"] == PAN
    assert get_default_seller().pan == PAN

from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from accounts.models import Address
from audit.models import AuditLog
from common.testing import make_order
from invoices.services import issue_invoice_for_order

User = get_user_model()


@pytest.mark.django_db
def test_customer_data_export_and_deletion_preserves_orders_and_invoices(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path

    user = User.objects.create_user(
        email="privacy@example.com",
        password="StrongPassword123!",
        full_name="Priya Nair",
        phone="9876543210",
        is_email_verified=True,
    )
    Address.objects.create(
        user=user,
        label="Home",
        recipient_name="Priya Nair",
        phone="9876543210",
        line1="10 MG Road",
        city="Bengaluru",
        state="Karnataka",
        pin_code="560001",
        is_default=True,
    )
    order = make_order(Decimal("1200.00"), user_id=user.pk)
    invoice = issue_invoice_for_order(order_id=order.pk)

    client = APIClient()
    client.force_authenticate(user=user)

    export_res = client.get("/api/v1/auth/me/export/")
    assert export_res.status_code == 200
    exported = export_res.json()
    assert exported["profile"]["email"] == "privacy@example.com"
    assert len(exported["addresses"]) == 1
    assert len(exported["orders"]) == 1
    assert exported["orders"][0]["order_number"] == order.order_number
    assert len(exported["invoices"]) == 1
    assert exported["invoices"][0]["invoice_number"] == invoice.invoice_number
    assert AuditLog.objects.filter(action="export_user_data", object_id=str(user.pk)).exists()

    # Wrong password is rejected
    bad_del = client.post("/api/v1/auth/me/delete/", {"password": "wrong"}, format="json")
    assert bad_del.status_code in (401, 403)

    # Valid deletion anonymizes user & removes addresses, while retaining orders & invoices
    del_res = client.post(
        "/api/v1/auth/me/delete/",
        {"password": "StrongPassword123!", "reason": "No longer needed"},
        format="json",
    )
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"

    user.refresh_from_db()
    assert not user.is_active
    assert user.full_name == ""
    assert user.phone == ""
    assert user.email.endswith("@deleted.avnnexora.invalid")
    assert Address.objects.filter(user=user).count() == 0

    order.refresh_from_db()
    invoice.refresh_from_db()
    assert order.user_id == user.pk
    assert AuditLog.objects.filter(action="delete_account", object_id=str(user.pk)).exists()

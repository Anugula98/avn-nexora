import pytest
from django.contrib.auth.models import Group
from django.core import mail
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_CONTENT_EDITOR, ROLE_CUSTOMER, ensure_rbac_groups
from notifications.models import EmailTemplate, NotificationLog
from notifications.tasks import send_notification_task

pytestmark = pytest.mark.django_db


def test_notification_template_dispatch_and_rbac() -> None:
    ensure_rbac_groups()
    cust = User.objects.create_user(
        email="cust2h@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    cust.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    editor = User.objects.create_user(
        email="ed2h@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    editor.groups.add(Group.objects.get(name=ROLE_CONTENT_EDITOR))

    mail.outbox.clear()
    log_id = send_notification_task.delay(
        EmailTemplate.EVENT_ORDER_PAID,
        "buyer@avnnexora.in",
        {"order_number": "AVN-20261205-ABCD", "total_inr": "1180.00"},
    ).get()
    assert NotificationLog.objects.filter(pk=log_id, status="sent").exists()
    assert len(mail.outbox) == 1
    assert "AVN-20261205-ABCD" in mail.outbox[0].subject

    # Customer cannot access Phase 2 admin endpoints
    c_client = APIClient()
    c_client.force_authenticate(user=cust)
    admin_endpoints = [
        ("GET", "/api/v1/admin/orders/"),
        ("POST", "/api/v1/admin/orders/1/transition/"),
        ("GET", "/api/v1/admin/promotions/coupons/"),
        ("GET", "/api/v1/admin/checkout/seller-settings/"),
        ("GET", "/api/v1/admin/payments/reconciliation/"),
        ("POST", "/api/v1/admin/shipping/shipments/"),
        ("GET", "/api/v1/admin/invoices/gst-summary/"),
        ("POST", "/api/v1/admin/returns/1/approve/"),
        ("POST", "/api/v1/admin/returns/1/inspect/"),
        ("GET", "/api/v1/admin/notifications/templates/"),
        ("GET", "/api/v1/admin/notifications/logs/"),
    ]
    for method, url in admin_endpoints:
        res = getattr(c_client, method.lower())(url, {}, format="json")
        assert res.status_code == 403, f"Expected 403 for {method} {url}, got {res.status_code}"

    # Content editor can update EmailTemplate
    e_client = APIClient()
    e_client.force_authenticate(user=editor)
    patch_res = e_client.patch(
        f"/api/v1/admin/notifications/templates/{EmailTemplate.EVENT_ORDER_PAID}/",
        {"subject_template": "Updated: {order_number} Paid"},
        format="json",
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["subject_template"] == "Updated: {order_number} Paid"

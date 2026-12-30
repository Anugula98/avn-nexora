from __future__ import annotations

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.rbac import ROLE_CUSTOMER, ROLE_SUPPORT_AGENT, ensure_rbac_groups
from common.testing import make_order, make_variant
from returns.services import file_warranty_claim, register_warranty
from support.models import SupportTicket, TicketMessage

User = get_user_model()


@pytest.mark.django_db
@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    SUPPORT_INBOUND_WEBHOOK_SECRET="test-support-secret",
)
def test_support_ticket_email_thread_sla_attachments_and_isolation(
    django_capture_on_commit_callbacks,
):
    ensure_rbac_groups()

    cust_a = User.objects.create_user(email="custa@example.com", password="StrongPassword123!")
    cust_a.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    cust_b = User.objects.create_user(email="custb@example.com", password="StrongPassword123!")
    cust_b.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    agent = User.objects.create_user(email="agent@example.com", password="StrongPassword123!")
    agent.groups.add(Group.objects.get(name=ROLE_SUPPORT_AGENT))

    c_a = APIClient()
    c_a.force_authenticate(user=cust_a)
    c_b = APIClient()
    c_b.force_authenticate(user=cust_b)
    c_agent = APIClient()
    c_agent.force_authenticate(user=agent)

    # Link warranty claim from Phase 2G
    warranty_order = make_order()
    reg = register_warranty(
        order_id=warranty_order.pk,
        variant_id=make_variant().pk,
        serial_number="SN-H2D-001",
        customer_email="custa@example.com",
        warranty_months=12,
    )
    claim = file_warranty_claim(
        serial_number=reg.serial_number, issue_description="Hotend thermistor fault"
    )

    # 1. Agent sets auto-assignment rule & canned reply; customer gets 403 on admin endpoints
    assert c_a.get("/api/v1/support/admin/tickets/").status_code == 403
    assert (
        c_agent.post(
            "/api/v1/support/admin/assignment-rules/",
            {"category": "warranty", "assignee": agent.pk, "is_active": True},
            format="json",
        ).status_code
        == 201
    )
    assert (
        c_agent.post(
            "/api/v1/support/admin/canned-replies/",
            {
                "title": "Warranty Replacement",
                "category": "warranty",
                "body": "We are dispatching a replacement thermistor.",
            },
            format="json",
        ).status_code
        == 201
    )

    # 2. Customer A creates warranty ticket -> auto-assigned to agent
    t_res = c_a.post(
        "/api/v1/support/tickets/",
        {
            "subject": "Thermistor error on H2D",
            "category": "warranty",
            "priority": "high",
            "body": "Printer shows E04 thermistor error.",
            "order_id": 101,
            "product_id": 55,
            "serial_number": "SN-H2D-001",
            "warranty_claim_id": claim.pk,
        },
        format="json",
    )
    assert t_res.status_code == 201
    ticket_data = t_res.json()
    ticket_id = ticket_data["id"]
    ticket_number = ticket_data["ticket_number"]
    assert ticket_data["assigned_to"] == agent.pk
    assert ticket_data["warranty_claim_id"] == claim.pk

    # 3. Customer B cannot see Customer A's ticket or reply to it
    assert c_b.get("/api/v1/support/tickets/").json() == []
    assert c_b.get(f"/api/v1/support/tickets/{ticket_id}/").status_code == 403
    assert (
        c_b.post(
            f"/api/v1/support/tickets/{ticket_id}/reply/",
            {"body": "Snooping"},
            format="json",
        ).status_code
        == 403
    )

    # 4. Agent posts internal note (hidden from customer) and outbound email reply
    assert (
        c_agent.post(
            f"/api/v1/support/tickets/{ticket_id}/reply/",
            {"body": "Internal: check batch #42", "direction": "internal"},
            format="json",
        ).status_code
        == 201
    )
    assert len(mail.outbox) == 0

    with django_capture_on_commit_callbacks(execute=True):
        out_res = c_agent.post(
            f"/api/v1/support/tickets/{ticket_id}/reply/",
            {
                "body": "We are dispatching a replacement thermistor.",
                "direction": "outbound",
            },
            format="json",
        )
    assert out_res.status_code == 201
    assert len(mail.outbox) == 1
    assert ticket_number in mail.outbox[0].subject
    assert mail.outbox[0].to == ["custa@example.com"]

    # Customer A sees outbound reply, NOT internal note
    detail_a = c_a.get(f"/api/v1/support/tickets/{ticket_id}/").json()
    directions_visible = [m["direction"] for m in detail_a["messages"]]
    assert TicketMessage.DIR_INTERNAL not in directions_visible
    assert TicketMessage.DIR_OUTBOUND in directions_visible
    assert detail_a["status"] == SupportTicket.STATUS_WAITING_CUSTOMER

    # 5. Inbound email reply threads back into ticket and re-opens it
    anon = APIClient()
    assert (
        anon.post(
            "/api/v1/support/inbound-email/",
            {
                "from_email": "custa@example.com",
                "subject": f"Re: [{ticket_number}] Thermistor error on H2D",
                "body": "Thanks, please ship to my office address.",
            },
            format="json",
        ).status_code
        == 403
    )
    inb = anon.post(
        "/api/v1/support/inbound-email/",
        {
            "from_email": "custa@example.com",
            "subject": f"Re: [{ticket_number}] Thermistor error on H2D",
            "body": "Thanks, please ship to my office address.",
        },
        format="json",
        HTTP_X_SUPPORT_WEBHOOK_SECRET="test-support-secret",
    )
    assert inb.status_code == 201
    assert SupportTicket.objects.get(pk=ticket_id).status == SupportTicket.STATUS_OPEN

    # 6. Attachments: valid PNG accepted, renamed .exe rejected
    valid_png = SimpleUploadedFile(
        "error.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", content_type="image/png"
    )
    att_ok = c_a.post(
        f"/api/v1/support/tickets/{ticket_id}/attachments/",
        {"file": valid_png},
        format="multipart",
    )
    assert att_ok.status_code == 201

    bad_exe = SimpleUploadedFile(
        "renamed.png", b"MZ\x90\x00\x03\x00\x00\x00", content_type="image/png"
    )
    att_bad = c_a.post(
        f"/api/v1/support/tickets/{ticket_id}/attachments/",
        {"file": bad_exe},
        format="multipart",
    )
    assert att_bad.status_code == 400

    # 7. SLA breach flagging
    SupportTicket.objects.filter(pk=ticket_id).update(
        first_responded_at=None,
        first_response_due_at=timezone.now() - timedelta(hours=2),
        resolution_due_at=timezone.now() - timedelta(hours=1),
    )
    sla_res = c_agent.post("/api/v1/support/admin/sla-check/", {}, format="json")
    assert sla_res.status_code == 200
    assert sla_res.json()["first_response_breached"] == 1
    assert sla_res.json()["resolution_breached"] == 1

    breached_list = c_agent.get("/api/v1/support/admin/tickets/?breached=true").json()
    assert len(breached_list) == 1
    assert breached_list[0]["id"] == ticket_id


@pytest.mark.django_db
def test_the_customer_gets_a_copy_of_the_complaint() -> None:
    """E-Commerce Rules 2020, rule 4(5), from 1 January 2027."""
    from notifications.models import NotificationLog
    from support.services import create_ticket

    ticket = create_ticket(
        customer=None,
        customer_email="buyer@example.com",
        subject="Wrong colour",
        category="product",
        body="I ordered black and got white.",
    )
    copy = NotificationLog.objects.get(recipient="buyer@example.com")
    assert ticket.ticket_number in copy.subject
    for part in (ticket.ticket_number, "48 hours", "Wrong colour", "ordered black and got white"):
        assert part in copy.body

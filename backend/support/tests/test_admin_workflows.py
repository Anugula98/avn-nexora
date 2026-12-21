from __future__ import annotations

import io
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone
from PIL import Image

from accounts.rbac import (
    ROLE_MANUFACTURING_OPERATOR,
    ROLE_ORDER_MANAGER,
    ROLE_QUOTATION_MANAGER,
    ROLE_SUPPORT_AGENT,
    ensure_rbac_groups,
)
from b2b.models import (
    Organisation,
    PurchaseOrder,
    PurchaseOrderLineItem,
    RequestForQuote,
    RFQLineItem,
)
from common.testing import give_stock, make_variant
from printing.models import PersonalisedOrder, PersonalisedProductType
from returns.models import WarrantyClaim, WarrantyRegistration
from support.models import SupportTicket
from support.services import create_ticket

User = get_user_model()


def _staff_client(role: str, email: str) -> Client:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email=email,
        password="StrongPassword123!",
        is_staff=True,
        is_superuser=False,
        is_email_verified=True,
    )
    user.groups.add(Group.objects.get(name=role))
    client = Client()
    client.force_login(user)
    return client


@pytest.mark.django_db
def test_support_agent_can_reply_to_ticket_in_django_admin():
    client = _staff_client(ROLE_SUPPORT_AGENT, "agent_wf@example.com")
    ticket = create_ticket(
        customer=None,
        customer_email="buyer@example.com",
        subject="Nozzle clog",
        category=SupportTicket.CAT_TECHNICAL,
        body="Nozzle is clogged.",
    )

    res = client.post(
        "/admin/support/supportticket/",
        {
            "action": "reply_ticket_action",
            "_selected_action": [str(ticket.pk)],
            "apply": "1",
            "body": "Please heat to 230C and perform a cold pull.",
        },
        follow=True,
    )
    assert res.status_code == 200
    assert ticket.messages.count() == 2
    assert "cold pull" in ticket.messages.order_by("created_at").last().body


@pytest.mark.django_db
def test_quotation_and_manufacturing_can_preview_and_start_personalised_order(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path
    q_client = _staff_client(ROLE_QUOTATION_MANAGER, "quote_wf@example.com")
    m_client = _staff_client(ROLE_MANUFACTURING_OPERATOR, "mfg_wf@example.com")

    customer = User.objects.create_user(email="cust_p@example.com", password="StrongPassword123!")
    ptype = PersonalisedProductType.objects.create(code="keychain", name="Keychain")
    p_order = PersonalisedOrder.objects.create(
        customer=customer,
        product_type=ptype,
        status=PersonalisedOrder.STATUS_SUBMITTED,
    )

    buf = io.BytesIO()
    Image.new("RGB", (8, 8), color=(255, 0, 0)).save(buf, format="PNG")
    preview_file = SimpleUploadedFile("preview.png", buf.getvalue(), content_type="image/png")
    res = q_client.post(
        "/admin/printing/personalisedorder/",
        {
            "action": "upload_preview_action",
            "_selected_action": [str(p_order.pk)],
            "apply": "1",
            "notes": "Front face preview",
            "preview_file": preview_file,
        },
        follow=True,
    )
    assert res.status_code == 200
    p_order.refresh_from_db()
    assert p_order.status == PersonalisedOrder.STATUS_PREVIEW_UPLOADED

    p_order.status = PersonalisedOrder.STATUS_APPROVED
    p_order.save(update_fields=["status"])

    res2 = m_client.post(
        "/admin/printing/personalisedorder/",
        {
            "action": "start_production_action",
            "_selected_action": [str(p_order.pk)],
        },
        follow=True,
    )
    assert res2.status_code == 200
    p_order.refresh_from_db()
    assert p_order.status == PersonalisedOrder.STATUS_IN_PRODUCTION


@pytest.mark.django_db
def test_b2b_org_rfq_po_and_warranty_claim_admin_workflows():
    q_client = _staff_client(ROLE_QUOTATION_MANAGER, "b2b_q@example.com")
    o_client = _staff_client(ROLE_ORDER_MANAGER, "b2b_o@example.com")
    s_client = _staff_client(ROLE_SUPPORT_AGENT, "warr_s@example.com")

    buyer = User.objects.create_user(
        email="b2b_buyer@example.com", password="StrongPassword123!", phone="9999999999"
    )
    org = Organisation.objects.create(
        legal_name="Acme Robotics",
        gstin="",
        state="Karnataka",
        pin_code="560001",
        status=Organisation.STATUS_PENDING,
    )
    res_org = q_client.post(
        "/admin/b2b/organisation/",
        {"action": "approve_organisations_action", "_selected_action": [str(org.pk)]},
        follow=True,
    )
    assert res_org.status_code == 200
    org.refresh_from_db()
    assert org.status == Organisation.STATUS_VERIFIED

    variant = make_variant("500.00")
    rfq = RequestForQuote.objects.create(
        organisation=org,
        requested_by=buyer,
        title="Lab filaments",
        status=RequestForQuote.STATUS_SUBMITTED,
    )
    line = RFQLineItem.objects.create(
        rfq=rfq, variant_id=variant.pk, description="PLA+ Spool", quantity=10
    )
    res_rfq = q_client.post(
        "/admin/b2b/requestforquote/",
        {
            "action": "quote_rfq_action",
            "_selected_action": [str(rfq.pk)],
            "apply": "1",
            f"line_price_{line.pk}": "450.00",
            "notes": "Bulk discount applied",
        },
        follow=True,
    )
    assert res_rfq.status_code == 200
    rfq.refresh_from_db()
    assert rfq.status == RequestForQuote.STATUS_QUOTED
    assert rfq.quoted_total_inr == Decimal("4500.00")

    po = PurchaseOrder.objects.create(
        organisation=org,
        created_by=buyer,
        rfq=rfq,
        po_number="PO-TEST-001",
        status=PurchaseOrder.STATUS_APPROVED,
        total_inr=Decimal("4500.00"),
    )
    PurchaseOrderLineItem.objects.create(
        purchase_order=po,
        variant_id=give_stock(variant.pk).variant_id,
        description="PLA+ Spool",
        quantity=10,
        unit_price_inr=Decimal("450.00"),
        line_total_inr=Decimal("4500.00"),
    )
    res_po = o_client.post(
        "/admin/b2b/purchaseorder/",
        {"action": "convert_po_to_order_action", "_selected_action": [str(po.pk)]},
        follow=True,
    )
    assert res_po.status_code == 200
    po.refresh_from_db()
    assert po.order_id is not None

    today = timezone.now().date()
    reg = WarrantyRegistration.objects.create(
        serial_number="SN-12345",
        user_id=buyer.pk,
        customer_email=buyer.email,
        order_id=po.order_id,
        variant_id=variant.pk,
        warranty_months=12,
        purchased_at=today,
        expires_at=today + timedelta(days=365),
    )
    claim = WarrantyClaim.objects.create(
        registration=reg,
        issue_description="Heater cartridge failure",
        status=WarrantyClaim.STATUS_SUBMITTED,
    )
    res_claim = s_client.post(
        "/admin/returns/warrantyclaim/",
        {"action": "approve_warranty_claim_action", "_selected_action": [str(claim.pk)]},
        follow=True,
    )
    assert res_claim.status_code == 200
    claim.refresh_from_db()
    assert claim.status == WarrantyClaim.STATUS_APPROVED

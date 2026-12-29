from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.rbac import ROLE_CUSTOMER, ROLE_ORDER_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from b2b.models import PurchaseOrder, RequestForQuote
from catalog.models import Brand, Category, Product, ProductVariant
from common.testing import give_stock
from events.models import DomainEvent
from inventory.models import InventoryMovement
from orders.models import Order
from payments.services import record_bank_payment

User = get_user_model()


def _setup_b2b_context():
    ensure_rbac_groups()

    admin_a = User.objects.create_user(email="admina@example.com", password="StrongPassword123!")
    admin_a.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    buyer_a = User.objects.create_user(email="buyera@example.com", password="StrongPassword123!")
    buyer_a.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    approver_a = User.objects.create_user(
        email="approvera@example.com", password="StrongPassword123!"
    )
    approver_a.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    outsider = User.objects.create_user(email="outsider@example.com", password="StrongPassword123!")
    outsider.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    staff = User.objects.create_user(email="rfqstaff@example.com", password="StrongPassword123!")
    staff.groups.add(Group.objects.get(name=ROLE_ORDER_MANAGER))

    c_admin_a = APIClient()
    c_admin_a.force_authenticate(user=admin_a)
    c_buyer_a = APIClient()
    c_buyer_a.force_authenticate(user=buyer_a)
    c_approver_a = APIClient()
    c_approver_a.force_authenticate(user=approver_a)
    c_outsider = APIClient()
    c_outsider.force_authenticate(user=outsider)
    c_staff = APIClient()
    c_staff.force_authenticate(user=staff)

    reg = c_admin_a.post(
        "/api/v1/b2b/organisations/register/",
        {
            "legal_name": "Nexora Robotics Pvt Ltd",
            "gstin": "27AABCU9603R1ZM",
            "address_line1": "Plot 42, MIDC",
            "city": "Pune",
            "state": "Maharashtra",
            "pin_code": "411018",
        },
        format="json",
    )
    assert reg.status_code == 201
    org_id = reg.json()["id"]

    # Staff add the buyer and the approver (a company admin no longer can: S-A5-01)
    assert (
        c_staff.post(
            f"/api/v1/b2b/organisations/{org_id}/members/",
            {"user_id": buyer_a.pk, "role": "buyer"},
            format="json",
        ).status_code
        == 201
    )
    assert (
        c_staff.post(
            f"/api/v1/b2b/organisations/{org_id}/members/",
            {"user_id": approver_a.pk, "role": "approver"},
            format="json",
        ).status_code
        == 201
    )

    return {
        "org_id": org_id,
        "c_admin_a": c_admin_a,
        "c_buyer_a": c_buyer_a,
        "c_approver_a": c_approver_a,
        "c_outsider": c_outsider,
        "c_staff": c_staff,
    }


@pytest.mark.django_db
def test_rfq_to_po_approval_and_order_conversion_flow():
    ctx = _setup_b2b_context()
    org_id = ctx["org_id"]

    cat = Category.objects.create(name="Motors", slug="motors")
    brand = Brand.objects.create(name="NexoraDrive", slug="nexoradrive")
    product = Product.objects.create(
        name="BLDC Motor", slug="bldc-motor", category=cat, brand=brand
    )
    variant = ProductVariant.objects.create(
        product=product,
        sku="MOT-BLDC-01",
        title="24V",
        price_inr=Decimal("1500.00"),
    )
    give_stock(variant.pk)

    # 1. Unverified org cannot submit RFQ
    unverified_rfq = ctx["c_buyer_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/rfqs/",
        {
            "title": "Batch 1 Motors",
            "lines": [{"variant_id": variant.pk, "description": "BLDC 24V", "quantity": 20}],
        },
        format="json",
    )
    assert unverified_rfq.status_code == 400

    # Verify org via staff
    assert (
        ctx["c_staff"]
        .post(
            f"/api/v1/b2b/admin/organisations/{org_id}/verify/",
            {"status": "verified"},
            format="json",
        )
        .status_code
        == 200
    )

    # 2. Buyer submits RFQ
    rfq_res = ctx["c_buyer_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/rfqs/",
        {
            "title": "Batch 1 Motors",
            "notes": "Need delivery in 2 weeks",
            "lines": [
                {
                    "variant_id": variant.pk,
                    "description": "BLDC 24V",
                    "quantity": 20,
                    "target_unit_price_inr": "1200.00",
                }
            ],
        },
        format="json",
    )
    assert rfq_res.status_code == 201
    rfq_data = rfq_res.json()
    rfq_id = rfq_data["id"]
    line_id = rfq_data["lines"][0]["id"]
    assert rfq_data["status"] == RequestForQuote.STATUS_SUBMITTED

    # 3. Outsider cannot list RFQs for Org A
    assert ctx["c_outsider"].get(f"/api/v1/b2b/organisations/{org_id}/rfqs/").status_code == 403

    # 4. Staff quotes RFQ
    quote_res = ctx["c_staff"].post(
        f"/api/v1/b2b/admin/rfqs/{rfq_id}/quote/",
        {
            "line_quotes": [{"line_id": line_id, "quoted_unit_price_inr": "1250.00"}],
        },
        format="json",
    )
    assert quote_res.status_code == 200
    assert quote_res.json()["status"] == RequestForQuote.STATUS_QUOTED
    assert Decimal(quote_res.json()["quoted_total_inr"]) == Decimal("25000.00")

    # 5. Buyer cannot accept RFQ quote (approver/admin required)
    assert (
        ctx["c_buyer_a"]
        .post(
            f"/api/v1/b2b/organisations/{org_id}/rfqs/{rfq_id}/respond/",
            {"accept": True},
            format="json",
        )
        .status_code
        == 403
    )

    # 6. Approver accepts RFQ quote
    acc_res = ctx["c_approver_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/rfqs/{rfq_id}/respond/",
        {"accept": True},
        format="json",
    )
    assert acc_res.status_code == 200
    assert acc_res.json()["status"] == RequestForQuote.STATUS_ACCEPTED

    # 7. Credit terms are off by default -> net_30 PO is rejected until enabled by staff
    blocked_po = ctx["c_buyer_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/purchase-orders/",
        {
            "po_number": "PO-2026-001",
            "payment_terms": "net_30",
            "rfq_id": rfq_id,
        },
        format="json",
    )
    assert blocked_po.status_code == 400

    assert (
        ctx["c_staff"]
        .post(
            f"/api/v1/b2b/admin/organisations/{org_id}/credit-terms/",
            {"credit_terms_enabled": True},
            format="json",
        )
        .status_code
        == 200
    )

    # Buyer creates PO from accepted RFQ once credit terms are enabled
    po_res = ctx["c_buyer_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/purchase-orders/",
        {
            "po_number": "PO-2026-001",
            "payment_terms": "net_30",
            "rfq_id": rfq_id,
            "document_name": "po-2026-001.pdf",
            "document_key": "b2b/pos/po-2026-001.pdf",
        },
        format="json",
    )
    assert po_res.status_code == 201
    po_id = po_res.json()["id"]
    assert po_res.json()["status"] == PurchaseOrder.STATUS_PENDING_APPROVAL
    assert Decimal(po_res.json()["total_inr"]) == Decimal("25000.00")

    # 8. Buyer cannot approve their own PO
    assert (
        ctx["c_buyer_a"]
        .post(
            f"/api/v1/b2b/organisations/{org_id}/purchase-orders/{po_id}/approve/",
            {"approve": True},
            format="json",
        )
        .status_code
        == 403
    )

    # 9. Outsider cannot view or approve Org A PO
    assert (
        ctx["c_outsider"]
        .get(f"/api/v1/b2b/organisations/{org_id}/purchase-orders/")
        .status_code
        == 403
    )
    assert (
        ctx["c_outsider"]
        .post(
            f"/api/v1/b2b/organisations/{org_id}/purchase-orders/{po_id}/approve/",
            {"approve": True},
            format="json",
        )
        .status_code
        == 403
    )

    # 10. Approver approves PO
    app_res = ctx["c_approver_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/purchase-orders/{po_id}/approve/",
        {"approve": True},
        format="json",
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == PurchaseOrder.STATUS_APPROVED

    # 11. Convert approved PO to Order
    conv_res = ctx["c_approver_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/purchase-orders/{po_id}/convert/",
        {"shipping_address": {"phone": "9999999999"}},
        format="json",
    )
    assert conv_res.status_code == 200
    order_id = conv_res.json()["order_id"]
    order = Order.objects.get(pk=order_id)
    assert order.total_inr == Decimal("25000.00")
    assert order.lines.count() == 1
    assert order.lines.first().sku == "MOT-BLDC-01"
    assert PurchaseOrder.objects.get(pk=po_id).status == PurchaseOrder.STATUS_CONVERTED
    assert AuditLog.objects.filter(action="convert_po_to_order").exists()
    events = DomainEvent.objects.order_by("id").values_list("event_type", "aggregate_id")
    sale = InventoryMovement.objects.get(reference_id=order.order_number, movement_type="sale")
    assert sale.quantity == -20  # converting takes the stock (PROD-048)
    assert list(events) == [
        ("quote.accepted", rfq_id),
        ("stock.moved", str(sale.pk)),
        ("order.placed", str(order_id)),
    ]


@pytest.mark.django_db
def test_expired_rfq_and_rejected_po():
    ctx = _setup_b2b_context()
    org_id = ctx["org_id"]
    ctx["c_staff"].post(
        f"/api/v1/b2b/admin/organisations/{org_id}/verify/",
        {"status": "verified"},
        format="json",
    )

    rfq_res = ctx["c_buyer_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/rfqs/",
        {
            "title": "Custom CNC Bracket",
            "lines": [{"description": "Al 6061 bracket", "quantity": 10}],
        },
        format="json",
    )
    rfq_id = rfq_res.json()["id"]
    line_id = rfq_res.json()["lines"][0]["id"]

    # Quote with past valid_until
    past = (timezone.now() - timedelta(days=1)).isoformat()
    assert (
        ctx["c_staff"]
        .post(
            f"/api/v1/b2b/admin/rfqs/{rfq_id}/quote/",
            {
                "line_quotes": [{"line_id": line_id, "quoted_unit_price_inr": "500.00"}],
                "valid_until": past,
            },
            format="json",
        )
        .status_code
        == 200
    )

    exp_res = ctx["c_approver_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/rfqs/{rfq_id}/respond/",
        {"accept": True},
        format="json",
    )
    assert exp_res.status_code == 400
    assert RequestForQuote.objects.get(pk=rfq_id).status == RequestForQuote.STATUS_EXPIRED

    # Direct custom PO creation & rejection
    po_res = ctx["c_buyer_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/purchase-orders/",
        {
            "po_number": "PO-CUSTOM-99",
            "lines": [
                {"description": "Custom bracket", "quantity": 5, "unit_price_inr": "500.00"}
            ],
        },
        format="json",
    )
    assert po_res.status_code == 201
    po_id = po_res.json()["id"]

    rej_res = ctx["c_approver_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/purchase-orders/{po_id}/approve/",
        {"approve": False, "rejection_reason": "Budget freeze"},
        format="json",
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == PurchaseOrder.STATUS_REJECTED
    assert rej_res.json()["rejection_reason"] == "Budget freeze"


@pytest.mark.django_db
def test_rfq_thread_attachments_spending_limits_b2b_invoice_and_enquiries():
    ctx = _setup_b2b_context()
    org_id = ctx["org_id"]
    ctx["c_staff"].post(
        f"/api/v1/b2b/admin/organisations/{org_id}/verify/",
        {"status": "verified"},
        format="json",
    )

    # Set spending limit of 5000 INR on buyer_a
    buyer_user = User.objects.get(email="buyera@example.com")
    assert (
        ctx["c_staff"]
        .post(
            f"/api/v1/b2b/organisations/{org_id}/members/",
            {"user_id": buyer_user.pk, "role": "buyer", "spending_limit_inr": "5000.00"},
            format="json",
        )
        .status_code
        == 201
    )

    # PO within spending limit (3000 <= 5000) auto-approves
    small_po = ctx["c_buyer_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/purchase-orders/",
        {
            "po_number": "PO-SMALL-01",
            "lines": [{"description": "Nozzles", "quantity": 3, "unit_price_inr": "1000.00"}],
        },
        format="json",
    )
    assert small_po.status_code == 201
    assert small_po.json()["status"] == PurchaseOrder.STATUS_APPROVED

    # PO above spending limit (8000 > 5000) is blocked pending approval
    big_po = ctx["c_buyer_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/purchase-orders/",
        {
            "po_number": "PO-BIG-01",
            "lines": [{"description": "Extruders", "quantity": 2, "unit_price_inr": "4000.00"}],
        },
        format="json",
    )
    assert big_po.status_code == 201
    assert big_po.json()["status"] == PurchaseOrder.STATUS_PENDING_APPROVAL

    # Convert small PO -> Order -> B2B Invoice with buyer_gstin & CSV statement
    # (by staff: the price was typed by the buyer, S-A5-02)
    conv = ctx["c_staff"].post(
        f"/api/v1/b2b/organisations/{org_id}/purchase-orders/{small_po.json()['id']}/convert/",
        {"shipping_address": {"phone": "9999999999"}},
        format="json",
    )
    assert conv.status_code == 200
    order_id = conv.json()["order_id"]

    invoice_url = f"/api/v1/b2b/organisations/{org_id}/orders/{order_id}/invoice/"
    # Prepaid: no invoice before the payment (PROD-054)
    assert ctx["c_buyer_a"].post(invoice_url, {}, format="json").status_code == 400
    record_bank_payment(order_id=order_id, reference="UTR-1", received_on=timezone.localdate())
    inv = ctx["c_buyer_a"].post(invoice_url, {}, format="json")
    assert inv.status_code == 201
    assert inv.json()["buyer_gstin"] == "27AABCU9603R1ZM"

    stmt_csv = ctx["c_buyer_a"].get(
        f"/api/v1/b2b/organisations/{org_id}/statement/?export=csv"
    )
    assert stmt_csv.status_code == 200
    assert b"27AABCU9603R1ZM" in stmt_csv.content
    assert inv.json()["invoice_number"].encode() in stmt_csv.content

    # RFQ attachments & negotiation thread
    rfq = ctx["c_buyer_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/rfqs/",
        {
            "title": "Custom Enclosures",
            "lines": [{"description": "ABS enclosure", "quantity": 50}],
        },
        format="json",
    )
    rfq_id = rfq.json()["id"]
    att = ctx["c_buyer_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/rfqs/{rfq_id}/attachments/",
        {"file_name": "enclosure.step", "storage_key": "b2b/rfq/enclosure.step"},
        format="json",
    )
    assert att.status_code == 201

    m1 = ctx["c_buyer_a"].post(
        f"/api/v1/b2b/organisations/{org_id}/rfqs/{rfq_id}/messages/",
        {"body": "Can you do matte black?"},
        format="json",
    )
    assert m1.status_code == 201
    m2 = ctx["c_staff"].post(
        f"/api/v1/b2b/organisations/{org_id}/rfqs/{rfq_id}/messages/",
        {"body": "Yes, matte black ABS is available."},
        format="json",
    )
    assert m2.status_code == 201
    assert m2.json()["is_staff"] is True
    assert (
        ctx["c_outsider"]
        .get(f"/api/v1/b2b/organisations/{org_id}/rfqs/{rfq_id}/messages/")
        .status_code
        == 403
    )

    # Enterprise enquiry lead capture & staff-only visibility
    anon = APIClient()
    enq = anon.post(
        "/api/v1/b2b/enquiries/",
        {
            "company_name": "Titan Aerospace",
            "contact_name": "Rhea Nair",
            "email": "rhea@titan.example",
            "enquiry_type": "manufacturing",
            "message": "Need 500 PA12 parts monthly.",
        },
        format="json",
    )
    assert enq.status_code == 201
    enq_id = enq.json()["id"]

    # Customer cannot view or assign enquiries
    assert ctx["c_buyer_a"].get("/api/v1/b2b/admin/enquiries/").status_code == 403
    assert (
        ctx["c_outsider"]
        .post(f"/api/v1/b2b/admin/enquiries/{enq_id}/assign/", {}, format="json")
        .status_code
        == 403
    )

    staff_user = User.objects.get(email="rfqstaff@example.com")
    assigned = ctx["c_staff"].post(
        f"/api/v1/b2b/admin/enquiries/{enq_id}/assign/",
        {"assigned_to_id": staff_user.pk, "status": "in_progress"},
        format="json",
    )
    assert assigned.status_code == 200
    assert assigned.json()["status"] == "in_progress"
    assert assigned.json()["assigned_to"] == staff_user.pk

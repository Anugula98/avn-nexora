from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
import trimesh
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.rbac import ROLE_CUSTOMER, ROLE_QUOTATION_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from integrations.payment import FakePaymentProvider
from invoices.models import Invoice
from orders.models import Order
from pricing.services import create_new_pricing_version
from printing.models import (
    ModelFile,
    PrintColor,
    PrintDeliveryOption,
    PrintFinishOption,
    PrintInfillOption,
    PrintLayerHeight,
    PrintMaterial,
)
from printing.storage import save_local_object
from printing.tasks import analyze_model_file
from quotations.models import QuoteRequest
from quotations.serializers import QuoteCheckoutSerializer
from quotations.tasks import expire_stale_quotes_task
from shipping.models import DeliveryArea

User = get_user_model()


@pytest.fixture
def tmp_private_storage(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private_storage"
    settings.CLOUDINARY_URL = ""
    settings.CLOUDINARY_CLOUD_NAME = ""
    settings.CLOUDINARY_API_KEY = ""
    settings.CLOUDINARY_API_SECRET = ""
    return settings.PRIVATE_STORAGE_ROOT


def _setup_configured_model(*, user) -> str:
    call_command("seed_printing_options")
    create_new_pricing_version(
        actor=user,
        data={
            "machine_rate_per_hour_inr": Decimal("100.00"),
            "wastage_percent": Decimal("10.00"),
            "markup_percent": Decimal("25.00"),
            "minimum_charge_inr": Decimal("100.00"),
            "gst_rate_percent": Decimal("18.00"),
            "material_rates": [
                {
                    "material_code": "pla",
                    "material_name": "PLA",
                    "density_g_per_cm3": Decimal("1.2400"),
                    "rate_per_gram_inr": Decimal("2.5000"),
                }
            ],
        },
    )

    cube = trimesh.creation.box(extents=[30.0, 30.0, 30.0])
    payload = bytes(cube.export(file_type="stl"))
    key = f"printing/models/user-{user.pk}/quote_cube.stl"
    save_local_object(key, payload)
    mf = ModelFile.objects.create(
        owner=user,
        original_name="quote_cube.stl",
        size_bytes=len(payload),
        format=ModelFile.FORMAT_STL,
        storage_key=key,
        status=ModelFile.STATUS_UPLOADED,
    )
    analyze_model_file(str(mf.id))

    pla = PrintMaterial.objects.get(code="pla")
    color = PrintColor.objects.filter(materials=pla).first()
    lh = PrintLayerHeight.objects.filter(materials=pla).first()
    infill = PrintInfillOption.objects.filter(materials=pla).first()
    finish = PrintFinishOption.objects.filter(materials=pla).first()
    delivery = PrintDeliveryOption.objects.first()

    assert color and lh and infill and finish and delivery

    client = APIClient()
    client.force_authenticate(user=user)
    cfg_res = client.post(
        f"/api/v1/printing/files/{mf.id}/configure/",
        {
            "material_id": pla.id,
            "color_id": color.id,
            "layer_height_id": lh.id,
            "infill_id": infill.id,
            "finish_id": finish.id,
            "delivery_option_id": delivery.id,
            "quantity": 2,
            "scale_percent": 100,
        },
        format="json",
    )
    assert cfg_res.status_code == 201
    return str(cfg_res.json()["id"])


@pytest.mark.django_db
def test_full_quotation_to_paid_job_and_invoice(
    tmp_private_storage, settings, django_capture_on_commit_callbacks
):
    from checkout.sellers import get_default_seller

    seller = get_default_seller()
    seller.gstin = "29AABCA0000A1Z5"
    seller.save(update_fields=["gstin"])
    settings.PAYMENT_PROVIDER = "fake"
    ensure_rbac_groups()

    customer = User.objects.create_user(email="qbuyer@example.com", password="StrongPassword123!")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    other = User.objects.create_user(email="qother@example.com", password="StrongPassword123!")
    other.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    qm = User.objects.create_user(email="qm@example.com", password="StrongPassword123!")
    qm.groups.add(Group.objects.get(name=ROLE_QUOTATION_MANAGER))

    config_id = _setup_configured_model(user=customer)

    cust_client = APIClient()
    cust_client.force_authenticate(user=customer)

    # 1. Customer submits quote request
    sub_res = cust_client.post(
        "/api/v1/quotations/",
        {"configuration_id": config_id, "customer_notes": "Smooth top face"},
        format="json",
    )
    assert sub_res.status_code == 201
    quote_id = sub_res.json()["id"]
    assert sub_res.json()["status"] == QuoteRequest.STATUS_SUBMITTED
    assert sub_res.json()["auto_estimate_snapshot"]["breakdown"]["total_inr"]

    # 2. Other customer gets 403; customer gets 403 on admin endpoint
    other_client = APIClient()
    other_client.force_authenticate(user=other)
    assert other_client.get(f"/api/v1/quotations/{quote_id}/").status_code == 403
    assert other_client.post(f"/api/v1/quotations/{quote_id}/accept/").status_code == 403
    assert cust_client.get("/api/v1/quotations/admin/").status_code == 403

    # 3. Quotation Manager reviews & sends quote -> customer receives email
    qm_client = APIClient()
    qm_client.force_authenticate(user=qm)
    assert qm_client.post(f"/api/v1/quotations/admin/{quote_id}/review/").status_code == 200
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        send_res = qm_client.post(
            f"/api/v1/quotations/admin/{quote_id}/quote/",
            {
                "final_subtotal_inr": "1000.00",
                "shipping_inr": "80.00",
                "gst_rate_percent": "18.00",
                "staff_notes": "Verified wall thickness.",
            },
            format="json",
        )
    assert send_res.status_code == 200
    assert send_res.json()["status"] == QuoteRequest.STATUS_QUOTED
    assert send_res.json()["final_total_inr"] == "1274.40"  # 18% also on the delivery of 80.00
    assert len(mail.outbox) == 1

    # 4. Customer requests revision, manager re-quotes, customer accepts
    rev_res = cust_client.post(
        f"/api/v1/quotations/{quote_id}/request-revision/",
        {"customer_notes": "Please use 50% infill rate"},
        format="json",
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["status"] == QuoteRequest.STATUS_REVISION_REQUESTED

    re_send = qm_client.post(
        f"/api/v1/quotations/admin/{quote_id}/quote/",
        {"final_subtotal_inr": "900.00", "shipping_inr": "80.00"},
        format="json",
    )
    assert re_send.status_code == 200

    acc_res = cust_client.post(f"/api/v1/quotations/{quote_id}/accept/")
    assert acc_res.status_code == 200
    assert acc_res.json()["status"] == QuoteRequest.STATUS_ACCEPTED

    # 5. Editing price after acceptance is rejected
    edit_after_acc = qm_client.post(
        f"/api/v1/quotations/admin/{quote_id}/quote/",
        {"final_subtotal_inr": "1500.00", "shipping_inr": "80.00"},
        format="json",
    )
    assert edit_after_acc.status_code == 400

    # 6. Customer checks out accepted quote & pays through Phase 2 flow
    checkout_res = cust_client.post(
        f"/api/v1/quotations/{quote_id}/checkout/",
        {
            "recipient_name": "Aarav Patel",
            "phone": "9876543210",
            "line1": "12 MG Road",
            "city": "Pune",
            "state": "Maharashtra",
            "pin_code": "411001",
            "save_address": True,
        },
        format="json",
    )
    assert checkout_res.status_code == 200
    assert [row["city"] for row in cust_client.get("/api/v1/auth/addresses/").json()] == ["Pune"]
    # The typed client relies on the published shape.
    shape = QuoteCheckoutSerializer().fields
    assert set(checkout_res.json()) == set(shape)
    assert set(checkout_res.json()["payment"]) == set(shape["payment"].fields)
    pay_order_id = checkout_res.json()["payment"]["provider_order_id"]
    order_id = checkout_res.json()["order_id"]

    sig = FakePaymentProvider().sign_payment(pay_order_id, "pay_fake_quote_1")
    with django_capture_on_commit_callbacks(execute=True):  # the invoice job
        verify_res = cust_client.post(
            "/api/v1/payments/verify/",
            {
                "provider_order_id": pay_order_id,
                "provider_payment_id": "pay_fake_quote_1",
                "signature": sig,
            },
            format="json",
        )
    assert verify_res.status_code == 200

    quote = QuoteRequest.objects.get(id=quote_id)
    assert quote.status == QuoteRequest.STATUS_PAID
    assert Order.objects.get(pk=order_id).status == Order.STATUS_PAID
    assert Invoice.objects.filter(order_id=order_id).exists()
    assert AuditLog.objects.filter(
        model_name="quotations.QuoteRequest",
        object_id=str(quote.id),
    ).exists()


@pytest.mark.django_db
def test_expired_quote_cannot_be_accepted_and_expiry_task(tmp_private_storage):
    ensure_rbac_groups()
    customer = User.objects.create_user(email="qexp@example.com", password="StrongPassword123!")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    qm = User.objects.create_user(email="qmexp@example.com", password="StrongPassword123!")
    qm.groups.add(Group.objects.get(name=ROLE_QUOTATION_MANAGER))

    config_id = _setup_configured_model(user=customer)
    cust_client = APIClient()
    cust_client.force_authenticate(user=customer)
    qm_client = APIClient()
    qm_client.force_authenticate(user=qm)

    q1_id = cust_client.post(
        "/api/v1/quotations/", {"configuration_id": config_id}, format="json"
    ).json()["id"]
    qm_client.post(
        f"/api/v1/quotations/admin/{q1_id}/quote/",
        {"final_subtotal_inr": "500.00", "shipping_inr": "0.00"},
        format="json",
    )
    QuoteRequest.objects.filter(id=q1_id).update(expires_at=timezone.now() - timedelta(hours=1))

    acc_res = cust_client.post(f"/api/v1/quotations/{q1_id}/accept/")
    assert acc_res.status_code == 400
    assert "expired" in acc_res.json()["detail"].lower()
    assert QuoteRequest.objects.get(id=q1_id).status == QuoteRequest.STATUS_EXPIRED

    # Scheduled expiry task also expires stale quoted items
    q2_id = cust_client.post(
        "/api/v1/quotations/", {"configuration_id": config_id}, format="json"
    ).json()["id"]
    qm_client.post(
        f"/api/v1/quotations/admin/{q2_id}/quote/",
        {"final_subtotal_inr": "500.00", "shipping_inr": "0.00"},
        format="json",
    )
    QuoteRequest.objects.filter(id=q2_id).update(expires_at=timezone.now() - timedelta(minutes=5))
    assert expire_stale_quotes_task() == 1
    assert QuoteRequest.objects.get(id=q2_id).status == QuoteRequest.STATUS_EXPIRED


@pytest.mark.django_db
def test_no_quote_for_a_file_that_is_no_longer_stored(tmp_private_storage):
    user = User.objects.create_user(email="gone@example.com", password="StrongPassword123!")
    config_id = _setup_configured_model(user=user)
    ModelFile.objects.update(status=ModelFile.STATUS_EXPIRED)
    client = APIClient()
    client.force_authenticate(user)
    res = client.post("/api/v1/quotations/", {"configuration_id": config_id}, format="json")
    assert res.status_code == 400
    assert "no longer stored" in res.json()["detail"]


@pytest.mark.django_db
def test_a_quote_is_not_sold_outside_the_delivery_areas(tmp_private_storage):
    user = User.objects.create_user(email="area@example.com", password="StrongPassword123!")
    config_id = _setup_configured_model(user=user)
    client = APIClient()
    client.force_authenticate(user)
    res = client.post("/api/v1/quotations/", {"configuration_id": config_id}, format="json")
    quote = QuoteRequest.objects.get(id=res.json()["id"])
    QuoteRequest.objects.filter(pk=quote.pk).update(
        status="accepted", final_subtotal_inr="100.00", final_total_inr="100.00"
    )
    DeliveryArea.objects.create(pin_prefix="560")
    res = client.post(
        f"/api/v1/quotations/{quote.pk}/checkout/",
        {
            "recipient_name": "D", "phone": "9999999999", "line1": "MG Road",
            "city": "Delhi", "state": "Delhi", "pin_code": "110001",
        },
        format="json",
    )
    assert res.status_code == 400
    assert "do not deliver to PIN code 110001" in res.json()["detail"]

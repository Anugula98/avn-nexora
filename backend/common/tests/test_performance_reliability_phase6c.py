from __future__ import annotations

from decimal import Decimal
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.rbac import ROLE_PRODUCT_MANAGER, ensure_rbac_groups
from catalog.models import Category, Product
from catalog.services import ACTIVE_CATEGORIES_CACHE_KEY
from common.models import DeadLetterTask
from common.tasks import record_dead_letter_task
from invoices.models import Invoice
from orders.models import Order

User = get_user_model()


@pytest.mark.django_db
def test_catalog_hot_read_cache_invalidation_and_explain():
    ensure_rbac_groups()
    cache.delete(ACTIVE_CATEGORIES_CACHE_KEY)

    pm = User.objects.create_user(email="pm6c@example.com", password="StrongPassword!2026")
    pm.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
    c_pm = APIClient()
    c_pm.force_authenticate(user=pm)

    Category.objects.create(name="Filaments", slug="filaments", is_active=True)

    # First read populates cache
    res1 = APIClient().get("/api/v1/catalog/categories/")
    assert res1.status_code == 200
    assert len(res1.json()) == 1
    assert cache.get(ACTIVE_CATEGORIES_CACHE_KEY) is not None

    # Creating a category via admin invalidates cache
    c_pm.post(
        "/api/v1/admin/catalog/categories/",
        {"name": "Resins", "slug": "resins", "is_active": True},
        format="json",
    )
    assert cache.get(ACTIVE_CATEGORIES_CACHE_KEY) is None

    res2 = APIClient().get("/api/v1/catalog/categories/")
    assert len(res2.json()) == 2

    # EXPLAIN executes cleanly on indexed query
    plan = Product.objects.filter(is_active=True, product_type="printer").explain()
    assert isinstance(plan, str) and len(plan) > 0


@pytest.mark.django_db
def test_celery_dead_letter_persistence():
    dlq = record_dead_letter_task(
        task_id="task-dlq-001",
        task_name="payments.tasks.process_payment_event_task",
        args=["evt_123"],
        kwargs={"retry": 3},
        exception="TimeoutError('upstream timeout')",
        traceback_text="Traceback ...",
    )
    assert DeadLetterTask.objects.filter(pk=dlq.pk, task_id="task-dlq-001").exists()


@pytest.mark.django_db
def test_graceful_degradation_when_razorpay_or_storage_down(tmp_path):
    order = Order.objects.create(
        customer_email="deg@example.com",
        subtotal_inr=Decimal("1000.00"),
        total_inr=Decimal("1000.00"),
    )

    # Razorpay timeout returns 503 without crashing or altering order
    with patch("payments.services.initiate_payment", side_effect=TimeoutError("Razorpay down")):
        res = APIClient().post(
            f"/api/v1/payments/orders/{order.order_number}/initiate/",
            # The order's token: starting a payment now always requires access to the order
            # (payments/tests/test_initiate_access.py); this test is about the timeout path.
            {"token": order.lookup_token},
            format="json",
        )
    assert res.status_code == 503
    assert "temporarily unavailable" in res.json()["detail"].lower()

    # Invoice storage failure returns 503 cleanly
    user = User.objects.create_user(email="deguser@example.com", password="StrongPassword!2026")
    pdf_path = tmp_path / "inv.pdf"
    pdf_path.write_bytes(b"%PDF-1.4")
    inv = Invoice.objects.create(
        invoice_number="INV/2026-27/0001",
        financial_year="2026-27",
        order_id=order.pk,
        user_id=user.pk,
        customer_email=user.email,
        place_of_supply="Maharashtra",
        subtotal_inr=Decimal("1000.00"),
        total_inr=Decimal("1000.00"),
        total_in_words="One Thousand Rupees Only",
        pdf_path=str(pdf_path),
    )
    c_user = APIClient()
    c_user.force_authenticate(user=user)
    link_res = c_user.get(f"/api/v1/invoices/{inv.pk}/download-link/")
    assert link_res.status_code == 200
    download_url = link_res.json()["download_url"]
    with patch("pathlib.Path.open", side_effect=OSError("S3/disk unreachable")):
        dl = c_user.get(download_url)
    assert dl.status_code == 503

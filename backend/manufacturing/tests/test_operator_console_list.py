"""The operator console lists every job that still needs an operator action (found in F3 e2e:
completed jobs vanished, so QC, packing and shipping could not be done from the console)."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.rbac import ROLE_MANUFACTURING_OPERATOR, ensure_rbac_groups
from common.testing import make_order
from manufacturing.models import PrintJob
from shipping.models import Shipment

pytestmark = pytest.mark.django_db


def _job(status: str, **extra) -> PrintJob:
    return PrintJob.objects.create(
        material_code="pla",
        color_name="Cyan",
        status=status,
        estimated_grams=Decimal("10.0000"),
        estimated_time_hours=Decimal("1.0000"),
        **extra,
    )


def test_console_lists_jobs_awaiting_qc_packing_shipping_or_reprint() -> None:
    ensure_rbac_groups()
    op = get_user_model().objects.create_user(email="console@example.com", password="x-Strong-1!")
    op.groups.add(Group.objects.get(name=ROLE_MANUFACTURING_OPERATOR))

    queued = _job(PrintJob.STATUS_QUEUED)
    completed = _job(PrintJob.STATUS_COMPLETED)
    qc_passed = _job(PrintJob.STATUS_QC_PASSED)
    awaiting_ship = _job(PrintJob.STATUS_PACKED, order_id=make_order().pk)
    failed = _job(PrintJob.STATUS_FAILED)

    shipped_order = make_order()
    Shipment.objects.create(order=shipped_order, awb_number="DEMO-AWB-1", courier="fake")
    shipped = _job(PrintJob.STATUS_PACKED, order_id=shipped_order.pk)
    reprinted = _job(PrintJob.STATUS_FAILED)
    _job(PrintJob.STATUS_QUEUED, parent_job=reprinted)

    client = APIClient()
    client.force_authenticate(op)
    res = client.get("/api/v1/manufacturing/jobs/")
    assert res.status_code == 200
    listed = {row["id"] for row in res.json()}

    for job in (queued, completed, qc_passed, awaiting_ship, failed):
        assert str(job.pk) in listed, job.status
    assert str(shipped.pk) not in listed, "already handed to the courier"
    assert str(reprinted.pk) not in listed, "already reprinted"

"""Cancelling an order must stop its print jobs (L-40, found 2026-12-13).

Nothing in manufacturing reacted to a cancelled order: the customer was refunded while the job
stayed in the queue and could still be assigned, printed, reprinted and packed.
"""

from decimal import Decimal

import pytest
from django.core import mail
from django.core.exceptions import ValidationError
from django.urls import reverse

from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ROLE_MANUFACTURING_OPERATOR
from manufacturing.models import Printer, PrintJob, PrintJobEvent
from manufacturing.services import (
    assign_print_job,
    get_customer_order_manufacturing_status,
    get_operator_console_jobs,
    inspect_print_job,
    pack_print_job,
    reprint_failed_job,
    start_print_job,
)
from orders.models import Order
from orders.services import cancel_order
from orders.tests.test_staff_admin import _act, _staff

pytestmark = pytest.mark.django_db

STARTED = [PrintJob.STATUS_PRINTING, PrintJob.STATUS_PAUSED]
MADE = [PrintJob.STATUS_COMPLETED, PrintJob.STATUS_QC_PASSED, PrintJob.STATUS_PACKED]


def _printer(**kwargs) -> Printer:
    return Printer.objects.create(
        name="P1",
        model_name="H2D",
        supported_materials=["pla"],
        **{"status": Printer.STATUS_AVAILABLE, **kwargs},
    )


def _job(status: str, *, printer: Printer | None = None) -> PrintJob:
    order = Order.objects.create(
        customer_email="print@avnnexora.in",
        subtotal_inr=Decimal("500.00"),
        total_inr=Decimal("500.00"),
        status=Order.STATUS_PAID,
    )
    return PrintJob.objects.create(
        order=order, material_code="pla", status=status, assigned_printer=printer
    )


def _cancel(job: PrintJob) -> PrintJob:
    assert job.order_id is not None
    cancel_order(job.order_id)
    job.refresh_from_db()
    return job


@pytest.mark.parametrize("status", [PrintJob.STATUS_QUEUED, PrintJob.STATUS_ASSIGNED])
def test_jobs_not_started_are_cancelled_with_the_order(status: str) -> None:
    other = _job(status)
    job = _cancel(_job(status))
    assert job.status == "cancelled"
    event = PrintJobEvent.objects.get(job=job)
    assert (event.from_status, event.to_status) == (status, "cancelled")
    assert get_operator_console_jobs() == [other]  # another customer's job is untouched


@pytest.mark.parametrize("status", STARTED + MADE)
def test_started_jobs_are_left_for_staff_and_flagged_in_admin(status: str) -> None:
    normal = _job(status)
    job = _cancel(_job(status, printer=_printer()))
    assert job.status == status

    client = _staff(ROLE_MANUFACTURING_OPERATOR)
    page = client.get(
        reverse("admin:manufacturing_printjob_changelist"), {"order_cancelled": "yes"}
    )
    assert page.status_code == 200
    assert job.job_number in page.content.decode()
    assert normal.job_number not in page.content.decode()


def test_staff_stop_a_running_job_in_admin_and_the_printer_is_freed() -> None:
    printer = _printer(status=Printer.STATUS_PRINTING)
    job = _cancel(_job(PrintJob.STATUS_PRINTING, printer=printer))
    normal = _job(PrintJob.STATUS_PRINTING)

    _act(_staff(ROLE_FINANCE), "manufacturing_printjob", "close_cancelled_action", [str(job.pk)])
    job.refresh_from_db()
    assert job.status == PrintJob.STATUS_PRINTING  # not finance's job

    page = _act(
        _staff(ROLE_MANUFACTURING_OPERATOR),
        "manufacturing_printjob",
        "close_cancelled_action",
        [str(job.pk), str(normal.pk)],
    )
    for obj in (job, normal, printer):
        obj.refresh_from_db()
    assert job.status == "cancelled"
    assert printer.status == Printer.STATUS_AVAILABLE
    assert normal.status == PrintJob.STATUS_PRINTING  # its order is not cancelled
    assert "order is not cancelled" in page.content.decode()


def test_no_new_work_on_a_cancelled_order() -> None:
    printer = _printer()
    stale = _job(PrintJob.STATUS_QUEUED)  # an operator's page loaded before the cancellation
    _cancel(PrintJob.objects.get(pk=stale.pk))
    with pytest.raises(ValidationError, match="cancelled"):
        assign_print_job(job=stale, printer=printer)
    stale.refresh_from_db()
    assert stale.status == "cancelled"

    paused = _cancel(_job(PrintJob.STATUS_PAUSED, printer=printer))
    with pytest.raises(ValidationError, match="cancelled"):
        start_print_job(job=paused)

    failed = _cancel(_job(PrintJob.STATUS_FAILED))
    with pytest.raises(ValidationError, match="cancelled"):
        reprint_failed_job(job=failed)
    assert failed not in get_operator_console_jobs()

    checked = _cancel(_job(PrintJob.STATUS_QC_PASSED))
    with pytest.raises(ValidationError, match="cancelled"):
        pack_print_job(job=checked)


def test_failed_quality_check_on_a_cancelled_order_makes_no_reprint() -> None:
    job = _cancel(_job(PrintJob.STATUS_COMPLETED))
    inspection, rework = inspect_print_job(job=job, passed=False, notes="warped")
    assert rework is None
    assert inspection.rework_triggered is False
    assert PrintJob.objects.count() == 1


def test_console_keeps_finished_jobs_that_have_no_order() -> None:
    job = PrintJob.objects.create(material_code="pla", status=PrintJob.STATUS_COMPLETED)
    assert get_operator_console_jobs() == [job]


def test_customer_sees_cancelled_not_printing() -> None:
    user = User.objects.create_user(email="maker@avnnexora.in", password="x-Buyer-Pass-1")
    job = _job(PrintJob.STATUS_PRINTING)
    assert job.order_id is not None
    Order.objects.filter(pk=job.order_id).update(user_id=user.pk)
    _cancel(job)
    mail.outbox.clear()
    assert job.order_id is not None
    payload = get_customer_order_manufacturing_status(order_id=job.order_id, user=user)
    assert [j["customer_status"] for j in payload["jobs"]] == ["Cancelled"]

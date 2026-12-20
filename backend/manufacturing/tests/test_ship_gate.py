"""An order ships only when every print job it still needs has passed (PROD-094)."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from manufacturing.models import PrintJob
from manufacturing.services import assert_order_ready_to_ship
from orders.models import Order
from shipping.models import Shipment
from shipping.services import create_shipment_for_order

pytestmark = pytest.mark.django_db


def _order(*statuses: str) -> tuple[Order, list[PrintJob]]:
    order = Order.objects.create(
        customer_email="gate@avnnexora.in",
        subtotal_inr=Decimal("500.00"),
        total_inr=Decimal("500.00"),
        status=Order.STATUS_PAID,
    )
    jobs = [PrintJob.objects.create(order=order, material_code="pla", status=s) for s in statuses]
    return order, jobs


@pytest.mark.parametrize(
    "other", ["queued", "assigned", "printing", "paused", "completed", "failed"]
)
def test_one_passed_print_does_not_release_the_others(other: str) -> None:
    order, (_passed, waiting) = _order("qc_passed", other)
    with pytest.raises(ValidationError, match=waiting.job_number):
        create_shipment_for_order(order_id=order.pk)
    assert not Shipment.objects.exists()


def test_all_passed_or_packed_ships() -> None:
    order, _ = _order("qc_passed", "packed")
    assert create_shipment_for_order(order_id=order.pk).awb_number


def test_a_failed_print_counts_until_its_reprint_passes() -> None:
    order, (_passed, failed) = _order("qc_passed", "failed")
    reprint = PrintJob.objects.create(
        order=order, material_code="pla", status="queued", parent_job=failed
    )
    with pytest.raises(ValidationError, match=reprint.job_number):
        assert_order_ready_to_ship(order_id=order.pk)
    reprint.status = PrintJob.STATUS_QC_PASSED
    reprint.save()
    assert_order_ready_to_ship(order_id=order.pk)


def test_cancelled_prints_do_not_count_but_cannot_release_an_order_alone() -> None:
    order, _ = _order("qc_passed", "cancelled")
    assert_order_ready_to_ship(order_id=order.pk)
    nothing_made, _ = _order("cancelled")
    with pytest.raises(ValidationError, match="cancelled"):
        assert_order_ready_to_ship(order_id=nothing_made.pk)


def test_an_order_without_prints_is_not_held() -> None:
    order, _ = _order()
    assert_order_ready_to_ship(order_id=order.pk)

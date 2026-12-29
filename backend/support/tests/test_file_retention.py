"""Customers' files go 180 days after the case ended; the records stay (PROD-095)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from unittest import mock

import pytest
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.utils import timezone

from common.testing import make_order
from manufacturing.models import PrintJob
from orders.models import Order
from printing.models import PersonalisedAsset, PersonalisedOrder, PersonalisedProductType
from printing.storage import read_object_bytes, save_private_object
from printing.tasks import purge_old_personalised_pictures_task
from returns.models import ReturnPhoto, ReturnRequest
from returns.tasks import purge_old_return_photos_task
from support.models import SupportTicket, TicketAttachment
from support.services import create_ticket
from support.tasks import purge_old_ticket_files_task

pytestmark = pytest.mark.django_db
OLD, RECENT = 181, 179


@pytest.fixture(autouse=True)
def _files(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private"
    settings.MEDIA_ROOT = tmp_path / "media"


def _age(row, days: int, **changes) -> None:
    when = timezone.now() - timedelta(days=days)
    type(row).objects.filter(pk=row.pk).update(updated_at=when, **changes)


def _key(folder: str) -> str:
    key = f"{folder}/{uuid.uuid4().hex}.png"
    save_private_object(key, b"picture")
    return key


def _stored(row) -> bool:
    try:
        return read_object_bytes(row.storage_key) == b"picture"
    except FileNotFoundError:
        return False


def _left(model, rows) -> list[bool]:
    """For each row: is it kept? The file must be kept or gone together with it."""
    kept = set(model.objects.values_list("pk", flat=True))
    assert [_stored(row) for row in rows] == [row.pk in kept for row in rows]
    return [row.pk in kept for row in rows]


def _photo(status: str, days: int) -> ReturnPhoto:
    ret = ReturnRequest.objects.create(
        order=make_order(), customer_email="a@demo.invalid", reason="damaged", status=status
    )
    _age(ret, days)
    return ReturnPhoto.objects.create(
        return_request=ret, storage_key=_key("returns"), file_name="a.png",
        content_type="image/png", size_bytes=7,
    )


def test_photos_of_finished_returns_go_after_the_period():
    rows = [
        _photo(ReturnRequest.STATUS_REFUNDED, OLD),
        _photo(ReturnRequest.STATUS_REJECTED, OLD),
        _photo(ReturnRequest.STATUS_REFUNDED, RECENT),
        _photo(ReturnRequest.STATUS_REQUESTED, OLD),
    ]
    assert purge_old_return_photos_task() == 2
    assert _left(ReturnPhoto, rows) == [False, False, True, True]
    assert ReturnRequest.objects.count() == 4


def _attachment(status: str, days: int, key: str = "") -> TicketAttachment:
    ticket = create_ticket(
        customer=None, customer_email="a@demo.invalid", subject="Help",
        category=SupportTicket.CAT_TECHNICAL, body="Hello",
    )
    _age(ticket, days, status=status)
    return TicketAttachment.objects.create(
        ticket=ticket, file_name="a.png", content_type="image/png", size_bytes=7,
        storage_key=key or _key("support"), sha256="0" * 64,
    )


def test_files_of_finished_tickets_go_after_the_period():
    rows = [
        _attachment(SupportTicket.STATUS_CLOSED, OLD),
        _attachment(SupportTicket.STATUS_RESOLVED, OLD),
        _attachment(SupportTicket.STATUS_CLOSED, RECENT),
        _attachment(SupportTicket.STATUS_WAITING_CUSTOMER, OLD),
    ]
    assert purge_old_ticket_files_task() == 2
    assert _left(TicketAttachment, rows) == [False, False, True, True]
    assert SupportTicket.objects.count() == 4


def test_a_ticket_file_from_the_old_folder_goes_too():
    folder = django_settings.MEDIA_ROOT / "private_support"
    folder.mkdir(parents=True)
    (folder / "old.png").write_bytes(b"picture")
    _attachment(SupportTicket.STATUS_CLOSED, OLD, key="old.png")
    assert purge_old_ticket_files_task() == 1
    assert not (folder / "old.png").exists()


def test_a_file_that_cannot_be_deleted_is_tried_again():
    row = _attachment(SupportTicket.STATUS_CLOSED, OLD)
    with mock.patch("support.services.delete_object", side_effect=OSError("storage down")):
        assert purge_old_ticket_files_task() == 0
    assert _left(TicketAttachment, [row]) == [True]
    assert purge_old_ticket_files_task() == 1


def _picture(status: str, days: int, *, job: str = "", order_status: str = "") -> PersonalisedAsset:
    user = get_user_model().objects.create_user(email=f"{uuid.uuid4().hex}@demo.invalid")
    kind, _ = PersonalisedProductType.objects.get_or_create(code="gift", defaults={"name": "Gift"})
    request = PersonalisedOrder.objects.create(customer=user, product_type=kind, status=status)
    _age(request, days)
    if job:
        order = None
        if order_status:
            order = make_order()
            _age(order, days, status=order_status)
        row = PrintJob.objects.create(
            personalised_order_id=request.pk, order=order, status=job, material_code="pla"
        )
        _age(row, days)
    asset = PersonalisedAsset.objects.create(
        personalised_order=request, role=PersonalisedAsset.ROLE_CUSTOMER_PHOTO,
        original_name="a.png", mime_type="image/png", size_bytes=7,
        storage_key=_key("personalised"), checksum_sha256="0" * 64,
    )
    PersonalisedAsset.objects.filter(pk=asset.pk).update(
        created_at=timezone.now() - timedelta(days=days)
    )
    return asset


def test_personalised_pictures_go_only_when_nothing_needs_them():
    production = PersonalisedOrder.STATUS_IN_PRODUCTION
    gone = [
        _picture(production, OLD, job="packed", order_status=Order.STATUS_DELIVERED),
        _picture(production, OLD, job="cancelled"),
        _picture(PersonalisedOrder.STATUS_SUBMITTED, OLD),
    ]
    kept = [
        _picture(production, RECENT, job="packed", order_status=Order.STATUS_DELIVERED),
        _picture(production, OLD, job="packed", order_status=Order.STATUS_PROCESSING),
        _picture(production, OLD, job="printing"),
        _picture(PersonalisedOrder.STATUS_APPROVED, OLD),  # still waits for its print job
        _picture(PersonalisedOrder.STATUS_SUBMITTED, RECENT),
    ]
    assert purge_old_personalised_pictures_task() == len(gone)
    assert _left(PersonalisedAsset, gone) == [False] * 3
    assert _left(PersonalisedAsset, kept) == [True] * 5
    assert PersonalisedOrder.objects.count() == 8


def test_the_jobs_run_every_day():
    tasks = {job["task"] for job in django_settings.CELERY_BEAT_SCHEDULE.values()}
    for task in (
        purge_old_return_photos_task, purge_old_ticket_files_task,
        purge_old_personalised_pictures_task,
    ):
        assert task.name in tasks

"""Finished 3D uploads are deleted after the retention period, unless still needed (L-76)."""

import uuid
from datetime import timedelta
from unittest import mock

import pytest
from django.conf import settings
from django.utils import timezone

from accounts.models import User
from common.testing import make_order
from manufacturing.models import PrintJob
from orders.models import Order
from printing.models import ModelFile
from printing.services import cleanup_expired_uploads
from printing.storage import save_private_object
from quotations.models import QuoteRequest

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _private_files(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path
    for name in ("URL", "CLOUD_NAME", "API_KEY", "API_SECRET"):
        setattr(settings, f"CLOUDINARY_{name}", "")


def _file(*, days_past: int = 1, status: str = ModelFile.STATUS_UPLOADED) -> ModelFile:
    key = f"models/{uuid.uuid4().hex}.stl"
    save_private_object(key, b"solid x\nendsolid x\n")
    return ModelFile.objects.create(
        original_name="part.stl", format="stl", storage_key=key, status=status,
        expires_at=timezone.now() - timedelta(days=days_past),
    )


def _quote(mf: ModelFile, status: str, order: Order | None = None) -> QuoteRequest:
    email = f"{uuid.uuid4().hex}@demo.invalid"
    user = User.objects.create_user(email=email, password="Strong!2026x")
    return QuoteRequest.objects.create(
        customer=user, customer_email=user.email, configuration_id=uuid.uuid4(),
        model_file_id=mf.pk, status=status, order=order,
    )


def _kept(mf: ModelFile) -> bool:
    cleanup_expired_uploads()
    mf.refresh_from_db()
    kept = mf.status != ModelFile.STATUS_EXPIRED
    assert (settings.PRIVATE_STORAGE_ROOT / mf.storage_key).exists() is kept
    return kept


@pytest.mark.parametrize("status", ["uploaded", "manual_review_only"])
def test_a_finished_upload_is_deleted_after_its_date(status):
    assert not _kept(_file(status=status))


def test_a_file_before_its_date_is_kept():
    assert _kept(_file(days_past=-1))


@pytest.mark.parametrize("status", ["submitted", "under_review", "quoted", "accepted", "paid"])
def test_a_file_an_open_quote_needs_is_kept(status):
    mf = _file()
    _quote(mf, status)
    assert _kept(mf)


@pytest.mark.parametrize("status", ["rejected", "expired"])
def test_a_closed_quote_does_not_keep_the_file(status):
    mf = _file()
    _quote(mf, status)
    assert not _kept(mf)


def test_a_paid_quote_keeps_the_file_until_its_order_is_long_finished():
    mf = _file()
    order = make_order("599.00")
    _quote(mf, "paid", order)
    Order.objects.filter(pk=order.pk).update(status=Order.STATUS_PROCESSING)
    assert _kept(mf)
    Order.objects.filter(pk=order.pk).update(status=Order.STATUS_DELIVERED)
    assert _kept(mf)  # a faulty print may have to be made again
    Order.objects.filter(pk=order.pk).update(updated_at=timezone.now() - timedelta(days=31))
    assert not _kept(mf)


def test_a_print_job_that_is_not_finished_keeps_the_file():
    mf = _file()
    job = PrintJob.objects.create(model_file_id=mf.pk, material_code="pla", status="printing")
    assert _kept(mf)
    PrintJob.objects.filter(pk=job.pk).update(status="cancelled")
    assert not _kept(mf)


def test_a_file_that_could_not_be_deleted_is_tried_again():
    mf = _file()
    with mock.patch("printing.services.delete_object", side_effect=OSError("storage down")):
        assert _kept(mf)
    assert not _kept(mf)

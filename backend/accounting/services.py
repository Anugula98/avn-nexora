from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from django.core import signing
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from accounting.files import build_zip
from accounting.models import AccountingExport
from accounts.rbac import has_permission
from audit.services import record_audit_event

logger = logging.getLogger(__name__)

PERMISSION = "accounts.manage_finance"
LINK_SALT = "avn_nexora.accounting.export"
LINK_SECONDS = 10 * 60
KEEP_DAYS = 7


def _audit(export: AccountingExport, action: str, actor: Any = None) -> None:
    record_audit_event(  # transaction-ok: every caller below is atomic
        action=action,
        model_name="accounting.AccountingExport",
        object_id=str(export.pk),
        actor=actor,
        new_values={
            "seller_id": export.seller_id,
            "date_from": str(export.date_from),
            "date_to": str(export.date_to),
        },
    )


def _require_finance(user: Any) -> None:
    if not has_permission(user, PERMISSION):
        raise PermissionDenied("Only finance staff can export accounting data.")


@transaction.atomic
def request_export(export: AccountingExport, *, user: Any) -> AccountingExport:
    """Save a new export and have it built in the background."""
    _require_finance(user)
    export.requested_by = user
    export.full_clean()
    export.save(force_insert=True)
    _audit(export, "request_accounting_export", user)
    # Old files hold customer data, so they do not stay around.
    AccountingExport.objects.filter(expires_at__lte=timezone.now(), content__isnull=False).update(
        content=None
    )
    transaction.on_commit(lambda: _enqueue(str(export.pk)))
    return export


def _enqueue(export_id: str) -> None:
    from accounting.tasks import build_export_task

    try:
        build_export_task.delay(export_id)
    except Exception:  # noqa: BLE001 - the request is saved; show it as failed, not as a 500
        logger.exception("Could not queue accounting export %s", export_id)
        mark_failed(export_id)


@transaction.atomic
def build_export(export_id: str) -> None:
    export = (
        AccountingExport.objects.select_for_update(of=("self",))
        .select_related("seller")
        .get(pk=export_id)
    )
    if export.status == AccountingExport.STATUS_READY:
        return  # the task ran twice
    export.content = build_zip(export)
    export.status = AccountingExport.STATUS_READY
    export.expires_at = timezone.now() + timedelta(days=KEEP_DAYS)
    export.save(update_fields=["content", "status", "expires_at"])
    _audit(export, "build_accounting_export", export.requested_by)


@transaction.atomic
def mark_failed(export_id: str) -> None:
    export = AccountingExport.objects.select_for_update().get(pk=export_id)
    if export.status == AccountingExport.STATUS_WAITING:
        export.status = AccountingExport.STATUS_FAILED
        export.save(update_fields=["status"])
        _audit(export, "fail_accounting_export", export.requested_by)


def is_available(export: AccountingExport) -> bool:
    return (
        export.status == AccountingExport.STATUS_READY
        and export.expires_at is not None
        and export.expires_at > timezone.now()
    )


def make_link_token(export: AccountingExport, *, user: Any) -> str:
    _require_finance(user)
    return signing.dumps([str(export.pk), user.pk], salt=LINK_SALT)


@transaction.atomic
def open_link(token: str, *, user: Any) -> AccountingExport:
    """The export behind a download link, or PermissionDenied. Works only for who asked for it."""
    _require_finance(user)
    try:
        export_id, user_id = signing.loads(token, salt=LINK_SALT, max_age=LINK_SECONDS)
    except signing.BadSignature as exc:  # includes expired links
        raise PermissionDenied("This link has expired. Open the export again.") from exc
    export = AccountingExport.objects.filter(pk=export_id).first()
    if user_id != user.pk or export is None or not is_available(export) or not export.content:
        raise PermissionDenied("This file is not available. Request a new export.")
    _audit(export, "download_accounting_export", user)
    return export

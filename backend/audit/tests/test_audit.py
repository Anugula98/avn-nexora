import pytest

from audit.models import AuditLog
from audit.services import list_audit_logs, record_audit_event

pytestmark = pytest.mark.django_db


def test_audit_log_is_append_only() -> None:
    entry = record_audit_event(
        action=AuditLog.ACTION_CREATE,
        model_name="accounts.User",
        object_id="1",
        actor_email="admin@avnnexora.in",
        old_values={},
        new_values={"email": "admin@avnnexora.in"},
    )

    with pytest.raises(PermissionError):
        entry.action = AuditLog.ACTION_DELETE
        entry.save()

    with pytest.raises(PermissionError):
        entry.delete()

    with pytest.raises(PermissionError):
        AuditLog.objects.all().update(actor_email="tampered@example.com")

    with pytest.raises(PermissionError):
        AuditLog.objects.all().delete()

    logs = list_audit_logs(limit=10)
    assert len(logs) == 1
    assert logs[0]["actor_email"] == "admin@avnnexora.in"

from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.db import models
from django.db.models import Q
from django.utils import timezone

from audit.models import AuditLog


def forget_old_internet_addresses(*, older_than: timedelta) -> int:
    """Empty the internet address and browser of old entries; who did what stays.

    The one change that the append-only log allows: the privacy page promises it.
    """
    return (
        models.QuerySet(AuditLog)
        .filter(created_at__lt=timezone.now() - older_than)
        .exclude(Q(ip_address__isnull=True) & Q(user_agent=""))
        .update(ip_address=None, user_agent="")
    )


def record_audit_event(
    *,
    action: str,
    model_name: str,
    object_id: str = "",
    actor: Any = None,
    actor_email: str = "",
    old_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str = "",
) -> AuditLog:
    """Create an append-only audit log entry."""
    resolved_email = actor_email
    if not resolved_email and actor is not None and getattr(actor, "is_authenticated", False):
        resolved_email = getattr(actor, "email", "")

    resolved_actor = actor if getattr(actor, "is_authenticated", False) else None

    return AuditLog.objects.create(
        actor=resolved_actor,
        actor_email=resolved_email,
        action=action,
        model_name=model_name,
        object_id=str(object_id),
        old_values=old_values or {},
        new_values=new_values or {},
        ip_address=ip_address if ip_address and ip_address != "unknown" else None,
        user_agent=user_agent[:512],
    )


def list_audit_logs(limit: int = 100) -> list[dict[str, Any]]:
    """Return recent audit log entries as serializable dicts."""
    entries = AuditLog.objects.select_related("actor").all()[:limit]
    return [
        {
            "id": entry.id,
            "actor_id": entry.actor_id,
            "actor_email": entry.actor_email,
            "action": entry.action,
            "model_name": entry.model_name,
            "object_id": entry.object_id,
            "old_values": entry.old_values,
            "new_values": entry.new_values,
            "ip_address": entry.ip_address,
            "created_at": entry.created_at.isoformat(),
        }
        for entry in entries
    ]

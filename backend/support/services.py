from __future__ import annotations

import hashlib
import logging
import re
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, F, Q
from django.utils import timezone

from accounts.rbac import ROLE_ADMIN, ROLE_SUPPORT_AGENT, has_permission
from accounts.services import get_role_emails
from audit.services import record_audit_event
from notifications.events import queue_email
from printing.services import check_customer_file
from printing.storage import (
    delete_object,
    purge_file_rows,
    read_object_bytes,
    save_private_object,
)
from printing.validators import ModelFileValidationError
from support.models import (
    HelpArticle,
    ServiceRequest,
    ServiceRequestStatusHistory,
    SupportTicket,
    TicketAssignmentRule,
    TicketAttachment,
    TicketMessage,
)

logger = logging.getLogger(__name__)

# (first_response_hours, resolution_hours)
SLA_HOURS_BY_PRIORITY: dict[str, tuple[int, int]] = {
    SupportTicket.PRIO_URGENT: (1, 8),
    SupportTicket.PRIO_HIGH: (4, 24),
    SupportTicket.PRIO_MEDIUM: (12, 48),
    SupportTicket.PRIO_LOW: (24, 72),
}

ALLOWED_ATTACHMENT_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".pdf",
    ".txt",
    ".log",
    ".stl",
    ".3mf",
}
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024  # 10 MB

DANGEROUS_ATTACHMENT_MAGIC: tuple[tuple[bytes, str], ...] = (
    (b"MZ", "Executable file (PE/MZ) is not allowed."),
    (b"\x7fELF", "Executable file (ELF) is not allowed."),
    (b"\xfe\xed\xfa\xce", "Executable file (Mach-O) is not allowed."),
    (b"\xfe\xed\xfa\xcf", "Executable file (Mach-O) is not allowed."),
    (b"\xca\xfe\xba\xbe", "Executable/class binary is not allowed."),
    (b"#!", "Script file is not allowed."),
)

TICKET_NUMBER_RE = re.compile(r"(SUP-\d{8}-[A-F0-9]{8})", re.IGNORECASE)


# The stored type is ours, from the extension, because a browser can claim anything.
ATTACHMENT_CONTENT_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".log": "text/plain",
}
ATTACHMENT_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".webp": (b"RIFF",),
    ".pdf": (b"%PDF-",),
    ".3mf": (b"PK\x03\x04",),
}


def _old_attachment_path(storage_key: str) -> Path:
    """A file saved before A3, under the media folder."""
    root = (Path(settings.MEDIA_ROOT) / "private_support").resolve()
    path = (root / storage_key).resolve()
    if not path.is_relative_to(root):
        raise FileNotFoundError("File not found in storage.")
    return path


def read_attachment(attachment: TicketAttachment) -> bytes:
    if attachment.storage_key.startswith("support/"):
        return read_object_bytes(attachment.storage_key)
    return _old_attachment_path(attachment.storage_key).read_bytes()


def _delete_attachment_file(storage_key: str) -> None:
    if storage_key.startswith("support/"):
        delete_object(storage_key)
    else:
        _old_attachment_path(storage_key).unlink(missing_ok=True)


def purge_old_ticket_files(*, older_than: timedelta) -> int:
    """Delete the files of tickets that ended before ``older_than``; the ticket stays."""
    return purge_file_rows(
        TicketAttachment.objects.filter(
            ticket__status__in=(SupportTicket.STATUS_RESOLVED, SupportTicket.STATUS_CLOSED),
            ticket__updated_at__lt=timezone.now() - older_than,
        ),
        delete=_delete_attachment_file,
    )


def purge_old_tickets(*, older_than: timedelta) -> int:
    """Delete tickets with their messages that ended before ``older_than``.

    A ticket whose files are still there waits for ``purge_old_ticket_files``.
    """
    old = SupportTicket.objects.filter(
        status__in=(SupportTicket.STATUS_RESOLVED, SupportTicket.STATUS_CLOSED),
        updated_at__lt=timezone.now() - older_than,
        attachments__isnull=True,
    )
    count = old.count()
    old.delete()
    return count


def validate_ticket_attachment(*, file_name: str, payload: bytes) -> str:
    clean_name = Path(file_name or "").name.strip()
    if not clean_name:
        raise ValidationError("Attachment filename is required.")
    ext = Path(clean_name).suffix.lower()
    if ext not in ALLOWED_ATTACHMENT_EXTENSIONS:
        raise ValidationError(f"Unsupported attachment file extension '{ext}'.")
    if len(payload) == 0:
        raise ValidationError("Attachment file is empty.")
    if len(payload) > MAX_ATTACHMENT_BYTES:
        raise ValidationError("Attachment exceeds maximum allowed size of 10 MB.")
    for magic, reason in DANGEROUS_ATTACHMENT_MAGIC:
        if payload.startswith(magic):
            raise ValidationError(reason)
    signatures = ATTACHMENT_SIGNATURES.get(ext)
    if signatures and not payload.startswith(signatures):
        raise ValidationError(f"The file content does not match its '{ext}' extension.")
    return clean_name


def tickets_for_warranty_claims(claim_ids: list[int]) -> dict[int, list[SupportTicket]]:
    """The tickets opened about each warranty claim, newest first."""
    found: dict[int, list[SupportTicket]] = {}
    tickets = SupportTicket.objects.filter(warranty_claim_id__in=claim_ids).order_by("-created_at")
    for ticket in tickets.only("id", "ticket_number", "status", "warranty_claim_id"):
        found.setdefault(int(ticket.warranty_claim_id or 0), []).append(ticket)
    return found


@transaction.atomic
def create_ticket(
    *,
    customer: Any,
    customer_email: str,
    subject: str,
    category: str,
    body: str,
    priority: str = SupportTicket.PRIO_MEDIUM,
    order_id: int | None = None,
    product_id: int | None = None,
    serial_number: str = "",
    warranty_claim_id: int | None = None,
) -> SupportTicket:
    first_h, res_h = SLA_HOURS_BY_PRIORITY.get(priority, (12, 48))
    now = timezone.now()
    rule = (
        TicketAssignmentRule.objects.filter(category=category, is_active=True)
        .select_related("assignee")
        .first()
    )

    ticket = SupportTicket.objects.create(
        customer=customer if (customer is not None and customer.is_authenticated) else None,
        customer_email=customer_email.strip().lower(),
        subject=subject.strip(),
        category=category,
        priority=priority,
        status=SupportTicket.STATUS_OPEN,
        order_id=order_id,
        product_id=product_id,
        serial_number=serial_number.strip().upper(),
        warranty_claim_id=warranty_claim_id,
        assigned_to=rule.assignee if rule else None,
        first_response_due_at=now + timedelta(hours=first_h),
        resolution_due_at=now + timedelta(hours=res_h),
    )

    TicketMessage.objects.create(
        ticket=ticket,
        sender=customer if (customer is not None and customer.is_authenticated) else None,
        sender_email=ticket.customer_email,
        direction=TicketMessage.DIR_INBOUND,
        body=body.strip(),
        email_message_id=f"<{uuid.uuid4()}@avn-nexora.local>",
    )

    record_audit_event(
        action="create_ticket",
        model_name="support.SupportTicket",
        object_id=str(ticket.id),
        actor=customer if (customer is not None and customer.is_authenticated) else None,
        new_values={
            "ticket_number": ticket.ticket_number,
            "category": category,
            "priority": priority,
        },
    )
    _send_ticket_copy(ticket, body.strip())
    return ticket


def _send_ticket_copy(ticket: SupportTicket, body: str) -> None:
    """The complaint as recorded, with its number.

    E-Commerce Rules 2020, rule 4(5): a copy from 1 January 2027, and an answer in these times.
    """
    if not ticket.customer_email:
        return
    queue_email(
        recipients=[ticket.customer_email],
        subject=f"We received your message ({ticket.ticket_number})",
        body="\n\n".join(
            [
                f"Your ticket number is {ticket.ticket_number}.",
                "If this is a complaint, we confirm it within 48 hours and settle it within "
                "one month.",
                "This is what we recorded:",
                f"Subject: {ticket.subject}",
                body,
            ]
        ),
    )


def list_customer_tickets(*, user: Any) -> list[SupportTicket]:
    return list(
        SupportTicket.objects.filter(customer=user).prefetch_related("attachments")
    )


def assert_ticket_access(*, ticket: SupportTicket, user: Any) -> bool:
    """Return True if user is Support Agent/staff; raise PermissionError for non-owners."""
    if user is None or not getattr(user, "is_authenticated", False):
        raise PermissionError("Authentication required.")
    if has_permission(user, "accounts.manage_support"):
        return True
    user_email = getattr(user, "email", "").lower()
    if ticket.customer_id == user.pk or (
        ticket.customer_email and ticket.customer_email.lower() == user_email
    ):
        return False
    raise PermissionError("You do not have permission to access this support ticket.")


@transaction.atomic
def add_ticket_attachment(
    *,
    ticket: SupportTicket,
    user: Any,
    file_name: str,
    payload: bytes,
    message: TicketMessage | None = None,
) -> TicketAttachment:
    assert_ticket_access(ticket=ticket, user=user)
    clean_name = validate_ticket_attachment(file_name=file_name, payload=payload)
    ext = Path(clean_name).suffix.lower()
    try:
        check_customer_file(payload)
    except ModelFileValidationError as exc:
        raise ValidationError(str(exc)) from exc
    digest = hashlib.sha256(payload).hexdigest()
    storage_key = f"support/{ticket.id}/{uuid.uuid4().hex}{ext}"
    save_private_object(storage_key, payload)

    att = TicketAttachment.objects.create(
        ticket=ticket,
        message=message,
        uploaded_by=user if getattr(user, "is_authenticated", False) else None,
        file_name=clean_name,
        content_type=ATTACHMENT_CONTENT_TYPES.get(ext, "application/octet-stream"),
        size_bytes=len(payload),
        storage_key=storage_key,
        sha256=digest,
    )
    return att


@transaction.atomic
def reply_to_ticket(
    *,
    ticket: SupportTicket,
    actor: Any,
    body: str,
    direction: str,
    new_status: str | None = None,
) -> TicketMessage:
    is_agent = assert_ticket_access(ticket=ticket, user=actor)
    if direction in (TicketMessage.DIR_OUTBOUND, TicketMessage.DIR_INTERNAL) and not is_agent:
        raise PermissionError("Only support agents can send agent replies or internal notes.")

    text = body.strip()
    if not text:
        raise ValidationError("Reply body cannot be empty.")

    msg_id = f"<{uuid.uuid4()}@avn-nexora.local>"
    msg = TicketMessage.objects.create(
        ticket=ticket,
        sender=actor,
        sender_email=getattr(actor, "email", ""),
        direction=direction,
        body=text,
        email_message_id=msg_id,
    )

    now = timezone.now()
    if direction == TicketMessage.DIR_OUTBOUND:
        if ticket.first_responded_at is None:
            ticket.first_responded_at = now
            if now > ticket.first_response_due_at:
                ticket.sla_first_response_breached = True

        if new_status:
            ticket.status = new_status
        elif ticket.status == SupportTicket.STATUS_OPEN:
            ticket.status = SupportTicket.STATUS_WAITING_CUSTOMER

        queue_email(
            recipients=[ticket.customer_email],
            subject=f"[{ticket.ticket_number}] {ticket.subject}",
            body=text,
        )
    elif direction == TicketMessage.DIR_INBOUND:
        if ticket.status in (
            SupportTicket.STATUS_WAITING_CUSTOMER,
            SupportTicket.STATUS_RESOLVED,
        ):
            ticket.status = SupportTicket.STATUS_OPEN

    if new_status and direction != TicketMessage.DIR_OUTBOUND:
        ticket.status = new_status

    if ticket.status in (SupportTicket.STATUS_RESOLVED, SupportTicket.STATUS_CLOSED):
        if ticket.resolved_at is None:
            ticket.resolved_at = now
        if now > ticket.resolution_due_at:
            ticket.sla_resolution_breached = True

    ticket.save()
    record_audit_event(
        action="ticket_reply",
        model_name="support.SupportTicket",
        object_id=str(ticket.id),
        actor=actor,
        new_values={"direction": direction, "status": ticket.status},
    )
    return msg


@transaction.atomic
def ingest_inbound_email(
    *,
    from_email: str,
    subject: str,
    body: str,
    email_message_id: str = "",
) -> TicketMessage:
    """Thread an inbound customer email reply onto the matching SupportTicket.

    Anybody can write a ticket number into a mail. A mail from another address than the ticket's
    is kept as an internal note for staff, so it is never shown as the customer's words (PROD-105).
    """
    match = TICKET_NUMBER_RE.search(subject or "") or TICKET_NUMBER_RE.search(body or "")
    if not match:
        raise ValidationError("No ticket number (SUP-YYYYMMDD-XXXXXXXX) found in email.")

    ticket_number = match.group(1).upper()
    ticket = SupportTicket.objects.filter(ticket_number=ticket_number).first()
    if ticket is None:
        raise ValidationError(f"Ticket '{ticket_number}' not found.")

    if email_message_id:
        existing_msg = TicketMessage.objects.filter(email_message_id=email_message_id).first()
        if existing_msg is not None:
            return existing_msg

    sender_email = from_email.strip().lower()
    from_customer = sender_email == ticket.customer_email.strip().lower()
    msg = TicketMessage.objects.create(
        ticket=ticket,
        sender=ticket.customer if from_customer else None,
        sender_email=sender_email,
        direction=TicketMessage.DIR_INBOUND if from_customer else TicketMessage.DIR_INTERNAL,
        body=body.strip()
        if from_customer
        else f"Mail from {sender_email}, not the customer's address. Check before answering.\n\n"
        f"{body.strip()}",
        email_message_id=email_message_id or f"<{uuid.uuid4()}@inbound.local>",
    )
    if ticket.status in (SupportTicket.STATUS_WAITING_CUSTOMER, SupportTicket.STATUS_RESOLVED):
        ticket.status = SupportTicket.STATUS_OPEN
        ticket.save(update_fields=["status", "updated_at"])

    return msg


@transaction.atomic
def set_ticket_status(*, ticket: SupportTicket, actor: Any, status: str) -> SupportTicket:
    """Staff change a ticket's status without writing to the customer."""
    if not has_permission(actor, "accounts.manage_support"):
        raise PermissionError("Only support agents can change a ticket's status.")
    if status not in dict(SupportTicket.STATUS_CHOICES):
        raise ValidationError("Invalid ticket status.")
    locked = SupportTicket.objects.select_for_update().get(pk=ticket.pk)
    old_status = locked.status
    if old_status == status:
        return locked
    locked.status = status
    if status in (SupportTicket.STATUS_RESOLVED, SupportTicket.STATUS_CLOSED):
        if locked.resolved_at is None:
            locked.resolved_at = timezone.now()
        if locked.resolved_at > locked.resolution_due_at:
            locked.sla_resolution_breached = True
    locked.save()
    record_audit_event(
        action="ticket_status",
        model_name="support.SupportTicket",
        object_id=str(locked.id),
        actor=actor,
        old_values={"status": old_status},
        new_values={"status": status},
    )
    return locked


@transaction.atomic
def flag_sla_breaches() -> dict[str, int]:
    """Flag tickets whose first-response or resolution deadline has passed, and tell support.

    Each ticket is reported once per deadline. Without a support agent, the admins are told.
    """
    now = timezone.now()
    active = SupportTicket.objects.select_for_update().filter(
        status__in=[
            SupportTicket.STATUS_OPEN,
            SupportTicket.STATUS_IN_PROGRESS,
            SupportTicket.STATUS_WAITING_CUSTOMER,
        ]
    )
    no_answer = list(
        active.filter(
            first_responded_at__isnull=True,
            first_response_due_at__lt=now,
            sla_first_response_breached=False,
        ).order_by("first_response_due_at")
    )
    not_solved = list(
        active.filter(
            resolved_at__isnull=True,
            resolution_due_at__lt=now,
            sla_resolution_breached=False,
        ).order_by("resolution_due_at")
    )
    SupportTicket.objects.filter(pk__in=[t.pk for t in no_answer]).update(
        sla_first_response_breached=True
    )
    SupportTicket.objects.filter(pk__in=[t.pk for t in not_solved]).update(
        sla_resolution_breached=True
    )

    lines = [f"- {t.ticket_number} ({t.priority}): no first answer yet" for t in no_answer]
    lines += [f"- {t.ticket_number} ({t.priority}): not solved in time" for t in not_solved]
    if lines:
        recipients = get_role_emails(ROLE_SUPPORT_AGENT) or get_role_emails(ROLE_ADMIN)
        if not recipients:
            logger.error("support_deadline_missed and no support agent or admin to tell")
        queue_email(
            recipients=recipients,
            subject="AVN Nexora: support tickets past their deadline",
            body="These tickets passed their deadline:\n\n"
            + "\n".join(lines)
            + "\n\nOpen them in Django admin, Support tickets.",
        )
    return {"first_response_breached": len(no_answer), "resolution_breached": len(not_solved)}


SERVICE_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    ServiceRequest.STATUS_SUBMITTED: {
        ServiceRequest.STATUS_SCHEDULED,
        ServiceRequest.STATUS_QUOTED,
        ServiceRequest.STATUS_CANCELLED,
    },
    ServiceRequest.STATUS_SCHEDULED: {
        ServiceRequest.STATUS_QUOTED,
        ServiceRequest.STATUS_IN_PROGRESS,
        ServiceRequest.STATUS_CANCELLED,
    },
    ServiceRequest.STATUS_QUOTED: {
        ServiceRequest.STATUS_QUOTE_ACCEPTED,
        ServiceRequest.STATUS_CANCELLED,
    },
    ServiceRequest.STATUS_QUOTE_ACCEPTED: {
        ServiceRequest.STATUS_IN_PROGRESS,
        ServiceRequest.STATUS_CANCELLED,
    },
    ServiceRequest.STATUS_IN_PROGRESS: {
        ServiceRequest.STATUS_COMPLETED,
    },
    ServiceRequest.STATUS_COMPLETED: {
        ServiceRequest.STATUS_CLOSED,
    },
    ServiceRequest.STATUS_CLOSED: set(),
    ServiceRequest.STATUS_CANCELLED: set(),
}


@transaction.atomic
def create_service_request(
    *,
    customer: Any,
    service_type: str,
    printer_model: str,
    issue_description: str,
    serial_number: str = "",
    preferred_date: date | None = None,
) -> ServiceRequest:
    srv = ServiceRequest.objects.create(
        customer=customer,
        customer_email=getattr(customer, "email", ""),
        service_type=service_type,
        printer_model=printer_model.strip(),
        serial_number=serial_number.strip().upper(),
        issue_description=issue_description.strip(),
        preferred_date=preferred_date,
        status=ServiceRequest.STATUS_SUBMITTED,
    )
    ServiceRequestStatusHistory.objects.create(
        service_request=srv,
        from_status="",
        to_status=ServiceRequest.STATUS_SUBMITTED,
        actor=customer,
        note="Service request submitted",
    )
    record_audit_event(
        action="create_service_request",
        model_name="support.ServiceRequest",
        object_id=str(srv.id),
        actor=customer,
        new_values={"request_number": srv.request_number, "service_type": service_type},
    )
    return srv


def assert_service_request_access(*, srv: ServiceRequest, user: Any) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        raise PermissionError("Authentication required.")
    if has_permission(user, "accounts.manage_support"):
        return True
    if srv.customer_id == user.pk:
        return False
    raise PermissionError("You do not have permission to access this service request.")


@transaction.atomic
def transition_service_request(
    *,
    srv: ServiceRequest,
    to_status: str,
    actor: Any,
    note: str = "",
    scheduled_at: datetime | None = None,
    assigned_to_id: int | None = None,
    quoted_amount_inr: Decimal | None = None,
    quote_notes: str = "",
    is_paid: bool | None = None,
) -> ServiceRequest:
    is_agent = assert_service_request_access(srv=srv, user=actor)
    if not is_agent and to_status not in (
        ServiceRequest.STATUS_QUOTE_ACCEPTED,
        ServiceRequest.STATUS_CANCELLED,
    ):
        raise PermissionError("Only support agents can perform this service transition.")

    srv = ServiceRequest.objects.select_for_update().get(pk=srv.pk)
    from_status = srv.status
    if to_status != from_status:
        allowed = SERVICE_ALLOWED_TRANSITIONS.get(from_status, set())
        if to_status not in allowed:
            raise ValidationError(
                f"Illegal service request transition from '{from_status}' to '{to_status}'."
            )
        srv.status = to_status

    if scheduled_at is not None:
        srv.scheduled_at = scheduled_at
    if assigned_to_id is not None:
        srv.assigned_to_id = assigned_to_id
    if quoted_amount_inr is not None:
        srv.quoted_amount_inr = quoted_amount_inr
    if quote_notes:
        srv.quote_notes = quote_notes.strip()
    if is_paid is not None:
        srv.is_paid = is_paid

    srv.save()
    ServiceRequestStatusHistory.objects.create(
        service_request=srv,
        from_status=from_status,
        to_status=srv.status,
        actor=actor,
        note=note[:255],
    )
    record_audit_event(
        action="transition_service_request",
        model_name="support.ServiceRequest",
        object_id=str(srv.id),
        actor=actor,
        old_values={"status": from_status},
        new_values={"status": srv.status, "note": note},
    )
    return srv


def search_help_articles(
    *, query: str = "", category: str = "", faq_only: bool = False, limit: int | None = None
) -> list[HelpArticle]:
    qs = (
        HelpArticle.objects.filter(is_published=True)
        .select_related("topic")
        .order_by(F("topic__position").asc(nulls_last=True), "position", "title")
    )
    if category:
        qs = qs.filter(category=category)
    if faq_only:
        qs = qs.filter(is_faq=True)
    q = query.strip()
    if q:
        qs = qs.filter(
            Q(title__icontains=q)
            | Q(summary__icontains=q)
            | Q(body__icontains=q)
            | Q(topic__name__icontains=q)
        )
    if limit is not None:
        qs = qs[:limit]
    return list(qs)


def get_support_cockpit_report(*, actor: Any) -> dict[str, Any]:
    ticket_by_status = {
        row["status"]: row["count"]
        for row in SupportTicket.objects.values("status").annotate(count=Count("id"))
    }
    ticket_by_category = {
        row["category"]: row["count"]
        for row in SupportTicket.objects.values("category").annotate(count=Count("id"))
    }
    service_by_status = {
        row["status"]: row["count"]
        for row in ServiceRequest.objects.values("status").annotate(count=Count("id"))
    }
    report = {
        "tickets_total": SupportTicket.objects.count(),
        "tickets_by_status": ticket_by_status,
        "tickets_by_category": ticket_by_category,
        "sla_first_response_breached": SupportTicket.objects.filter(
            sla_first_response_breached=True
        ).count(),
        "sla_resolution_breached": SupportTicket.objects.filter(
            sla_resolution_breached=True
        ).count(),
        "service_requests_total": ServiceRequest.objects.count(),
        "service_requests_by_status": service_by_status,
        "help_articles_published": HelpArticle.objects.filter(is_published=True).count(),
    }
    record_audit_event(  # transaction-ok: the only write
        action="view_support_report",
        model_name="support.SupportTicket",
        object_id="report",
        actor=actor,
        new_values={"tickets_total": report["tickets_total"]},
    )
    return report

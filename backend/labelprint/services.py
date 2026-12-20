"""Rules for agents, printers and the signed print queue.

Other apps are used only through their services (``labels.services``).
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from audit.services import record_audit_event
from labelprint import security
from labelprint.models import AgentNonce, LabelPrinter, PrintAgent, PrintTask
from labels import services as label_services
from labels import zpl as zpl_rules

ENROLMENT_MINUTES = 15
MAX_TASKS_PER_POLL = 5
MAX_ERROR_LENGTH = 255
# A task still "sent" after this long probably lost its agent: the admin screen flags it.
STUCK_AFTER = timedelta(minutes=5)
# Monitoring: an agent polls every few seconds, so 5 minutes without a call means it is not running
# (the staff screen already says "Not responding" after one minute). An order still queued after
# 5 minutes is one no agent picked up.
SILENT_AFTER = timedelta(minutes=5)
WAITING_AFTER = timedelta(minutes=5)


class PrintQueueError(ValueError):
    """A rule was broken. The message is safe to show to staff."""


def _user(actor: Any) -> Any:
    return actor if getattr(actor, "is_authenticated", False) else None


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.replace("-", "").upper().encode()).hexdigest()


def _new_code() -> str:
    raw = "".join(secrets.choice(security.CODE_ALPHABET) for _ in range(12))
    return "-".join(raw[i : i + 4] for i in range(0, 12, 4))


def task_ttl() -> timedelta:
    return timedelta(seconds=int(getattr(settings, "LABEL_TASK_TTL_SECONDS", 600)))


# --------------------------------------------------------------------------- agents


@transaction.atomic
def create_agent(*, name: str, actor: Any = None) -> tuple[PrintAgent, str]:
    """A new agent waiting for enrolment. The code is shown once and only its hash is kept."""
    code = _new_code()
    agent = PrintAgent.objects.create(
        name=name.strip(),
        enrolment_code_hash=_hash_code(code),
        enrolment_expires_at=timezone.now() + timedelta(minutes=ENROLMENT_MINUTES),
        created_by=_user(actor),
    )
    record_audit_event(
        action="print_agent_created",
        model_name="labelprint.PrintAgent",
        object_id=str(agent.pk),
        actor=actor,
        new_values={"name": agent.name},
    )
    return agent, code


@transaction.atomic
def enrol_agent(*, code: str, public_key: str, version: str = "") -> PrintAgent:
    """Turn a valid one-time code into an active agent with the PC's own public key."""
    if not security.public_key_is_valid(public_key):
        raise PrintQueueError("The public key must be a 32-byte Ed25519 key in base64.")
    agent = (
        PrintAgent.objects.select_for_update()
        .filter(
            enrolment_code_hash=_hash_code(code),
            status=PrintAgent.STATUS_PENDING,
            enrolment_expires_at__gt=timezone.now(),
        )
        .first()
    )
    if agent is None:
        raise PrintQueueError("That enrolment code is not valid, or it has expired or been used.")
    agent.public_key = public_key
    agent.status = PrintAgent.STATUS_ACTIVE
    agent.enrolment_code_hash = ""  # single use
    agent.enrolment_expires_at = None
    agent.agent_version = version[:40]
    agent.last_seen_at = timezone.now()
    agent.save()
    record_audit_event(
        action="print_agent_enrolled",
        model_name="labelprint.PrintAgent",
        object_id=str(agent.pk),
        actor=None,
        new_values={"name": agent.name},
    )
    return agent


@transaction.atomic
def revoke_agent(*, agent: PrintAgent, actor: Any = None) -> PrintAgent:
    """Stop delivering work at once. Queued orders for its printers are cancelled."""
    agent = PrintAgent.objects.select_for_update().get(pk=agent.pk)
    agent.status = PrintAgent.STATUS_REVOKED
    agent.enrolment_code_hash = ""
    agent.revoked_at = timezone.now()
    agent.save()
    PrintTask.objects.filter(printer__agent=agent, status=PrintTask.QUEUED).update(
        status=PrintTask.CANCELLED, finished_at=timezone.now(), error="Agent revoked."
    )
    record_audit_event(
        action="print_agent_revoked",
        model_name="labelprint.PrintAgent",
        object_id=str(agent.pk),
        actor=actor,
        new_values={"name": agent.name},
    )
    return agent


# --------------------------------------------------------------------------- printers


@transaction.atomic
def create_printer(
    *,
    code: str,
    name: str,
    windows_queue: str,
    dpi: int,
    media_width_mm: Decimal,
    agent: PrintAgent | None = None,
    actor: Any = None,
) -> LabelPrinter:
    if LabelPrinter.objects.filter(code=code).exists():
        raise PrintQueueError(f"A printer with code {code!r} already exists.")
    if agent is not None and agent.status == PrintAgent.STATUS_REVOKED:
        raise PrintQueueError("That agent has been revoked.")
    try:
        with transaction.atomic():
            printer = LabelPrinter.objects.create(
                code=code,
                name=name,
                windows_queue=windows_queue.strip(),
                dpi=dpi,
                media_width_mm=media_width_mm,
                agent=agent,
            )
    except IntegrityError as exc:
        raise PrintQueueError("Check the printer details (width must be above 0).") from exc
    record_audit_event(
        action="label_printer_created",
        model_name="labelprint.LabelPrinter",
        object_id=str(printer.pk),
        actor=actor,
        new_values={"code": code, "dpi": dpi},
    )
    return printer


@transaction.atomic
def update_printer(
    *, printer: LabelPrinter, changes: dict[str, Any], actor: Any = None
) -> LabelPrinter:
    allowed = {"name", "windows_queue", "dpi", "media_width_mm", "agent", "is_active"}
    unknown = set(changes) - allowed
    if unknown:
        raise PrintQueueError(f"Cannot change: {', '.join(sorted(unknown))}.")
    agent = changes.get("agent")
    if agent is not None and agent.status == PrintAgent.STATUS_REVOKED:
        raise PrintQueueError("That agent has been revoked.")
    if "windows_queue" in changes:
        changes["windows_queue"] = str(changes["windows_queue"]).strip()
    for key, value in changes.items():
        setattr(printer, key, value)
    try:
        with transaction.atomic():
            printer.save()
    except IntegrityError as exc:
        raise PrintQueueError("Check the printer details (width must be above 0).") from exc
    record_audit_event(
        action="label_printer_updated",
        model_name="labelprint.LabelPrinter",
        object_id=str(printer.pk),
        actor=actor,
        new_values={k: str(getattr(v, "pk", v)) for k, v in changes.items()},
    )
    return printer


# --------------------------------------------------------------------------- retention

PURGE_BATCH = 200


def purge_old_print_data(*, script_days: int | None = None) -> dict[str, int]:
    """Delete agent nonces older than ``security.NONCE_KEEP`` and clear the ZPL of print orders
    that finished more than ``script_days`` days ago (default ``LABEL_SCRIPT_RETENTION_DAYS``).

    The hash, signature, state, error and times of an order stay, and so does the print history
    in ``labels``. A nonce older than the request window can never be replayed anyway.
    """
    days = settings.LABEL_SCRIPT_RETENTION_DAYS if script_days is None else script_days
    if days < 1:
        raise PrintQueueError("Keep scripts for at least one day.")
    now = timezone.now()
    with transaction.atomic():
        nonces, _ = AgentNonce.objects.filter(created_at__lt=now - security.NONCE_KEEP).delete()
    old = PrintTask.objects.filter(
        status__in=PrintTask.FINISHED, finished_at__lt=now - timedelta(days=days)
    ).exclude(zpl="")
    cleared = 0
    while True:
        batch = list(old.values_list("pk", flat=True)[:PURGE_BATCH])
        if not batch:
            break
        with transaction.atomic():
            for task in PrintTask.objects.filter(pk__in=batch).only(
                "pk", "zpl_sha256", "signature", "status"
            ):
                task.zpl = ""
                task.save(update_fields=["zpl"])
                cleared += 1
            record_audit_event(
                action="label_print_scripts_cleared",
                model_name="labelprint.PrintTask",
                object_id=f"{min(batch)}-{max(batch)}",
                actor=None,
                new_values={"task_ids": batch, "older_than_days": days},
            )
    return {"nonces_deleted": nonces, "scripts_cleared": cleared}


# --------------------------------------------------------------------------- queue


@transaction.atomic
def queue_task(
    *, label_job_id: int, printer: LabelPrinter, actor: Any = None, reason: str = ""
) -> PrintTask:
    """Render the job as ZPL for this printer, sign it and put it in the queue.

    A job printed before needs a ``reason`` (the labels reprint rule). If anything fails the whole
    step is undone, so a refused order leaves no print history behind.
    """
    if not printer.is_active:
        raise PrintQueueError("That printer is switched off.")
    if printer.agent is None or printer.agent.status != PrintAgent.STATUS_ACTIVE:
        raise PrintQueueError("That printer has no active print agent.")
    facts = label_services.job_facts(label_job_id)
    if facts is None:
        raise PrintQueueError("That label job does not exist.")
    if facts["is_sheet"]:
        raise PrintQueueError("A4 sheet templates are printed as PDF, not on a thermal printer.")
    if facts["width_mm"] > printer.media_width_mm + Decimal("0.01"):
        raise PrintQueueError(
            f"The label is {facts['width_mm']} mm wide but this printer's media is "
            f"{printer.media_width_mm} mm."
        )
    if PrintTask.objects.filter(
        label_job_id=label_job_id,
        printer=printer,
        status__in=[PrintTask.QUEUED, PrintTask.SENT],
    ).exists():
        raise PrintQueueError("This job is already waiting to print on that printer.")
    try:
        security.signing_key()
    except security.SigningNotConfiguredError as exc:
        raise PrintQueueError(str(exc)) from exc
    try:
        out = label_services.print_job_by_id(
            job_id=label_job_id, actor=actor, output="zpl", dpi=printer.dpi, reason=reason
        )
    except label_services.AlreadyPrintedError as exc:  # pragma: no cover (handled by reason rule)
        raise PrintQueueError(str(exc)) from exc
    except label_services.LabelError as exc:
        raise PrintQueueError(str(exc)) from exc
    zpl = out.content.decode("ascii")
    problems = zpl_rules.find_disallowed(zpl)
    if problems:  # defence in depth: our generator never makes these
        raise PrintQueueError(f"Refused: the script contains {', '.join(problems)}.")
    task = PrintTask.objects.create(
        label_job_id=label_job_id,
        printer=printer,
        dpi=printer.dpi,
        zpl=zpl,
        zpl_sha256=security.sha256_hex(zpl),
        expires_at=timezone.now() + task_ttl(),
        created_by=_user(actor),
    )
    task.signature = security.task_signature_for(task)
    task.save()
    record_audit_event(
        action="print_task_queued",
        model_name="labelprint.PrintTask",
        object_id=str(task.pk),
        actor=actor,
        new_values={"job": facts["job_number"], "printer": printer.code, "labels": out.label_count},
    )
    return task


@transaction.atomic
def cancel_task(*, task: PrintTask, actor: Any = None) -> PrintTask:
    task = PrintTask.objects.select_for_update().get(pk=task.pk)
    if task.status != PrintTask.QUEUED:
        raise PrintQueueError("Only a waiting order can be cancelled.")
    task.status, task.finished_at = PrintTask.CANCELLED, timezone.now()
    task.save()
    record_audit_event(
        action="print_task_cancelled",
        model_name="labelprint.PrintTask",
        object_id=str(task.pk),
        actor=actor,
        new_values={"printer": task.printer.code},
    )
    return task


def health_metrics() -> dict[str, int]:
    """Figures for /metrics (common/metrics.py) and the alerts that watch them.

    ``signing_problem`` is 1 only while ``label_management`` is on and print orders cannot be
    signed: the same condition as the start-up warning avn.W007.
    """
    from common.services import is_enabled
    from labelprint.checks import signing_problem

    now = timezone.now()
    enabled = is_enabled("label_management")
    return {
        "agents_silent": PrintAgent.objects.filter(status=PrintAgent.STATUS_ACTIVE)
        .exclude(last_seen_at__gte=now - SILENT_AFTER)
        .count(),
        "tasks_waiting": PrintTask.objects.filter(
            status=PrintTask.QUEUED, created_at__lt=now - WAITING_AFTER, expires_at__gt=now
        ).count(),
        "tasks_stuck": stuck_tasks().count(),
        "tasks_failed": PrintTask.objects.filter(status=PrintTask.FAILED).count(),
        "signing_problem": int(enabled and bool(signing_problem())),
    }


def stuck_tasks() -> Any:
    """Orders handed to an agent that never reported back (see the threat model, control 9)."""
    return PrintTask.objects.filter(status=PrintTask.SENT, sent_at__lt=timezone.now() - STUCK_AFTER)


# --------------------------------------------------------------------------- agent side


@transaction.atomic
def poll_tasks(*, agent: PrintAgent) -> list[PrintTask]:
    """Hand the agent its waiting orders, once each.

    An order moves to ``sent`` in the same step, so a second poll (or a crash and restart) never
    delivers it again. Whether it printed is known only from the agent's report.
    """
    now = timezone.now()
    PrintTask.objects.filter(
        printer__agent=agent, status=PrintTask.QUEUED, expires_at__lte=now
    ).update(status=PrintTask.EXPIRED, finished_at=now, error="Expired before delivery.")
    tasks = list(
        PrintTask.objects.select_for_update(skip_locked=True)
        .filter(
            printer__agent=agent,
            printer__is_active=True,
            status=PrintTask.QUEUED,
            expires_at__gt=now,
        )
        .order_by("id")[:MAX_TASKS_PER_POLL]
    )
    for task in tasks:
        task.status, task.sent_at = PrintTask.SENT, now
        task.save()
    return tasks


@transaction.atomic
def report_result(*, agent: PrintAgent, task_id: int, outcome: str, error: str = "") -> PrintTask:
    """The agent says whether an order printed. Repeating the same report is harmless."""
    if outcome not in (PrintTask.PRINTED, PrintTask.FAILED):
        raise PrintQueueError("Outcome must be printed or failed.")
    task = PrintTask.objects.select_for_update().filter(pk=task_id, printer__agent=agent).first()
    if task is None:
        raise PrintQueueError("Unknown print order.")
    if task.status == outcome:
        return task
    if task.status != PrintTask.SENT:
        raise PrintQueueError(f"This order is {task.status} and cannot be reported {outcome}.")
    task.status, task.finished_at = outcome, timezone.now()
    task.error = error[:MAX_ERROR_LENGTH] if outcome == PrintTask.FAILED else ""
    task.save()
    record_audit_event(
        action=f"print_task_{outcome}",
        model_name="labelprint.PrintTask",
        object_id=str(task.pk),
        actor=None,
        new_values={"printer": task.printer.code, "error": task.error},
    )
    return task

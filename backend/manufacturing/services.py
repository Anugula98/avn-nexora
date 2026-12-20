from __future__ import annotations

import logging
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Exists, F, OuterRef, Q
from django.utils import timezone

from accounts.rbac import ROLE_MANUFACTURING_OPERATOR, ROLE_SUPER_ADMIN
from audit.services import record_audit_event
from events.models import EventType
from events.services import emit
from inventory.services import consume_spool_from_inventory
from manufacturing.connectors import PrinterConnector, get_printer_connector
from manufacturing.models import (
    JobCostRecord,
    MaintenanceLog,
    PackingChecklist,
    Printer,
    PrintJob,
    PrintJobEvent,
    QualityInspection,
    Spool,
)
from orders.models import Order
from orders.services import transition as transition_order
from pricing.services import get_actual_cost_rates
from printing.services import (
    ModelFileStateError,
    ModelFileValidationError,
    get_approved_personalised_order_context,
    save_failure_photo_asset,
)
from quotations.services import get_paid_quote_job_context, get_quote_financial_summary

logger = logging.getLogger(__name__)

#: Started or made: if the order is cancelled, staff decide what happens to these.
JOB_NEEDS_DECISION = (
    PrintJob.STATUS_PRINTING,
    PrintJob.STATUS_PAUSED,
    PrintJob.STATUS_COMPLETED,
    PrintJob.STATUS_QC_PASSED,
    PrintJob.STATUS_PACKED,
)


@transaction.atomic
def create_printer(*, actor: Any, data: dict[str, Any]) -> Printer:
    printer = Printer.objects.create(**data)
    record_audit_event(
        action="create",
        model_name="manufacturing.Printer",
        object_id=str(printer.id),
        actor=actor,
        new_values={"name": printer.name, "status": printer.status},
    )
    return printer


@transaction.atomic
def update_printer(*, printer: Printer, actor: Any, data: dict[str, Any]) -> Printer:
    old_values = {
        "name": printer.name,
        "status": printer.status,
        "build_volume_x_mm": printer.build_volume_x_mm,
        "build_volume_y_mm": printer.build_volume_y_mm,
        "build_volume_z_mm": printer.build_volume_z_mm,
    }
    for key, val in data.items():
        setattr(printer, key, val)
    printer.save()
    new_values = {
        "name": printer.name,
        "status": printer.status,
        "build_volume_x_mm": printer.build_volume_x_mm,
        "build_volume_y_mm": printer.build_volume_y_mm,
        "build_volume_z_mm": printer.build_volume_z_mm,
    }
    record_audit_event(
        action="update",
        model_name="manufacturing.Printer",
        object_id=str(printer.id),
        actor=actor,
        old_values=old_values,
        new_values=new_values,
    )
    return printer


@transaction.atomic
def log_printer_maintenance(
    *,
    printer: Printer,
    actor: Any,
    maintenance_type: str,
    notes: str = "",
    next_due_at: Any = None,
) -> MaintenanceLog:
    now = timezone.now()
    resolved_next = next_due_at or (now + timedelta(days=printer.maintenance_interval_days))
    log = MaintenanceLog.objects.create(
        printer=printer,
        performed_by=actor if getattr(actor, "is_authenticated", False) else None,
        maintenance_type=maintenance_type.strip(),
        notes=notes.strip(),
        performed_at=now,
        next_due_at=resolved_next,
    )
    printer.next_maintenance_due_at = resolved_next
    printer.last_reminder_sent_at = None
    printer.save(update_fields=["next_maintenance_due_at", "last_reminder_sent_at", "updated_at"])
    record_audit_event(
        action="maintenance",
        model_name="manufacturing.Printer",
        object_id=str(printer.id),
        actor=actor,
        new_values={"maintenance_type": log.maintenance_type, "next_due_at": str(resolved_next)},
    )
    return log


@transaction.atomic
def create_spool(*, actor: Any, data: dict[str, Any]) -> Spool:
    payload = dict(data)
    if "remaining_weight_g" not in payload:
        payload["remaining_weight_g"] = payload["starting_weight_g"]

    variant_id = payload.get("inventory_variant_id")
    warehouse_id = payload.get("inventory_warehouse_id")
    movement_id = None
    if variant_id and warehouse_id:
        movement_id = consume_spool_from_inventory(
            variant_id=int(variant_id),
            warehouse_id=int(warehouse_id),
            reason=f"Issued spool {payload['spool_code']} to manufacturing",
            actor=actor,
        )
        payload["inventory_movement_id"] = movement_id

    spool = Spool.objects.create(**payload)
    record_audit_event(
        action="create",
        model_name="manufacturing.Spool",
        object_id=str(spool.id),
        actor=actor,
        new_values={
            "spool_code": spool.spool_code,
            "material_code": spool.material_code,
            "inventory_movement_id": movement_id,
        },
    )
    return spool


def send_due_maintenance_reminders() -> int:
    """Send email reminders for active printers whose maintenance due date has arrived."""
    now = timezone.now()
    due_printers = Printer.objects.filter(
        is_active=True,
        next_maintenance_due_at__isnull=False,
        next_maintenance_due_at__lte=now,
    ).filter(last_reminder_sent_at__isnull=True)

    user_model = get_user_model()
    recipients = list(
        user_model.objects.filter(
            is_active=True,
            groups__name__in=[ROLE_MANUFACTURING_OPERATOR, ROLE_SUPER_ADMIN],
        )
        .values_list("email", flat=True)
        .distinct()
    )

    sent_count = 0
    for printer in due_printers:
        if recipients:
            try:
                send_mail(
                    subject=f"Maintenance Due: {printer.name}",
                    message=(
                        f"Scheduled maintenance is due for printer '{printer.name}' "
                        f"(model: {printer.model_name}, due: {printer.next_maintenance_due_at})."
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=recipients,
                    fail_silently=True,
                )
            except Exception:
                logger.warning(
                    "Failed sending maintenance reminder for %s", printer.name, exc_info=True
                )
        printer.last_reminder_sent_at = now
        printer.save(update_fields=["last_reminder_sent_at", "updated_at"])
        sent_count += 1
    return sent_count


def is_printer_compatible(
    *,
    printer: Printer,
    material_code: str,
    dimensions_mm: dict[str, Any] | None = None,
) -> tuple[bool, str]:
    """Check whether printer is active/online, supports material, and fits dimensions."""
    if not printer.is_active or printer.status in (
        Printer.STATUS_OFFLINE,
        Printer.STATUS_MAINTENANCE,
    ):
        return False, f"Printer '{printer.name}' is {printer.status} or inactive."

    supported = {str(m).strip().lower() for m in (printer.supported_materials or [])}
    if material_code.strip().lower() not in supported:
        return False, f"Printer '{printer.name}' does not support material '{material_code}'."

    if isinstance(dimensions_mm, dict) and {"x", "y", "z"}.issubset(dimensions_mm.keys()):
        if (
            printer.build_volume_x_mm <= 0
            or printer.build_volume_y_mm <= 0
            or printer.build_volume_z_mm <= 0
        ):
            return False, f"Printer '{printer.name}' has unconfigured build volume."
        x = float(dimensions_mm["x"])
        y = float(dimensions_mm["y"])
        z = float(dimensions_mm["z"])
        px = float(printer.build_volume_x_mm)
        py = float(printer.build_volume_y_mm)
        pz = float(printer.build_volume_z_mm)
        fits = (x <= px and y <= py and z <= pz) or (y <= px and x <= py and z <= pz)
        if not fits:
            return False, f"Part dimensions ({x}x{y}x{z} mm) exceed '{printer.name}' build volume."

    return True, ""


def suggest_compatible_printer(job: PrintJob) -> Printer | None:
    dims = (job.settings_snapshot or {}).get("scaled_dimensions_mm")
    candidates = Printer.objects.filter(is_active=True).order_by("name")
    fallback: Printer | None = None
    for printer in candidates:
        ok, _ = is_printer_compatible(
            printer=printer,
            material_code=job.material_code,
            dimensions_mm=dims,
        )
        if not ok:
            continue
        if printer.status == Printer.STATUS_AVAILABLE:
            return printer
        if fallback is None:
            fallback = printer
    return fallback


def get_production_queue() -> list[PrintJob]:
    return list(
        PrintJob.objects.select_related("assigned_printer", "assigned_operator")
        .filter(
            status__in=[
                PrintJob.STATUS_QUEUED,
                PrintJob.STATUS_ASSIGNED,
                PrintJob.STATUS_PRINTING,
                PrintJob.STATUS_PAUSED,
            ]
        )
        .order_by("priority", F("due_at").asc(nulls_last=True), "created_at")
    )


def get_operator_console_jobs() -> list[PrintJob]:
    """The production queue plus every job still waiting on an operator: QC for completed jobs,
    packing after QC, courier handoff for packed jobs and a reprint decision for failed ones."""
    from shipping.models import Shipment

    shipped = Shipment.objects.filter(order_id=OuterRef("order_id"))
    reprinted = PrintJob.objects.filter(parent_job_id=OuterRef("pk"))
    return list(
        PrintJob.objects.select_related("assigned_printer", "assigned_operator")
        .filter(
            Q(
                status__in=[
                    PrintJob.STATUS_QUEUED,
                    PrintJob.STATUS_ASSIGNED,
                    PrintJob.STATUS_PRINTING,
                    PrintJob.STATUS_PAUSED,
                    PrintJob.STATUS_COMPLETED,
                    PrintJob.STATUS_QC_PASSED,
                ]
            )
            | Q(status=PrintJob.STATUS_PACKED) & ~Exists(shipped)
            | Q(status=PrintJob.STATUS_FAILED) & ~Exists(reprinted)
        )
        .exclude(
            # Nothing left for an operator to do once the order is cancelled, except stop a print.
            order__status=Order.STATUS_CANCELLED,
            status__in=[
                PrintJob.STATUS_COMPLETED,
                PrintJob.STATUS_QC_PASSED,
                PrintJob.STATUS_PACKED,
                PrintJob.STATUS_FAILED,
            ],
        )
        .order_by("priority", F("due_at").asc(nulls_last=True), "created_at")
    )


@transaction.atomic
def create_print_job_for_paid_order(*, order_id: int, actor: Any = None) -> PrintJob | None:
    """Idempotently create a PrintJob when a custom-print quote order becomes paid."""
    ctx = get_paid_quote_job_context(order_id)
    if ctx is None:
        return None

    existing = PrintJob.objects.filter(quote_id=ctx["quote_id"]).first()
    if existing is not None:
        return existing

    due_days = 2 if ctx["priority"] <= 2 else 5
    try:
        with transaction.atomic():
            job = PrintJob.objects.create(
                source_type=PrintJob.SOURCE_QUOTE,
                order_id=order_id,
                quote_id=ctx["quote_id"],
                model_file_id=ctx["model_file_id"],
                material_code=ctx["material_code"],
                color_name=ctx["color_name"],
                settings_snapshot=ctx["settings_snapshot"],
                priority=ctx["priority"],
                due_at=timezone.now() + timedelta(days=due_days),
                estimated_grams=Decimal(ctx["estimated_grams"]),
                estimated_time_hours=Decimal(ctx["estimated_time_hours"]),
                status=PrintJob.STATUS_QUEUED,
            )
    except IntegrityError:
        return PrintJob.objects.get(quote_id=ctx["quote_id"])

    record_audit_event(
        action="create",
        model_name="manufacturing.PrintJob",
        object_id=str(job.id),
        actor=actor,
        new_values={"job_number": job.job_number, "quote_id": ctx["quote_id"]},
    )
    return job


@transaction.atomic
def create_print_job_for_personalised_order(
    *,
    personalised_order_id: str,
    material_code: str = "pla",
    color_name: str = "Standard",
    priority: int = 3,
    actor: Any = None,
) -> PrintJob:
    """Create a PrintJob for a 3F PersonalisedOrder only after customer design approval."""
    try:
        ctx = get_approved_personalised_order_context(personalised_order_id)
    except ModelFileStateError as exc:
        raise ValidationError(str(exc)) from exc

    existing = PrintJob.objects.filter(personalised_order_id=personalised_order_id).first()
    if existing is not None:
        return existing

    try:
        with transaction.atomic():
            job = PrintJob.objects.create(
                source_type=PrintJob.SOURCE_PERSONALISED,
                personalised_order_id=ctx["personalised_order_id"],
                material_code=material_code,
                color_name=color_name,
                settings_snapshot=ctx,
                priority=priority,
                due_at=timezone.now() + timedelta(days=5),
                status=PrintJob.STATUS_QUEUED,
            )
    except IntegrityError:
        return PrintJob.objects.get(personalised_order_id=personalised_order_id)

    record_audit_event(
        action="create",
        model_name="manufacturing.PrintJob",
        object_id=str(job.id),
        actor=actor,
        new_values={
            "job_number": job.job_number,
            "personalised_order_id": str(personalised_order_id),
        },
    )
    return job


@transaction.atomic
def assign_print_job(
    *,
    job: PrintJob,
    printer: Printer,
    operator_id: int | None = None,
    priority: int | None = None,
    due_at: Any = None,
    actor: Any = None,
) -> PrintJob:
    # Locked and re-read: saving the caller's copy could undo a cancellation made meanwhile.
    job = PrintJob.objects.select_for_update().get(pk=job.pk)
    _refuse_if_order_cancelled(job)
    dims = (job.settings_snapshot or {}).get("scaled_dimensions_mm")
    ok, reason = is_printer_compatible(
        printer=printer,
        material_code=job.material_code,
        dimensions_mm=dims,
    )
    if not ok:
        raise ValidationError(reason)

    old_printer = str(job.assigned_printer_id) if job.assigned_printer_id else ""
    job.assigned_printer = printer
    if operator_id is not None:
        job.assigned_operator_id = operator_id
    if priority is not None:
        job.priority = priority
    if due_at is not None:
        job.due_at = due_at
    if job.status == PrintJob.STATUS_QUEUED:
        job.status = PrintJob.STATUS_ASSIGNED
    job.save()

    record_audit_event(
        action="assign_job",
        model_name="manufacturing.PrintJob",
        object_id=str(job.id),
        actor=actor,
        old_values={"assigned_printer": old_printer},
        new_values={"assigned_printer": str(printer.id), "status": job.status},
    )
    return job


def _mfg_alert_recipients() -> list[str]:
    user_model = get_user_model()
    return list(
        user_model.objects.filter(
            is_active=True,
            groups__name__in=[ROLE_MANUFACTURING_OPERATOR, ROLE_SUPER_ADMIN],
        )
        .values_list("email", flat=True)
        .distinct()
    )


def _deduct_spool_weight(*, spool: Spool, grams_used: Decimal, job_number: str) -> bool:
    """Deduct actual/wasted grams from spool and send low-weight alert if threshold crossed."""
    locked = Spool.objects.select_for_update().get(pk=spool.pk)
    new_weight = max(
        Decimal("0.00"), locked.remaining_weight_g - grams_used.quantize(Decimal("0.01"))
    )
    locked.remaining_weight_g = new_weight
    locked.save(update_fields=["remaining_weight_g", "updated_at"])

    if new_weight <= locked.low_weight_threshold_g:
        recipients = _mfg_alert_recipients()
        if recipients:
            try:
                send_mail(
                    subject=f"Low Spool Weight Alert: {locked.spool_code}",
                    message=(
                        f"Spool '{locked.spool_code}' ({locked.material_code} {locked.color_name}) "
                        f"dropped to {new_weight}g after job {job_number} "
                        f"(threshold: {locked.low_weight_threshold_g}g)."
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=recipients,
                    fail_silently=True,
                )
            except Exception:
                logger.warning(
                    "Failed sending low spool alert for %s", locked.spool_code, exc_info=True
                )
        return True
    return False


def _record_job_event(
    *,
    job: PrintJob,
    from_status: str,
    to_status: str,
    action: str,
    actor: Any,
    notes: str = "",
) -> PrintJobEvent:
    return PrintJobEvent.objects.create(
        job=job,
        from_status=from_status,
        to_status=to_status,
        action=action,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        notes=notes[:500],
    )


def _order_cancelled(job: PrintJob) -> bool:
    return (
        job.order_id is not None
        and Order.objects.filter(pk=job.order_id, status=Order.STATUS_CANCELLED).exists()
    )


def _refuse_if_order_cancelled(job: PrintJob) -> None:
    if job.status == PrintJob.STATUS_CANCELLED or _order_cancelled(job):
        raise ValidationError("The order was cancelled: no more work on this print job.")


@transaction.atomic
def _cancel_job(job: PrintJob, *, actor: Any, notes: str) -> None:
    from_status = job.status
    job.status = PrintJob.STATUS_CANCELLED
    job.save(update_fields=["status", "updated_at"])
    _record_job_event(
        job=job,
        from_status=from_status,
        to_status=job.status,
        action="cancel",
        actor=actor,
        notes=notes,
    )
    record_audit_event(
        action="cancel_job",
        model_name="manufacturing.PrintJob",
        object_id=str(job.id),
        actor=actor,
        old_values={"status": from_status},
        new_values={"status": job.status},
    )


@transaction.atomic
def cancel_print_jobs_for_order(*, order_id: int, actor: Any = None) -> int:
    """Cancel a cancelled order's jobs that have not started printing. Returns how many.

    Jobs already printing or made are left alone, because filament has been used and the printer
    may be running: staff find them in Django admin (filter "order cancelled") and decide.
    """
    jobs = list(
        PrintJob.objects.select_for_update().filter(
            order_id=order_id, status__in=[PrintJob.STATUS_QUEUED, PrintJob.STATUS_ASSIGNED]
        )
    )
    for job in jobs:
        _cancel_job(job, actor=actor, notes="Order cancelled before printing started.")
    return len(jobs)


@transaction.atomic
def close_job_of_cancelled_order(*, job: PrintJob, actor: Any = None) -> PrintJob:
    """Staff decision: stop or write off a started job whose order was cancelled."""
    locked = PrintJob.objects.select_for_update().get(pk=job.pk)
    if not _order_cancelled(locked):
        raise ValidationError("Its order is not cancelled.")
    if locked.status not in JOB_NEEDS_DECISION:
        raise ValidationError(f"Nothing to stop: the job is already {locked.status}.")
    on_printer = locked.status in (PrintJob.STATUS_PRINTING, PrintJob.STATUS_PAUSED)
    _cancel_job(locked, actor=actor, notes="Closed by staff: order cancelled.")
    if on_printer and locked.assigned_printer_id:
        busy = PrintJob.objects.filter(
            assigned_printer_id=locked.assigned_printer_id, status=PrintJob.STATUS_PRINTING
        )
        if not busy.exists():
            Printer.objects.filter(
                pk=locked.assigned_printer_id, status=Printer.STATUS_PRINTING
            ).update(status=Printer.STATUS_AVAILABLE, updated_at=timezone.now())
    return locked


@transaction.atomic
def start_print_job(
    *,
    job: PrintJob,
    spool: Spool | None = None,
    started_at: Any = None,
    actor: Any = None,
    connector: PrinterConnector | None = None,
) -> PrintJob:
    locked = (
        PrintJob.objects.select_for_update(of=("self",))
        .select_related("assigned_printer")
        .get(pk=job.pk)
    )
    _refuse_if_order_cancelled(locked)
    if locked.assigned_printer is None:
        raise ValidationError("Assign a printer before starting the job.")
    if locked.status not in (PrintJob.STATUS_ASSIGNED, PrintJob.STATUS_PAUSED):
        raise ValidationError(f"Cannot start job in status '{locked.status}'.")

    from_status = locked.status
    start_ts = started_at or locked.started_at or timezone.now()
    if spool is not None:
        locked.assigned_spool = spool
    locked.started_at = start_ts
    locked.status = PrintJob.STATUS_PRINTING
    locked.save(update_fields=["assigned_spool", "started_at", "status", "updated_at"])

    locked.assigned_printer.status = Printer.STATUS_PRINTING
    locked.assigned_printer.save(update_fields=["status", "updated_at"])

    conn = connector or get_printer_connector()
    res = conn.start_job(
        printer_name=locked.assigned_printer.name,
        job_number=locked.job_number,
        started_at=start_ts,
    )
    _record_job_event(
        job=locked,
        from_status=from_status,
        to_status=locked.status,
        action="start",
        actor=actor,
        notes=res.message,
    )
    record_audit_event(
        action="start_job",
        model_name="manufacturing.PrintJob",
        object_id=str(locked.id),
        actor=actor,
        old_values={"status": from_status},
        new_values={"status": locked.status},
    )
    return locked


@transaction.atomic
def pause_print_job(
    *,
    job: PrintJob,
    notes: str = "",
    actor: Any = None,
    connector: PrinterConnector | None = None,
) -> PrintJob:
    locked = (
        PrintJob.objects.select_for_update(of=("self",))
        .select_related("assigned_printer")
        .get(pk=job.pk)
    )
    if locked.status != PrintJob.STATUS_PRINTING:
        raise ValidationError("Only a printing job can be paused.")

    from_status = locked.status
    locked.status = PrintJob.STATUS_PAUSED
    locked.save(update_fields=["status", "updated_at"])

    conn = connector or get_printer_connector()
    printer_name = locked.assigned_printer.name if locked.assigned_printer else "Unassigned"
    res = conn.pause_job(printer_name=printer_name, job_number=locked.job_number)
    _record_job_event(
        job=locked,
        from_status=from_status,
        to_status=locked.status,
        action="pause",
        actor=actor,
        notes=notes or res.message,
    )
    record_audit_event(
        action="pause_job",
        model_name="manufacturing.PrintJob",
        object_id=str(locked.id),
        actor=actor,
        old_values={"status": from_status},
        new_values={"status": locked.status},
    )
    return locked


@transaction.atomic
def complete_print_job(
    *,
    job: PrintJob,
    actual_grams: Decimal,
    actual_time_hours: Decimal,
    completed_at: Any = None,
    spool: Spool | None = None,
    actor: Any = None,
    connector: PrinterConnector | None = None,
) -> tuple[PrintJob, bool]:
    locked = (
        PrintJob.objects.select_for_update(of=("self",))
        .select_related("assigned_printer", "assigned_spool")
        .get(pk=job.pk)
    )
    if locked.status not in (PrintJob.STATUS_PRINTING, PrintJob.STATUS_PAUSED):
        raise ValidationError(f"Cannot complete job in status '{locked.status}'.")

    from_status = locked.status
    end_ts = completed_at or timezone.now()
    used_spool = spool or locked.assigned_spool
    if used_spool is not None:
        locked.assigned_spool = used_spool

    locked.actual_grams = actual_grams
    locked.actual_time_hours = actual_time_hours
    locked.completed_at = end_ts
    locked.status = PrintJob.STATUS_COMPLETED
    locked.save(
        update_fields=[
            "assigned_spool",
            "actual_grams",
            "actual_time_hours",
            "completed_at",
            "status",
            "updated_at",
        ]
    )

    if locked.assigned_printer is not None:
        locked.assigned_printer.status = Printer.STATUS_AVAILABLE
        locked.assigned_printer.save(update_fields=["status", "updated_at"])

    low_spool_alert = False
    if used_spool is not None and actual_grams > 0:
        low_spool_alert = _deduct_spool_weight(
            spool=used_spool,
            grams_used=actual_grams,
            job_number=locked.job_number,
        )

    conn = connector or get_printer_connector()
    printer_name = locked.assigned_printer.name if locked.assigned_printer else "Unassigned"
    res = conn.complete_job(
        printer_name=printer_name,
        job_number=locked.job_number,
        completed_at=end_ts,
        actual_grams=actual_grams,
    )
    _record_job_event(
        job=locked,
        from_status=from_status,
        to_status=locked.status,
        action="complete",
        actor=actor,
        notes=res.message,
    )
    record_audit_event(
        action="complete_job",
        model_name="manufacturing.PrintJob",
        object_id=str(locked.id),
        actor=actor,
        old_values={"status": from_status},
        new_values={
            "status": locked.status,
            "actual_grams": str(actual_grams),
            "low_spool_alert": low_spool_alert,
        },
    )
    emit(
        EventType.PRINT_JOB_COMPLETED,
        locked,
        {
            "job_number": locked.job_number,
            "order_id": locked.order_id,
            "actual_grams": actual_grams,
            "actual_time_hours": actual_time_hours,
        },
        actor=actor,
    )
    return locked, low_spool_alert


@transaction.atomic
def fail_print_job(
    *,
    job: PrintJob,
    failure_reason: str,
    wasted_grams: Decimal,
    failure_photo_name: str = "",
    failure_photo_bytes: bytes | None = None,
    spool: Spool | None = None,
    actor: Any = None,
    connector: PrinterConnector | None = None,
) -> tuple[PrintJob, bool]:
    locked = (
        PrintJob.objects.select_for_update(of=("self",))
        .select_related("assigned_printer", "assigned_spool")
        .get(pk=job.pk)
    )
    if locked.status not in (
        PrintJob.STATUS_ASSIGNED,
        PrintJob.STATUS_PRINTING,
        PrintJob.STATUS_PAUSED,
    ):
        raise ValidationError(f"Cannot mark job failed in status '{locked.status}'.")

    photo_key = ""
    if failure_photo_bytes is not None and failure_photo_name:
        try:
            photo_key = save_failure_photo_asset(
                job_id=str(locked.id),
                original_name=failure_photo_name,
                payload=failure_photo_bytes,
            )
        except ModelFileValidationError as exc:
            raise ValidationError(str(exc)) from exc

    from_status = locked.status
    used_spool = spool or locked.assigned_spool
    if used_spool is not None:
        locked.assigned_spool = used_spool
    locked.failure_reason = failure_reason.strip()[:500]
    locked.failure_photo_key = photo_key
    locked.wasted_grams = wasted_grams
    locked.completed_at = timezone.now()
    locked.status = PrintJob.STATUS_FAILED
    locked.save(
        update_fields=[
            "assigned_spool",
            "failure_reason",
            "failure_photo_key",
            "wasted_grams",
            "completed_at",
            "status",
            "updated_at",
        ]
    )

    if locked.assigned_printer is not None:
        locked.assigned_printer.status = Printer.STATUS_AVAILABLE
        locked.assigned_printer.save(update_fields=["status", "updated_at"])

    low_spool_alert = False
    if used_spool is not None and wasted_grams > 0:
        low_spool_alert = _deduct_spool_weight(
            spool=used_spool,
            grams_used=wasted_grams,
            job_number=locked.job_number,
        )

    conn = connector or get_printer_connector()
    printer_name = locked.assigned_printer.name if locked.assigned_printer else "Unassigned"
    res = conn.fail_job(
        printer_name=printer_name,
        job_number=locked.job_number,
        reason=locked.failure_reason,
        wasted_grams=wasted_grams,
    )
    _record_job_event(
        job=locked,
        from_status=from_status,
        to_status=locked.status,
        action="fail",
        actor=actor,
        notes=f"{locked.failure_reason} ({res.message})",
    )
    record_audit_event(
        action="fail_job",
        model_name="manufacturing.PrintJob",
        object_id=str(locked.id),
        actor=actor,
        old_values={"status": from_status},
        new_values={
            "status": locked.status,
            "failure_reason": locked.failure_reason,
            "wasted_grams": str(wasted_grams),
        },
    )
    return locked, low_spool_alert


@transaction.atomic
def reprint_failed_job(*, job: PrintJob, actor: Any = None) -> PrintJob:
    if job.status != PrintJob.STATUS_FAILED:
        raise ValidationError("Reprint can only be created from a failed job.")
    _refuse_if_order_cancelled(job)

    snapshot = dict(job.settings_snapshot or {})
    snapshot["reprint_of_job_number"] = job.job_number

    reprint = PrintJob.objects.create(
        source_type=job.source_type,
        order_id=job.order_id,
        model_file_id=job.model_file_id,
        material_code=job.material_code,
        color_name=job.color_name,
        settings_snapshot=snapshot,
        priority=job.priority,
        due_at=job.due_at,
        estimated_time_hours=job.estimated_time_hours,
        estimated_grams=job.estimated_grams,
        parent_job=job,
        status=PrintJob.STATUS_QUEUED,
    )
    _record_job_event(
        job=reprint,
        from_status="",
        to_status=reprint.status,
        action="reprint_created",
        actor=actor,
        notes=f"Reprint created from failed job {job.job_number}.",
    )
    record_audit_event(
        action="reprint_job",
        model_name="manufacturing.PrintJob",
        object_id=str(reprint.id),
        actor=actor,
        new_values={"parent_job_id": str(job.id), "job_number": reprint.job_number},
    )
    return reprint


CUSTOMER_STATUS_MAP: dict[str, str] = {
    PrintJob.STATUS_QUEUED: "Queued for Production",
    PrintJob.STATUS_ASSIGNED: "Scheduled on Printer",
    PrintJob.STATUS_PRINTING: "3D Printing in Progress",
    PrintJob.STATUS_PAUSED: "Production Paused",
    PrintJob.STATUS_COMPLETED: "Print Completed — Awaiting Quality Check",
    PrintJob.STATUS_FAILED: "Reprinting in Progress",
    PrintJob.STATUS_QC_PASSED: "Quality Check Passed",
    PrintJob.STATUS_PACKED: "Packed & Ready to Ship",
    PrintJob.STATUS_CANCELLED: "Cancelled",
}


def _notify_customer_job_milestone(job: PrintJob, label: str) -> None:
    if not job.order_id or _order_cancelled(job):
        return
    summary = get_quote_financial_summary(job.order_id)
    if not summary or not summary.get("customer_email"):
        return
    try:
        send_mail(
            subject=f"Production Update for {summary['quote_number']}: {label}",
            message=(
                f"Your custom print job {job.job_number} is now: {label}.\n"
                f"Order reference: #{job.order_id}"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[summary["customer_email"]],
            fail_silently=True,
        )
    except Exception:
        logger.warning(
            "Failed sending customer milestone email for %s", job.job_number, exc_info=True
        )


def assert_order_ready_to_ship(*, order_id: int) -> None:
    """Block shipping until every PrintJob of the order has passed QC/packing.

    Cancelled jobs, and failed ones that were printed again, no longer count. If nothing else is
    left, the order stays blocked: nothing was made for it.
    """
    jobs = PrintJob.objects.filter(order_id=order_id)
    if not jobs.exists():
        return
    reprinted = PrintJob.objects.filter(parent_job_id=OuterRef("pk"))
    needed = list(
        jobs.exclude(status=PrintJob.STATUS_CANCELLED)
        .exclude(Q(status=PrintJob.STATUS_FAILED) & Exists(reprinted))
        .values_list("job_number", "status")
    )
    if not needed:
        raise ValidationError("Order cannot ship: all its print jobs were cancelled.")
    passed = (PrintJob.STATUS_QC_PASSED, PrintJob.STATUS_PACKED)
    waiting = sorted(number for number, status in needed if status not in passed)
    if waiting:
        raise ValidationError(
            "Order cannot ship until every print job passes quality inspection. "
            f"Still open: {', '.join(waiting)}."
        )


def _record_job_cost(job: PrintJob) -> JobCostRecord:
    """Calculate and store actual material, machine, and labour cost for a PrintJob."""
    rates = get_actual_cost_rates(job.material_code)
    grams = job.actual_grams if job.actual_grams is not None else job.wasted_grams
    hours = job.actual_time_hours or Decimal("0.0000")

    mat_cost = (grams * rates["rate_per_gram_inr"]).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    mach_cost = (hours * rates["machine_rate_per_hour_inr"]).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    lab_cost = rates["labour_per_unit_inr"].quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total_cost = (mat_cost + mach_cost + lab_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    cost_rec, _ = JobCostRecord.objects.update_or_create(
        job=job,
        defaults={
            "material_cost_inr": mat_cost,
            "machine_cost_inr": mach_cost,
            "labour_cost_inr": lab_cost,
            "total_actual_cost_inr": total_cost,
        },
    )
    return cost_rec


@transaction.atomic
def inspect_print_job(
    *,
    job: PrintJob,
    passed: bool,
    checklist_results: dict[str, Any] | None = None,
    notes: str = "",
    photo_name: str = "",
    photo_bytes: bytes | None = None,
    actor: Any = None,
) -> tuple[QualityInspection, PrintJob | None]:
    """Record QC inspection pass/fail; passing computes cost, failing triggers rework."""
    locked = PrintJob.objects.select_for_update().get(pk=job.pk)
    if locked.status != PrintJob.STATUS_COMPLETED:
        raise ValidationError("Only a completed print job can undergo quality inspection.")

    photo_key = ""
    if photo_bytes is not None and photo_name:
        try:
            photo_key = save_failure_photo_asset(
                job_id=str(locked.id),
                original_name=photo_name,
                payload=photo_bytes,
            )
        except ModelFileValidationError as exc:
            raise ValidationError(str(exc)) from exc

    rework = not passed and not _order_cancelled(locked)
    inspection = QualityInspection.objects.create(
        job=locked,
        inspector=actor if getattr(actor, "is_authenticated", False) else None,
        checklist_results=checklist_results or {},
        passed=passed,
        notes=notes.strip(),
        photo_key=photo_key,
        rework_triggered=rework,
    )

    if passed:
        locked.status = PrintJob.STATUS_QC_PASSED
        locked.save(update_fields=["status", "updated_at"])
        _record_job_cost(locked)
        _record_job_event(
            job=locked,
            from_status=PrintJob.STATUS_COMPLETED,
            to_status=locked.status,
            action="qc_pass",
            actor=actor,
            notes=notes or "QC passed",
        )
        record_audit_event(
            action="qc_pass",
            model_name="manufacturing.PrintJob",
            object_id=str(locked.id),
            actor=actor,
            new_values={"status": locked.status},
        )
        _notify_customer_job_milestone(locked, CUSTOMER_STATUS_MAP[locked.status])
        return inspection, None

    locked.status = PrintJob.STATUS_FAILED
    locked.failure_reason = f"QC failed: {notes or 'Inspection rejected'}"[:500]
    locked.save(update_fields=["status", "failure_reason", "updated_at"])
    _record_job_cost(locked)
    _record_job_event(
        job=locked,
        from_status=PrintJob.STATUS_COMPLETED,
        to_status=locked.status,
        action="qc_fail",
        actor=actor,
        notes=notes or ("QC failed — rework triggered" if rework else "QC failed"),
    )
    if not rework:  # nobody is waiting for a replacement
        return inspection, None
    rework_job = reprint_failed_job(job=locked, actor=actor)
    return inspection, rework_job


@transaction.atomic
def pack_print_job(
    *,
    job: PrintJob,
    checklist_results: dict[str, Any] | None = None,
    package_weight_grams: int = 500,
    dimensions_cm: str = "20x20x20",
    notes: str = "",
    actor: Any = None,
) -> PackingChecklist:
    locked = PrintJob.objects.select_for_update().get(pk=job.pk)
    if locked.status != PrintJob.STATUS_QC_PASSED:
        raise ValidationError("Job must pass quality inspection before packing.")
    _refuse_if_order_cancelled(locked)

    packing, _ = PackingChecklist.objects.update_or_create(
        job=locked,
        defaults={
            "packed_by": actor if getattr(actor, "is_authenticated", False) else None,
            "checklist_results": checklist_results or {},
            "package_weight_grams": package_weight_grams,
            "dimensions_cm": dimensions_cm,
            "notes": notes.strip(),
        },
    )
    locked.status = PrintJob.STATUS_PACKED
    locked.save(update_fields=["status", "updated_at"])
    _record_job_event(
        job=locked,
        from_status=PrintJob.STATUS_QC_PASSED,
        to_status=locked.status,
        action="pack",
        actor=actor,
        notes=notes or "Packed for shipment",
    )
    if locked.order_id:
        order_obj = Order.objects.filter(pk=locked.order_id).first()
        if order_obj and order_obj.status == Order.STATUS_PAID:
            transition_order(
                order_obj.pk,
                Order.STATUS_PROCESSING,
                actor=actor,
                reason=f"Job {locked.job_number} packed",
            )
    _notify_customer_job_milestone(locked, CUSTOMER_STATUS_MAP[locked.status])
    return packing


def handoff_order_to_shipping(
    *,
    order_id: int,
    warehouse_id: int = 1,
    weight_grams: int = 500,
    dimensions_cm: str = "20x20x20",
    courier: str = "",
    actor: Any = None,
) -> dict[str, Any]:
    """Verify QC gate and create Phase 2 Shipment for a manufactured order."""
    from shipping.services import create_shipment_for_order

    assert_order_ready_to_ship(order_id=order_id)
    shipment = create_shipment_for_order(
        order_id=order_id,
        warehouse_id=warehouse_id,
        weight_grams=weight_grams,
        dimensions_cm=dimensions_cm,
        courier=courier,
        actor=actor,
    )
    return {
        "order_id": order_id,
        "shipment_id": shipment.pk,
        "awb_number": shipment.awb_number,
        "status": shipment.status,
    }


def compute_order_margin_report(order_id: int) -> dict[str, Any]:
    """Compute quoted vs actual manufacturing cost and margin for an order."""
    jobs = list(PrintJob.objects.filter(order_id=order_id))
    for j in jobs:
        if j.status in (
            PrintJob.STATUS_COMPLETED,
            PrintJob.STATUS_QC_PASSED,
            PrintJob.STATUS_PACKED,
            PrintJob.STATUS_FAILED,
        ):
            _record_job_cost(j)

    costs = list(JobCostRecord.objects.filter(job__order_id=order_id))
    material_total = sum((c.material_cost_inr for c in costs), Decimal("0.00"))
    machine_total = sum((c.machine_cost_inr for c in costs), Decimal("0.00"))
    labour_total = sum((c.labour_cost_inr for c in costs), Decimal("0.00"))
    actual_total = (material_total + machine_total + labour_total).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    summary = get_quote_financial_summary(order_id)
    quoted_subtotal = Decimal(summary["quoted_subtotal_inr"]) if summary else Decimal("0.00")
    margin_inr = (quoted_subtotal - actual_total).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    margin_pct = (
        ((margin_inr / quoted_subtotal) * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if quoted_subtotal > 0
        else Decimal("0.00")
    )
    return {
        "order_id": order_id,
        "quoted_subtotal_inr": str(quoted_subtotal),
        "actual_material_cost_inr": str(material_total),
        "actual_machine_cost_inr": str(machine_total),
        "actual_labour_cost_inr": str(labour_total),
        "total_actual_cost_inr": str(actual_total),
        "margin_inr": str(margin_inr),
        "margin_percent": str(margin_pct),
        "job_count": len(jobs),
    }


def get_manufacturing_dashboard_metrics() -> dict[str, Any]:
    """Return printer utilisation, queue length, failure rate, material usage, and OTD."""
    active_printers = Printer.objects.filter(is_active=True).exclude(status=Printer.STATUS_OFFLINE)
    total_printers = active_printers.count()
    printing_printers = active_printers.filter(status=Printer.STATUS_PRINTING).count()
    utilisation_pct = (
        round((printing_printers / total_printers) * 100.0, 2) if total_printers > 0 else 0.0
    )

    queue_length = PrintJob.objects.filter(
        status__in=[PrintJob.STATUS_QUEUED, PrintJob.STATUS_ASSIGNED]
    ).count()

    finished_jobs = list(
        PrintJob.objects.filter(
            status__in=[
                PrintJob.STATUS_COMPLETED,
                PrintJob.STATUS_QC_PASSED,
                PrintJob.STATUS_PACKED,
                PrintJob.STATUS_FAILED,
            ]
        )
    )
    failed_count = sum(1 for j in finished_jobs if j.status == PrintJob.STATUS_FAILED)
    failure_rate_pct = (
        round((failed_count / len(finished_jobs)) * 100.0, 2) if finished_jobs else 0.0
    )

    total_material_g = sum(
        (
            (j.actual_grams or Decimal("0")) + (j.wasted_grams or Decimal("0"))
            for j in PrintJob.objects.all()
        ),
        Decimal("0.0000"),
    )

    delivered_jobs = [
        j
        for j in finished_jobs
        if j.status != PrintJob.STATUS_FAILED
        and j.due_at is not None
        and j.completed_at is not None
    ]
    on_time_count = sum(
        1
        for j in delivered_jobs
        if j.completed_at is not None and j.due_at is not None and j.completed_at <= j.due_at
    )
    on_time_pct = (
        round((on_time_count / len(delivered_jobs)) * 100.0, 2) if delivered_jobs else 100.0
    )

    return {
        "printer_utilisation_percent": utilisation_pct,
        "active_printers": total_printers,
        "printing_printers": printing_printers,
        "queue_length": queue_length,
        "failure_rate_percent": failure_rate_pct,
        "total_material_used_grams": str(total_material_g.quantize(Decimal("0.01"))),
        "on_time_delivery_percent": on_time_pct,
    }


def get_customer_order_manufacturing_status(*, order_id: int, user: Any) -> dict[str, Any]:
    order = Order.objects.get(pk=order_id)
    if order.user_id != user.pk:
        raise PermissionError("You do not have permission to view this order's production status.")
    jobs = list(PrintJob.objects.filter(order_id=order_id).order_by("-created_at"))
    cancelled = order.status == Order.STATUS_CANCELLED
    return {
        "order_id": order_id,
        "jobs": [
            {
                "job_number": j.job_number,
                "status": j.status,
                "customer_status": CUSTOMER_STATUS_MAP.get(
                    PrintJob.STATUS_CANCELLED if cancelled else j.status, j.status
                ),
                "updated_at": j.updated_at.isoformat(),
            }
            for j in jobs
        ],
    }

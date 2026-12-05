from __future__ import annotations

from celery import shared_task

from manufacturing.services import send_due_maintenance_reminders


@shared_task
def check_printer_maintenance_reminders_task() -> int:
    """Scheduled task to send reminders for printers with due maintenance."""
    return send_due_maintenance_reminders()

"""Every periodic job the platform relies on is scheduled, and every schedule names a real task.

Before F4, CELERY_BEAT_SCHEDULE had 4 entries. Unpaid orders were never expired (their stock
and coupon redemptions stayed held), payments were never reconciled with the gateway (a lost
webhook left a charged customer with an unpaid order), shipments were never polled and stale
quotes never expired, although docs/DEPLOYMENT.md listed all of them.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from celery.schedules import crontab
from django.conf import settings

from config.celery import app

# task -> longest acceptable interval in seconds
REQUIRED = {
    "payments.tasks.expire_unpaid_orders_task": 5 * 60,
    "payments.tasks.reconcile_payments_task": 24 * 3600,
    "payments.tasks.catch_up_payments_task": 5 * 60,
    "notifications.tasks.send_unsent_emails_task": 5 * 60,
    "notifications.tasks.send_reminder_emails_task": 3600,
    "shipping.tasks.poll_shipment_tracking_task": 30 * 60,
    "quotations.tasks.expire_stale_quotes_task": 24 * 3600,
    "inventory.tasks.release_expired_reservations_task": 5 * 60,
    "printing.tasks.cleanup_abandoned_model_files": 3600,
    "inventory.tasks.reconcile_stock_task": 24 * 3600,
    "events.tasks.publish_events_task": 60,
    "support.tasks.check_support_sla_breaches": 15 * 60,
    "common.tasks.file_worker_alive_task": 5 * 60,
    "common.tasks.report_alive_task": 5 * 60,
    "editorial.tasks.publish_scheduled_pages_task": 5 * 60,
    "catalog.tasks.send_stock_alerts_task": 15 * 60,
    "editorial.tasks.check_social_links_task": 7 * 24 * 3600,
}


def _scheduled() -> dict[str, float]:
    entries: dict[str, dict[str, object]] = settings.CELERY_BEAT_SCHEDULE
    return {str(e["task"]): _longest_wait(e["schedule"]) for e in entries.values()}


def _longest_wait(schedule: object) -> float:
    if not isinstance(schedule, crontab):
        return float(str(schedule))
    assert len(schedule.hour) == len(schedule.minute) == 1, "one fixed time a day or a week"
    assert len(schedule.day_of_week) in (1, 7) and len(schedule.day_of_month) == 31
    return 24 * 3600 * (7 if len(schedule.day_of_week) == 1 else 1)


@pytest.mark.parametrize(("task", "max_interval"), REQUIRED.items())
def test_required_periodic_task_is_scheduled(task, max_interval):
    scheduled = _scheduled()
    assert task in scheduled, f"{task} is not in CELERY_BEAT_SCHEDULE"
    assert scheduled[task] <= max_interval


def test_every_scheduled_task_exists():
    app.loader.import_default_modules()
    unknown = sorted(t for t in _scheduled() if t not in app.tasks)
    assert not unknown, f"CELERY_BEAT_SCHEDULE names tasks that are not registered: {unknown}"


def test_a_deploy_does_not_postpone_the_daily_jobs():
    """Beat forgets its last runs with every deploy (2026-12-29), so a long interval never ends."""
    intervals = [e["schedule"] for e in settings.CELERY_BEAT_SCHEDULE.values()]
    assert max(s for s in intervals if not isinstance(s, crontab)) <= 3600

    schedule = settings.CELERY_BEAT_SCHEDULE["reconcile-payments"]["schedule"]
    restarted = datetime(2026, 12, 29, 22, 0, tzinfo=app.timezone)  # a deploy in the evening
    at_night = crontab(
        hour=schedule._orig_hour,
        minute=schedule._orig_minute,
        app=app,
        nowfun=lambda: restarted + timedelta(hours=7),
    )
    assert at_night.is_due(restarted).is_due

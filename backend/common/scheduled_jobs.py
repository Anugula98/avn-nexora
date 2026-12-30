"""The background jobs in plain words, and how far staff may change their times in Django admin.

The jobs and their normal times are in ``CELERY_BEAT_SCHEDULE``; ``common.models.ScheduledJob``
holds what staff changed, and ``common/beat.py`` follows it.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, NamedTuple

from celery.schedules import crontab
from django.conf import settings
from django.db import connection
from django.utils import timezone

HOUR = 60
DAY = 24 * HOUR
WEEK = 7 * DAY


class Job(NamedTuple):
    title: str
    purpose: str
    #: The longest wait between two runs, in minutes, that staff may choose.
    longest: int
    shortest: int = 1
    #: May staff switch it off?
    optional: bool = False
    #: The alert about a stopped worker depends on its time.
    fixed: bool = False


JOBS: dict[str, Job] = {
    "catch-up-payments": Job(
        "Finish paid orders", "Completes payments and invoices whose job was lost.", 30
    ),
    "reconcile-payments": Job(
        "Compare payments with Razorpay", "Finds payments the shop was not told about.", DAY
    ),
    "expire-unpaid-orders": Job(
        "Cancel unpaid orders", "Closes orders nobody paid and frees their stock.", 30
    ),
    "release-expired-stock-reservations": Job(
        "Free reserved stock", "Gives back stock held for carts that ran out of time.", 30
    ),
    "reconcile-stock-ledger": Job(
        "Check stock against its history", "Reports stock figures that do not add up.", DAY
    ),
    "send-unsent-emails": Job(
        "Send emails again", "Sends order emails that were lost or refused.", 30
    ),
    "send-reminder-emails": Job(
        "Reminder emails",
        "Reviews, forgotten carts, late deliveries and ending quotes. Sends by day only.",
        DAY,
        optional=True,
    ),
    "send-stock-alerts": Job(
        "Back in stock emails",
        "Tells visitors who asked that a product is back.",
        DAY,
        optional=True,
    ),
    "poll-shipment-tracking": Job(
        "Update deliveries", "Asks the courier where the parcels are.", 4 * HOUR, shortest=5
    ),
    "check-support-deadlines": Job(
        "Check support deadlines", "Marks tickets that wait too long for an answer.", DAY
    ),
    "expire-stale-quotes": Job("End old quotes", "Closes quotes past their last day.", DAY),
    "publish-domain-events": Job(
        "Pass on shop events", "Hands saved events to the parts that wait for them.", 15
    ),
    "publish-scheduled-pages": Job(
        "Publish planned pages", "Opens and closes pages on the date you gave them.", DAY
    ),
    "check-social-links": Job(
        "Check social media links",
        "Opens each active link and tells staff when its page is gone.",
        31 * DAY,
        shortest=DAY,
        optional=True,
    ),
    "check-printer-maintenance-reminders": Job(
        "Printer maintenance",
        "Reminds staff of printers that are due for care.",
        WEEK,
        optional=True,
    ),
    "check-soft-link-orphans": Job(
        "Check links between records", "Reports records that point to a deleted one.", WEEK
    ),
    "purge-old-shopping-data": Job(
        "Delete old carts", "Keeps the promise of the privacy page.", DAY
    ),
    "purge-processed-payment-events": Job(
        "Delete old payment messages", "Keeps the promise of the privacy page.", DAY
    ),
    "purge-old-return-photos": Job(
        "Delete old return photos", "Keeps the promise of the privacy page.", DAY
    ),
    "purge-old-ticket-files": Job(
        "Delete old support files", "Keeps the promise of the privacy page.", DAY
    ),
    "purge-old-tickets": Job(
        "Delete old support messages", "Keeps the promise of the privacy page.", DAY
    ),
    "forget-old-internet-addresses": Job(
        "Forget old internet addresses", "Keeps the promise of the privacy page.", DAY
    ),
    "purge-old-personalised-pictures": Job(
        "Delete old customer pictures", "Keeps the promise of the privacy page.", DAY
    ),
    "cleanup-abandoned-model-files": Job(
        "Delete unused 3D files", "Removes uploads that never became a request.", DAY
    ),
    "purge-label-print-data": Job(
        "Clean up label printing", "Removes used print data of finished labels.", WEEK
    ),
    "report-alive": Job("Sign of life", "Sentry sends an email when this stops.", 5, fixed=True),
    "file-worker-alive": Job(
        "Sign of life of the 3D file worker",
        "Sentry sends an email when this stops.",
        5,
        fixed=True,
    ),
}

type Schedule = float | crontab


def info(name: str) -> Job:
    return JOBS.get(name) or Job(name, "", DAY)


def normal_schedule(name: str) -> Schedule:
    """The time from the code."""
    found: Schedule = settings.CELERY_BEAT_SCHEDULE[name]["schedule"]
    return found


def parse_cron(text: str) -> crontab:
    """``minute hour day month weekday``. Raises ValueError with words for staff."""
    parts = text.split()
    if len(parts) != 5:
        raise ValueError("Write five parts: minute, hour, day, month and weekday.")
    try:
        cron = crontab(*parts[:2], day_of_month=parts[2], month_of_year=parts[3],
                       day_of_week=parts[4])  # fmt: skip
        longest_wait(cron)
    except Exception as exc:
        raise ValueError("This is not a time the scheduler understands.") from exc
    return cron


def longest_wait(schedule: Schedule) -> float:
    """The longest time between two runs, in minutes."""
    if not isinstance(schedule, crontab):
        return float(schedule) / 60
    start = datetime(2027, 1, 1)  # with the leap year after it
    days = [
        day
        for day in range(2 * 366)
        if (date := start + timedelta(days=day)).month in schedule.month_of_year
        and date.day in schedule.day_of_month
        and date.isoweekday() % 7 in schedule.day_of_week
    ]
    if len(days) < 2:
        raise ValueError("never runs")
    times = sorted(hour * 60 + minute for hour in schedule.hour for minute in schedule.minute)
    gaps = [later - earlier for earlier, later in zip(times, times[1:], strict=False)]
    night = times[0] + DAY - times[-1]
    between = max(later - earlier for earlier, later in zip(days, days[1:], strict=False))
    return max([*gaps, night + (between - 1) * DAY])


def shortest_wait(schedule: Schedule) -> float:
    """The shortest time between two runs, in minutes."""
    if not isinstance(schedule, crontab):
        return float(schedule) / 60
    times = sorted(hour * 60 + minute for hour in schedule.hour for minute in schedule.minute)
    return min(
        [b - a for a, b in zip(times, times[1:], strict=False)] + [times[0] + DAY - times[-1]]
    )


def in_words(schedule: Schedule) -> str:
    if isinstance(schedule, crontab):
        fields = (schedule._orig_day_of_month, schedule._orig_month_of_year,
                  schedule._orig_day_of_week)  # fmt: skip
        if fields == ("*", "*", "*") and len(schedule.hour) == len(schedule.minute) == 1:
            return f"Daily at {min(schedule.hour):02}:{min(schedule.minute):02}"
        return "Cron: " + " ".join(
            str(part) for part in (schedule._orig_minute, schedule._orig_hour, *fields)
        )
    minutes = round(float(schedule) / 60)
    if minutes == 1:
        return "Every minute"
    if minutes % HOUR == 0:
        return "Every hour" if minutes == HOUR else f"Every {minutes // HOUR} hours"
    return f"Every {minutes} minutes"


def next_run(schedule: Schedule, last: datetime) -> datetime:
    """When it runs next, after ``last``; a time that has passed means: at once."""
    if not isinstance(schedule, crontab):
        return last + timedelta(seconds=float(schedule))
    from config.celery import app

    schedule.app = app
    now: Any = timezone.now()
    moment = now + schedule.remaining_estimate(last.astimezone(app.timezone))
    half_a_minute = timedelta(seconds=30)  # the clock went on while it was worked out
    return (moment + half_a_minute).replace(second=0, microsecond=0)


def ensure_rows(**kwargs: Any) -> None:
    """After each migrate: one row per job of the code, none for a job that is gone."""
    from common.models import ScheduledJob

    if ScheduledJob._meta.db_table not in connection.introspection.table_names():
        return  # migrated back to before the table
    names = set(settings.CELERY_BEAT_SCHEDULE)
    known = set(ScheduledJob.objects.values_list("name", flat=True))
    ScheduledJob.objects.bulk_create(
        [ScheduledJob(name=name) for name in sorted(names - known)], ignore_conflicts=True
    )
    ScheduledJob.objects.filter(name__in=known - names).delete()

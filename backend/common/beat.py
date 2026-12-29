"""The scheduler (``celery beat``) with the times that staff set in Django admin.

``django-celery-beat`` does the same but refuses this Django version. This one starts from
``CELERY_BEAT_SCHEDULE`` and reads ``ScheduledJob`` every 30 seconds. Without the database it goes
on with the times it knows. It saves each run there, so a deploy at the time of a daily job only
delays that job.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from celery.beat import ScheduleEntry, Scheduler
from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from common.models import ScheduledJob

logger = logging.getLogger(__name__)
READ_EVERY_SECONDS = 30


class AdminScheduler(Scheduler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._read_at = 0.0
        self._applied: dict[str, Any] = {}
        super().__init__(*args, **kwargs)

    def setup_schedule(self) -> None:
        super().setup_schedule()
        self.read_admin_times()

    def tick(self, *args: Any, **kwargs: Any) -> float:
        if time.monotonic() - self._read_at >= READ_EVERY_SECONDS:
            self.read_admin_times()
        return min(super().tick(*args, **kwargs), READ_EVERY_SECONDS)

    def read_admin_times(self) -> None:
        self._read_at = time.monotonic()
        try:
            close_old_connections()
            rows = list(ScheduledJob.objects.filter(name__in=settings.CELERY_BEAT_SCHEDULE))
        except Exception:
            logger.warning("Cannot read the job times; going on with the known ones", exc_info=True)
            return
        for row in rows:
            if self._applied.get(row.name) != row.changed_at:
                self._apply(row)
                self._applied[row.name] = row.changed_at

    def _apply(self, row: ScheduledJob) -> None:
        known = self.schedule.pop(row.name, None)
        if not row.enabled:
            logger.info("%s is switched off in the admin", row.name)
            return
        # Not before the change: moving 4:00 to 10:00 in the afternoon must not start it at once.
        moments = [row.changed_at, row.last_started_at]
        if known is not None and known.total_run_count:
            moments.append(known.last_run_at)
        last = max(moment for moment in moments if moment)
        entry = {**settings.CELERY_BEAT_SCHEDULE[row.name], "schedule": row.schedule()}
        self.schedule[row.name] = self.Entry(
            **entry, name=row.name, app=self.app, last_run_at=last.astimezone(self.app.timezone)
        )

    def reserve(self, entry: ScheduleEntry) -> ScheduleEntry:
        new_entry = super().reserve(entry)
        try:
            close_old_connections()
            ScheduledJob.objects.filter(name=entry.name).update(last_started_at=timezone.now())
        except Exception:
            logger.warning("Cannot save the run of %s", entry.name, exc_info=True)
        return new_entry

"""An alert when a worker or the scheduler stops (PROD-009)."""

from __future__ import annotations

import logging
import time
from typing import Any

import pytest
from django.core.cache import cache
from django.core.management import call_command

from common import tasks


@pytest.fixture(autouse=True)
def _own_cache(settings: Any) -> None:
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "workers-alive",
        }
    }
    cache.clear()


def test_each_worker_gives_its_own_sign_of_life(settings: Any) -> None:
    routes = settings.CELERY_TASK_ROUTES
    assert routes["common.tasks.file_worker_alive_task"] == {"queue": "analysis"}
    assert "common.tasks.report_alive_task" not in routes  # the other worker


def test_a_silent_file_worker_is_reported_until_it_works_again(caplog: Any) -> None:
    assert tasks.report_alive_task() == "ok"  # the first run only starts the clock

    long_ago = time.time() - tasks.FILE_WORKER_SILENT_SECONDS - 60
    cache.set(tasks.FILE_WORKER_SEEN, long_ago, timeout=None)
    with caplog.at_level(logging.ERROR, logger="common.tasks"):
        assert tasks.report_alive_task() == "error"
    assert "analysis_worker" in caplog.text

    tasks.file_worker_alive_task()
    assert tasks.report_alive_task() == "ok"


def test_a_missing_backup_is_reported_once_a_day(caplog: Any) -> None:
    def reports() -> int:
        caplog.clear()
        with caplog.at_level(logging.ERROR, logger="common.tasks"):
            assert tasks.report_alive_task() == "ok"  # the workers are fine
        return caplog.text.count("No backup has succeeded")

    assert reports() == 0  # a server without the backup script
    call_command("note_backup")
    assert reports() == 0
    cache.set(tasks.BACKUP_DONE, time.time() - 11 * 3600, timeout=None)
    assert (reports(), reports()) == (1, 0)


@pytest.mark.parametrize(("silent_minutes", "status"), [(0, "ok"), (30, "error")])
def test_sentry_gets_the_sign_of_life(settings: Any, silent_minutes: int, status: str) -> None:
    import sentry_sdk

    from config.sentry import init_sentry

    sent: list[Any] = []

    class Transport(sentry_sdk.transport.Transport):
        def capture_envelope(self, envelope: Any) -> None:
            sent.extend(item.payload.json for item in envelope.items if item.payload.json)

    settings.SENTRY_DSN = "https://public@sentry.invalid/1"
    cache.set(tasks.FILE_WORKER_SEEN, time.time() - silent_minutes * 60, timeout=None)
    try:
        init_sentry(settings.SENTRY_DSN, transport=Transport)
        tasks.report_alive_task()
        sentry_sdk.flush()
    finally:
        sentry_sdk.get_client().close()
        sentry_sdk.get_global_scope().set_client(None)
    [sign] = [event for event in sent if event.get("monitor_slug")]
    assert (sign["monitor_slug"], sign["status"]) == ("workers", status)
    assert sign["monitor_config"]["schedule"] == {"type": "interval", "value": 5, "unit": "minute"}

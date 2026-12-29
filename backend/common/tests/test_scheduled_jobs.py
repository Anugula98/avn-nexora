"""Staff see the background jobs in Django admin and change their times (owner, 2026-12-29)."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from celery.schedules import crontab
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import DatabaseError
from django.urls import reverse
from django.utils import timezone

from common import scheduled_jobs
from common.beat import AdminScheduler
from common.models import ScheduledJob
from config.celery import _note_scheduled_job, app

pytestmark = pytest.mark.django_db
INDIA = app.timezone


@pytest.fixture(autouse=True)
def _keep_the_connection(monkeypatch: Any) -> None:
    """The scheduler renews its connection; here that would close the one the test runs on."""
    monkeypatch.setattr("common.beat.close_old_connections", lambda: None)


@pytest.fixture
def sent(monkeypatch: Any) -> list[str]:
    names: list[str] = []
    monkeypatch.setattr(
        AdminScheduler, "apply_entry", lambda self, entry, producer=None: names.append(entry.name)
    )
    monkeypatch.setattr(AdminScheduler, "producer", None)
    return names


def beat() -> AdminScheduler:
    return AdminScheduler(app=app)


def run_all_due(scheduler: AdminScheduler) -> None:
    while scheduler.tick() == 0:
        pass


def job(name: str) -> ScheduledJob:
    return ScheduledJob.objects.get(name=name)


def test_every_job_has_a_row_and_words_and_its_normal_time_is_allowed() -> None:
    names = set(settings.CELERY_BEAT_SCHEDULE)
    assert set(scheduled_jobs.JOBS) == names
    assert set(ScheduledJob.objects.values_list("name", flat=True)) == names
    for name, words in scheduled_jobs.JOBS.items():
        normal = scheduled_jobs.normal_schedule(name)
        assert scheduled_jobs.longest_wait(normal) <= words.longest, name
        assert scheduled_jobs.shortest_wait(normal) >= words.shortest, name


def test_the_rows_follow_the_code(settings: Any) -> None:
    job("send-stock-alerts").delete()
    ScheduledJob.objects.create(name="gone")
    scheduled_jobs.ensure_rows()
    assert ScheduledJob.objects.count() == len(settings.CELERY_BEAT_SCHEDULE)
    assert not ScheduledJob.objects.filter(name="gone").exists()


@pytest.mark.parametrize(
    ("name", "values", "field"),
    [
        ("catch-up-payments", {"enabled": False}, "enabled"),
        ("catch-up-payments", {"timing": "every", "every_minutes": 60}, "__all__"),
        ("catch-up-payments", {"timing": "cron", "cron": "*/5 9-18 * * *"}, "__all__"),
        ("reconcile-payments", {"timing": "cron", "cron": "0 4 * * 1-5"}, "__all__"),
        ("poll-shipment-tracking", {"timing": "every", "every_minutes": 1}, "__all__"),
        ("poll-shipment-tracking", {"timing": "every", "every_minutes": 0}, "every_minutes"),
        ("poll-shipment-tracking", {"timing": "every"}, "every_minutes"),
        ("reconcile-payments", {"timing": "daily"}, "daily_at"),
        ("reconcile-payments", {"timing": "cron", "cron": "nonsense"}, "cron"),
        ("reconcile-payments", {"timing": "cron", "cron": "0 25 * * *"}, "cron"),
        ("check-soft-link-orphans", {"timing": "cron", "cron": "0 4 31 2 *"}, "cron"),
    ],
)
def test_a_time_that_harms_the_shop_is_refused(name: str, values: Any, field: str) -> None:
    row = job(name)
    for key, value in values.items():
        setattr(row, key, value)
    with pytest.raises(ValidationError) as refused:
        row.full_clean()
    assert set(refused.value.message_dict) == {field}


@pytest.mark.parametrize(
    ("name", "values", "words"),
    [
        ("catch-up-payments", {"timing": "every", "every_minutes": 10}, "Every 10 minutes"),
        ("reconcile-payments", {"timing": "daily", "daily_at": time(5, 30)}, "Daily at 05:30"),
        (
            "check-soft-link-orphans",
            {"timing": "cron", "cron": "0 6 * * 1"},
            "Cron: 0 6 * * 1",
        ),
    ],
)
def test_the_scheduler_follows_the_admin(name: str, values: Any, words: str) -> None:
    scheduler = beat()
    row = job(name)
    for key, value in values.items():
        setattr(row, key, value)
    row.full_clean()
    row.save()
    scheduler.read_admin_times()
    entry = scheduler.schedule[name]
    assert entry.task == settings.CELERY_BEAT_SCHEDULE[name]["task"]
    assert scheduled_jobs.in_words(row.schedule()) == words
    chosen = row.schedule()
    if isinstance(chosen, crontab):
        assert entry.schedule == chosen
    else:
        assert entry.schedule.run_every == timedelta(seconds=chosen)

    row.timing = "normal"
    row.save()
    scheduler.read_admin_times()
    assert scheduler.schedule[name].schedule == beat().schedule[name].schedule


def test_a_job_that_is_switched_off_does_not_run_until_it_is_on_again(sent: list[str]) -> None:
    scheduler = beat()
    row = job("send-stock-alerts")
    ScheduledJob.objects.filter(pk=row.pk).update(
        last_started_at=timezone.now() - timedelta(days=2),
        changed_at=timezone.now() - timedelta(days=3),
        enabled=False,
    )
    scheduler.read_admin_times()
    run_all_due(scheduler)
    assert "send-stock-alerts" not in sent

    row.refresh_from_db()
    row.enabled = True
    row.save()
    scheduler.read_admin_times()
    run_all_due(scheduler)
    assert "send-stock-alerts" not in sent  # it waits its five minutes first
    assert "send-stock-alerts" in scheduler.schedule


def test_a_daily_job_missed_during_a_deploy_runs_once_afterwards(sent: list[str]) -> None:
    ScheduledJob.objects.update(changed_at=timezone.now() - timedelta(days=9))
    ScheduledJob.objects.update(last_started_at=timezone.now())
    yesterday = timezone.now() - timedelta(hours=25)
    ScheduledJob.objects.filter(name="reconcile-payments").update(last_started_at=yesterday)

    run_all_due(beat())
    assert sent == ["reconcile-payments"]
    started = job("reconcile-payments").last_started_at
    assert started is not None and timezone.now() - started < timedelta(minutes=1)
    run_all_due(beat())  # the next deploy
    assert sent == ["reconcile-payments"]


def test_moving_a_daily_job_to_an_earlier_hour_does_not_start_it_at_once(sent: list[str]) -> None:
    now = timezone.now().astimezone(INDIA)
    ScheduledJob.objects.update(last_started_at=now - timedelta(hours=20))
    row = job("reconcile-payments")
    row.timing, row.daily_at = "daily", (now - timedelta(hours=1)).time().replace(microsecond=0)
    row.save()
    run_all_due(beat())
    assert "reconcile-payments" not in sent
    following = row.next_run()
    assert following is not None
    assert timedelta(hours=22) < following - now < timedelta(hours=24)
    assert following.astimezone(INDIA).time() == row.daily_at.replace(second=0)


def test_without_the_database_the_known_times_stay(monkeypatch: Any, sent: list[str]) -> None:
    scheduler = beat()
    known = dict(scheduler.schedule)

    def down(*args: Any, **kwargs: Any) -> Any:
        raise DatabaseError("down")

    monkeypatch.setattr(ScheduledJob.objects, "filter", down)
    scheduler.read_admin_times()
    assert scheduler.schedule == known
    assert set(beat().schedule) >= set(settings.CELERY_BEAT_SCHEDULE)  # also a start without it
    entry = scheduler.schedule["publish-domain-events"]
    entry.last_run_at = datetime.now(INDIA) - timedelta(minutes=5)
    scheduler._heap = None
    run_all_due(scheduler)
    assert "publish-domain-events" in sent


def test_a_saved_time_that_is_no_longer_allowed_gives_the_normal_one() -> None:
    ScheduledJob.objects.filter(name="catch-up-payments").update(timing="every", every_minutes=900)
    assert job("catch-up-payments").schedule() == 300.0


def test_the_worker_notes_how_a_run_ended() -> None:
    task = SimpleNamespace(
        name="payments.tasks.reconcile_payments_task", request=SimpleNamespace(is_eager=False)
    )
    _note_scheduled_job(task=task, state="FAILURE")
    assert job("reconcile-payments").last_failed
    _note_scheduled_job(task=task, state="RETRY")
    assert job("reconcile-payments").last_failed
    _note_scheduled_job(task=task, state="SUCCESS")
    row = job("reconcile-payments")
    assert not row.last_failed and row.last_finished_at is not None


def test_staff_change_a_time_in_the_admin_but_not_the_sign_of_life(admin_client: Any) -> None:
    page = admin_client.get(reverse("admin:common_scheduledjob_changelist"))
    assert page.status_code == 200
    assert "Compare payments with Razorpay" in page.content.decode()
    assert "Daily at 04:00" in page.content.decode()

    found = admin_client.get(reverse("admin:common_scheduledjob_changelist"), {"q": "razorpay"})
    assert [str(row) for row in found.context["cl"].result_list] == [
        "Compare payments with Razorpay"
    ]

    row = job("reconcile-payments")
    url = reverse("admin:common_scheduledjob_change", args=[row.pk])
    form = {
        "enabled": "on",
        "timing": "daily",
        "daily_at": "05:30",
        "every_minutes": "",
        "cron": "",
    }
    assert admin_client.post(url, form).status_code == 302
    assert job("reconcile-payments").daily_at == time(5, 30)
    changed_at = job("reconcile-payments").changed_at
    admin_client.post(url, form)  # nothing changed: the wait must not start again
    assert job("reconcile-payments").changed_at == changed_at

    refused = admin_client.post(url, {**form, "enabled": ""})
    assert "The shop needs this job" in refused.content.decode()

    fixed = job("report-alive")
    url = reverse("admin:common_scheduledjob_change", args=[fixed.pk])
    admin_client.post(url, {**form, "timing": "every", "every_minutes": "60"})
    assert job("report-alive").timing == "normal"
    assert admin_client.get(reverse("admin:common_scheduledjob_add")).status_code == 403
    assert (
        admin_client.get(reverse("admin:common_scheduledjob_delete", args=[row.pk])).status_code
        == 403
    )

from __future__ import annotations

from celery import shared_task
from django.core.management import call_command


@shared_task
def publish_scheduled_pages_task() -> None:
    """Publish and expire Wagtail pages whose date has come."""
    call_command("publish_scheduled", verbosity=0)

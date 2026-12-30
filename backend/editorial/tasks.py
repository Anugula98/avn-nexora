from __future__ import annotations

from celery import shared_task
from django.core.management import call_command


@shared_task
def publish_scheduled_pages_task() -> None:
    """Publish and expire Wagtail pages whose date has come."""
    call_command("publish_scheduled", verbosity=0)


@shared_task
def check_social_links_task() -> dict[str, int]:
    """Opens each active social media link and notes whether its page is still there."""
    from editorial.link_check import check_active_links

    return check_active_links()

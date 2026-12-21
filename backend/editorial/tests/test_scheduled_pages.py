"""A page with a future date appears by itself (PROD-111)."""

from datetime import timedelta
from unittest import mock

import pytest
from django.utils import timezone
from wagtail.models import Site

from editorial.models import EditorialHomePage
from editorial.tasks import publish_scheduled_pages_task


@pytest.mark.django_db
def test_a_planned_page_goes_live_when_its_time_has_come():
    root = Site.objects.get(is_default_site=True).root_page
    page = EditorialHomePage(title="Shop", slug="planned", live=False)
    root.add_child(instance=page)
    page.go_live_at = timezone.now() + timedelta(hours=1)
    page.save_revision(approved_go_live_at=page.go_live_at)
    publish_scheduled_pages_task()
    page.refresh_from_db()
    assert page.live is False
    later = timezone.now() + timedelta(hours=2)
    with mock.patch("django.utils.timezone.now", return_value=later):
        publish_scheduled_pages_task()
    page.refresh_from_db()
    assert page.live is True

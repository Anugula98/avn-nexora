"""The policy drafts in data/ can be imported in Django admin and stay hidden until published."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from django.contrib import admin
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from cms.models import Page
from cms.policy_values import fill_policy_values

DRAFTS = Path(__file__).resolve().parents[3] / "data" / "avn_nexora_policy_pages.csv"


@pytest.mark.django_db
def test_policy_drafts_import_hidden_and_show_once_published() -> None:
    if not DRAFTS.exists():  # the backend image does not carry the data folder
        pytest.skip("data folder is not available")
    model_admin = admin.site._registry[Page]
    text = DRAFTS.read_text(encoding="utf-8-sig")
    assert model_admin.import_csv_text(text, None) == (5, [])  # type: ignore[attr-defined]

    client = APIClient()
    for slug in ("terms", "privacy", "shipping", "returns", "warranty"):
        assert client.get(f"/api/v1/cms/pages/{slug}/").status_code == 403
        page = Page.objects.get(slug=slug)
        page.status = Page.STATUS_PUBLISHED
        page.save()
        shown = client.get(f"/api/v1/cms/pages/{slug}/").json()["body"]
        assert shown == fill_policy_values(page.body)  # e.g. the current return period
        assert "{{" not in shown


@pytest.mark.django_db
def test_importing_a_policy_page_again_replaces_it() -> None:
    """Staging, 2026-12-16: the second import was refused, so the first draft stayed public."""
    model_admin = admin.site._registry[Page]
    head = "title,slug,page_type,status,body\n"
    first = head + "Warranty,warranty,legal,draft,Old [Decide]\n"
    assert model_admin.import_csv_text(first, None) == (1, [])  # type: ignore[attr-defined]
    Page.objects.update(status=Page.STATUS_PUBLISHED)
    again = head + "Warranty,warranty,legal,draft,New text\n"
    assert model_admin.import_csv_text(again, None) == (1, [])  # type: ignore[attr-defined]
    page = Page.objects.get(slug="warranty")
    assert (page.body, page.status) == ("New text", Page.STATUS_DRAFT)


@pytest.mark.django_db
def test_an_exported_page_can_be_imported_again() -> None:
    """Pages have a UUID as id, which the import took for a number."""
    page = Page.objects.create(title="About", slug="about", body="Old")
    model_admin = admin.site._registry[Page]
    text = f"id,title,slug,body\n{page.pk},About us,about-us,New\n"
    assert model_admin.import_csv_text(text, None) == (1, [])  # type: ignore[attr-defined]
    page.refresh_from_db()
    assert (page.title, page.slug, page.body) == ("About us", "about-us", "New")


def test_a_page_states_how_long_customer_files_are_kept(db: None, settings: Any) -> None:
    settings.RETENTION_CUSTOMER_FILE_DAYS = 90
    text = "{{customer_file_retention_days}} days after the case ended."
    assert fill_policy_values(text) == "90 days after the case ended."


@pytest.mark.django_db
def test_the_list_reads_the_values_once_for_all_pages() -> None:
    client = APIClient()

    def queries() -> int:
        with CaptureQueriesContext(connection) as seen:
            pages = client.get("/api/v1/cms/legal/").json()
        assert pages and all("{{" not in page["body"] for page in pages)
        return len(seen)

    def publish(slug: str) -> None:
        Page.objects.create(
            title=slug,
            slug=slug,
            page_type=Page.TYPE_LEGAL,
            status=Page.STATUS_PUBLISHED,
            body="{{return_window_days}} days, {{company_name}}",
        )

    publish("one")
    queries()
    few = queries()
    publish("two")
    publish("three")
    assert queries() == few

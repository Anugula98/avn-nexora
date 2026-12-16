"""The policy drafts in data/ can be imported in Django admin and stay hidden until published."""

from __future__ import annotations

from pathlib import Path

import pytest
from django.contrib import admin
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

from __future__ import annotations

import pytest
from django.test import Client
from wagtail.models import Page, Site

from editorial.models import EditorialPage


@pytest.mark.django_db
def test_wagtail_admin_and_unfold_admin_coexist():
    client = Client()
    wagtail_res = client.get("/cms-admin/login/", HTTP_HOST="localhost")
    assert wagtail_res.status_code == 200

    unfold_res = client.get("/admin/login/", HTTP_HOST="localhost")
    assert unfold_res.status_code == 200
    assert b"unfold" in unfold_res.content.lower()


@pytest.mark.django_db
def test_wagtail_headless_api_v2_pages_endpoint():
    site = Site.objects.filter(is_default_site=True).first()
    if site is None:
        root = Page.get_first_root_node()
        site = Site.objects.create(
            hostname="localhost",
            root_page=root,
            is_default_site=True,
        )

    page = EditorialPage(
        title="3D Printing Material Guide",
        slug="material-guide",
        intro="Compare PLA, PETG, ABS, and Resin.",
        body=[
            ("heading", "Choosing a Filament"),
            ("paragraph", "<p>PLA is ideal for prototypes.</p>"),
        ],
    )
    site.root_page.add_child(instance=page)
    page.save_revision().publish()

    client = Client()
    res = client.get(
        "/api/v2/cms/pages/?type=editorial.EditorialPage&fields=intro,body",
        HTTP_HOST="localhost",
    )
    assert res.status_code == 200
    data = res.json()
    assert data["meta"]["total_count"] >= 1
    titles = [item["title"] for item in data["items"]]
    assert "3D Printing Material Guide" in titles

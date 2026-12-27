"""Policies and About are Wagtail pages; the migration moves what a shop already has."""

from __future__ import annotations

import importlib

import pytest
from django.apps import apps
from django.core.management import call_command
from rest_framework.test import APIClient
from wagtail.models import Page as WagtailPage

from cms.models import Page
from editorial.content_pages import text_to_html
from editorial.models import AboutPage, EditorialHomePage, PolicyPage

pytestmark = pytest.mark.django_db


def shop_with_home() -> EditorialHomePage:
    call_command("seed_storefront", "--publish")
    PolicyPage.objects.all().delete()
    AboutPage.objects.all().delete()
    return EditorialHomePage.objects.get()


def migrate_pages() -> None:
    module = importlib.import_module("editorial.migrations.0005_add_policy_and_about_pages")
    module.add_pages(apps, None)


def legal(slug: str) -> int:
    return APIClient().get(f"/api/v1/cms/pages/{slug}/").status_code


def test_new_shop_gets_hidden_policies_with_headings_only() -> None:
    call_command("seed_storefront", "--publish")
    pages = PolicyPage.objects.all()
    assert {page.slug for page in pages} == {"shipping", "returns", "privacy", "terms"}
    assert not any(page.live for page in pages)
    assert "<h2>Return period</h2>" in pages.get(slug="returns").policy_text
    assert APIClient().get("/api/v1/cms/legal/").json() == []


def test_migration_copies_drafts_and_keeps_them_hidden_until_published() -> None:
    home = shop_with_home()
    Page.objects.create(
        title="Returns", slug="returns", page_type="legal",
        body="1. Return period\nAsk within {{return_window_days}} days.\n- One <b>item</b>\n",
    )
    Page.objects.create(
        title="Terms", slug="terms", page_type="legal", status="published", body="Our terms."
    )
    migrate_pages()
    migrate_pages()  # a second run changes nothing

    assert PolicyPage.objects.count() == 4
    assert WagtailPage.find_problems() == ([], [], [], [], [])
    home.refresh_from_db()
    assert home.numchild == home.get_children().count() == 6  # with Services
    assert legal("returns") == 403
    assert legal("terms") == 200  # it was public before
    returns = PolicyPage.objects.get(slug="returns")
    returns.save_revision().publish()
    body = APIClient().get("/api/v1/cms/pages/returns/").json()["body_html"]
    assert "{{" not in body
    assert "&lt;b&gt;item" in body
    slugs = [page["slug"] for page in APIClient().get("/api/v1/cms/legal/").json()]
    assert sorted(slugs) == ["returns", "terms"]
    entries = APIClient().get("/api/v1/cms/sitemap/").json()["entries"]
    assert sorted(entry["loc"] for entry in entries) == ["/legal/returns", "/legal/terms"]


def test_wagtail_decides_once_it_has_the_page() -> None:
    shop_with_home()
    Page.objects.create(
        title="Terms", slug="terms", page_type="legal", status="published", body="Our terms."
    )
    migrate_pages()
    PolicyPage.objects.get(slug="terms").unpublish()
    assert legal("terms") == 403
    assert APIClient().get("/api/v1/cms/legal/").json() == []


def test_about_page_text_comes_from_wagtail() -> None:
    shop_with_home()
    start = APIClient().get("/api/v1/cms/about/").json()["page"]
    assert start["hero_title"] == "From a spool to a finished part"
    migrate_pages()
    page = AboutPage.objects.get()
    assert page.live
    assert APIClient().get("/api/v1/cms/about/").json()["page"] == start
    page.hero_title = "Changed"
    page.hero_picture = "https://res.cloudinary.com/demo/image/upload/v1/a.jpg"
    page.full_clean()
    page.save_revision().publish()
    shown = APIClient().get("/api/v1/cms/about/").json()["page"]
    assert shown["hero_title"] == "Changed"
    assert shown["hero_picture"]["src"].endswith("c_limit,w_1440,f_auto,q_auto/v1/a.jpg")
    assert "GST" not in str(shown)


def test_editors_can_open_the_pages(admin_client) -> None:
    call_command("seed_storefront", "--publish")
    for page in [*PolicyPage.objects.all(), AboutPage.objects.get()]:
        assert admin_client.get(f"/cms-admin/pages/{page.pk}/edit/").status_code == 200
        assert admin_client.get(f"/cms-admin/pages/{page.pk}/view_draft/").status_code == 200


def test_text_to_html_keeps_marks_as_text() -> None:
    assert text_to_html("# Title\n\nHello\n- a\n- b") == (
        "<h2>Title</h2><p>Hello</p><ul><li>a</li><li>b</li></ul>"
    )

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.rbac import (
    ROLE_CONTENT_EDITOR,
    ROLE_CUSTOMER,
    ROLE_ORDER_MANAGER,
    ensure_rbac_groups,
)
from audit.models import AuditLog
from cms.models import Page

User = get_user_model()


@pytest.mark.django_db
def test_cms_content_editor_publish_preview_legal_sitemap_and_rbac():
    ensure_rbac_groups()

    editor = User.objects.create_user(email="editor@example.com", password="StrongPassword123!")
    editor.groups.add(Group.objects.get(name=ROLE_CONTENT_EDITOR))

    customer = User.objects.create_user(email="reader@example.com", password="StrongPassword123!")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    order_mgr = User.objects.create_user(email="omgr@example.com", password="StrongPassword123!")
    order_mgr.groups.add(Group.objects.get(name=ROLE_ORDER_MANAGER))

    c_editor = APIClient()
    c_editor.force_authenticate(user=editor)
    c_cust = APIClient()
    c_cust.force_authenticate(user=customer)
    c_omgr = APIClient()
    c_omgr.force_authenticate(user=order_mgr)
    anon = APIClient()

    # 1. Non-Content-Editor roles receive 403 on CMS admin endpoints
    for bad_client in (c_cust, c_omgr):
        assert (
            bad_client.post(
                "/api/v1/cms/admin/pages/",
                {"title": "Blocked", "slug": "blocked", "body": "Nope"},
                format="json",
            ).status_code
            == 403
        )

    # 2. Content Editor creates a draft landing page
    create_res = c_editor.post(
        "/api/v1/cms/admin/pages/",
        {
            "title": "Industrial 3D Printing in India",
            "slug": "industrial-3d-printing",
            "page_type": "landing",
            "body": "High-precision FDM and SLA manufacturing.",
            "seo_title": "Industrial 3D Printing | AVN Nexora",
            "seo_description": "Custom manufacturing across India.",
        },
        format="json",
    )
    assert create_res.status_code == 201
    page_id = create_res.json()["id"]
    assert create_res.json()["status"] == "draft"

    # Draft cannot be viewed by public or customer, even with ?preview=true
    assert anon.get("/api/v1/cms/pages/industrial-3d-printing/?preview=true").status_code == 403
    assert c_cust.get("/api/v1/cms/pages/industrial-3d-printing/?preview=true").status_code == 403

    # Content Editor CAN preview draft
    prev_res = c_editor.get("/api/v1/cms/pages/industrial-3d-printing/?preview=true")
    assert prev_res.status_code == 200

    # 3. Content Editor publishes the page without a deployment
    pub_res = c_editor.post(f"/api/v1/cms/admin/pages/{page_id}/publish/", {}, format="json")
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"
    assert pub_res.json()["canonical_url"] == "/pages/industrial-3d-printing"
    assert AuditLog.objects.filter(action="publish_page").exists()

    # Public can now view published page + real-value structured data
    pub_view = anon.get("/api/v1/cms/pages/industrial-3d-printing/")
    assert pub_view.status_code == 200
    sd = pub_view.json()["structured_data"]
    assert sd["@type"] == "WebPage"
    assert "aggregateRating" not in sd

    # 4. Legal pages seeded with professional review disclaimer
    seed_res = c_editor.post("/api/v1/cms/admin/legal/seed/", {}, format="json")
    assert seed_res.status_code == 200
    legal_list = anon.get("/api/v1/cms/legal/").json()
    slugs = {p["slug"] for p in legal_list}
    assert {"terms", "privacy", "shipping", "returns", "warranty"}.issubset(slugs)
    assert all(p["requires_professional_review"] is True for p in legal_list)
    assert all("professional legal review" in p["review_disclaimer"].lower() for p in legal_list)

    # 5. Blog, Banner, Navigation, Redirects, and Sitemap
    blog_res = c_editor.post(
        "/api/v1/cms/admin/blog/",
        {"title": "PA12 Nylon Guide", "slug": "pa12-nylon-guide", "body": "Strength tips."},
        format="json",
    )
    assert blog_res.status_code == 201
    c_editor.post(f"/api/v1/cms/admin/blog/{blog_res.json()['id']}/publish/", {}, format="json")

    assert (
        c_editor.post(
            "/api/v1/cms/admin/banners/",
            {"title": "H2D Launch", "placement": "hero", "is_published": True},
            format="json",
        ).status_code
        == 201
    )
    assert len(anon.get("/api/v1/cms/banners/?placement=hero").json()) == 1

    assert (
        c_editor.post(
            "/api/v1/cms/admin/navigation/",
            {"label": "B2B", "href": "/b2b", "location": "header", "is_published": True},
            format="json",
        ).status_code
        == 201
    )
    assert len(anon.get("/api/v1/cms/navigation/?location=header").json()) == 1

    assert (
        c_editor.post(
            "/api/v1/cms/admin/redirects/",
            {"source_path": "/old-shop", "target_path": "/shop", "status_code": 301},
            format="json",
        ).status_code
        == 201
    )
    redir = anon.get("/api/v1/cms/redirects/resolve/?path=/old-shop").json()
    assert redir["match"]["target_path"] == "/shop"

    sitemap = anon.get("/api/v1/cms/sitemap/").json()["entries"]
    locs = {e["loc"] for e in sitemap}
    assert "/pages/industrial-3d-printing" in locs
    assert "/legal/terms" in locs
    assert "/blog/pa12-nylon-guide" in locs


# Search engines read the page's address here. It used to be http://localhost/... on every server,
# because the view read a setting that does not exist.
@pytest.mark.django_db
def test_page_address_in_structured_data_is_the_shops(settings):
    settings.FRONTEND_URL = "https://shop.example.in"
    Page.objects.create(title="Guide", slug="guide", body="x", status=Page.STATUS_PUBLISHED)
    data = APIClient().get("/api/v1/cms/pages/guide/").json()["structured_data"]
    assert data["url"] == "https://shop.example.in/pages/guide"

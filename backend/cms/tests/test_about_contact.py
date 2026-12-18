from __future__ import annotations

from pathlib import Path

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import RequestFactory
from rest_framework.test import APIClient

from accounts.rbac import ROLE_CONTENT_EDITOR, ROLE_CUSTOMER, ensure_rbac_groups
from catalog.models import Brand, Category, Product
from cms.admin import AboutSettingsAdmin
from cms.models import AboutSettings, Page
from support.models import SupportTicket

User = get_user_model()


@pytest.mark.django_db
def test_public_about_reads_env_fallback_and_live_catalog_stats(monkeypatch):
    monkeypatch.setenv("NEXT_PUBLIC_CONTACT_EMAIL", "hello@avnnexora.example")
    monkeypatch.setenv("NEXT_PUBLIC_CONTACT_PHONE", "+91 98765 43210")
    monkeypatch.setenv("NEXT_PUBLIC_CONTACT_CITY", "Bengaluru, India")
    monkeypatch.setenv("NEXT_PUBLIC_GSTIN", "29ABCDE1234F1Z5")
    monkeypatch.setenv("NEXT_PUBLIC_SOCIAL_LINKEDIN", "https://linkedin.com/company/avn-nexora")
    monkeypatch.setenv("NEXT_PUBLIC_SOCIAL_X", "not-a-url")

    brand = Brand.objects.create(name="AVN Nexora", slug="avn-nexora")
    cat = Category.objects.create(name="Filaments", slug="filaments", is_active=True)
    Product.objects.create(
        name="PLA+ Spool",
        slug="pla-plus-spool",
        brand=brand,
        category=cat,
        product_type=Product.TYPE_FILAMENT,
        is_active=True,
        is_demo=False,
    )

    client = APIClient()
    res = client.get("/api/v1/cms/about/")
    assert res.status_code == 200
    data = res.json()

    assert data["title"] == "About AVN Nexora"
    assert data["contact"]["email"] == "hello@avnnexora.example"
    assert data["contact"]["phone"] == "+91 98765 43210"
    assert data["contact"]["city"] == "Bengaluru, India"
    assert data["contact"]["gstin"] == "29ABCDE1234F1Z5"
    assert data["contact"]["social"] == [
        {"label": "LinkedIn", "href": "https://linkedin.com/company/avn-nexora"}
    ]
    assert data["capabilities"] == []
    assert data["highlights"] == []
    assert data["stats"] == [
        {"label": "Products in catalog", "value": "1"},
        {"label": "Product categories", "value": "1"},
    ]
    assert data["structured_data"]["@type"] == "AboutPage"


@pytest.mark.django_db
def test_public_about_reads_dynamic_about_settings_and_admin_endpoint():
    ensure_rbac_groups()
    editor = User.objects.create_user(email="editor2@example.com", password="StrongPassword123!")
    editor.groups.add(Group.objects.get(name=ROLE_CONTENT_EDITOR))
    customer = User.objects.create_user(email="cust2@example.com", password="StrongPassword123!")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    c_cust = APIClient()
    c_cust.force_authenticate(user=customer)
    assert c_cust.get("/api/v1/cms/admin/about/").status_code == 403

    c_editor = APIClient()
    c_editor.force_authenticate(user=editor)
    init_res = c_editor.get("/api/v1/cms/admin/about/")
    assert init_res.status_code == 200

    patch_res = c_editor.patch(
        "/api/v1/cms/admin/about/",
        {
            "title": "About AVN Nexora Studio",
            "tagline": "DESIGN • PRINT • DELIVER",
            "subtitle": "Precision additive manufacturing.",
            "story": "Database-driven story.",
            "contact_email": "studio@avnnexora.example",
            "contact_phone": "+91 80000 11111",
            "contact_city": "Hyderabad",
            "contact_address": "Plot 42, Tech Park",
            "support_hours": "Mon-Fri, 10 AM - 6 PM",
            "social_links": [{"label": "YouTube", "href": "https://youtube.com/@avnnexora"}],
            "capabilities": [
                {
                    "icon": "printers",
                    "title": "Industrial Printers",
                    "description": "High-temp systems.",
                    "href": "/shop",
                }
            ],
            "highlights": [
                {
                    "icon": "warranty",
                    "title": "2-Year Warranty",
                    "description": "Full hardware coverage.",
                }
            ],
        },
        format="json",
    )
    assert patch_res.status_code == 200

    res = APIClient().get("/api/v1/cms/about/")
    assert res.status_code == 200
    data = res.json()
    assert data["title"] == "About AVN Nexora Studio"
    assert data["tagline"] == "DESIGN • PRINT • DELIVER"
    assert data["subtitle"] == "Precision additive manufacturing."
    assert data["story"] == "Database-driven story."
    assert data["contact"]["email"] == "studio@avnnexora.example"
    assert data["contact"]["address"] == "Plot 42, Tech Park"
    assert data["contact"]["support_hours"] == "Mon-Fri, 10 AM - 6 PM"
    assert data["contact"]["social"] == [
        {"label": "YouTube", "href": "https://youtube.com/@avnnexora"}
    ]
    assert len(data["capabilities"]) == 1
    assert data["capabilities"][0]["title"] == "Industrial Printers"
    assert len(data["highlights"]) == 1
    assert data["highlights"][0]["title"] == "2-Year Warranty"


@pytest.mark.django_db
def test_public_about_uses_published_cms_page_when_present():
    AboutSettings.objects.create(title="Fallback Title", story="")
    Page.objects.create(
        title="Our Story at AVN Nexora",
        slug="about",
        page_type=Page.TYPE_LANDING,
        body="Custom CMS story for AVN Nexora.",
        status=Page.STATUS_PUBLISHED,
        seo_title="Custom About SEO",
        seo_description="Custom SEO description",
    )

    client = APIClient()
    res = client.get("/api/v1/cms/about/")
    assert res.status_code == 200
    data = res.json()
    assert data["title"] == "Our Story at AVN Nexora"
    assert data["story"] == "Custom CMS story for AVN Nexora."
    assert data["seo_title"] == "Custom About SEO"
    assert data["seo_description"] == "Custom SEO description"


@pytest.mark.django_db
def test_public_contact_inquiry_creates_support_ticket_and_rate_limits():
    cache.clear()
    client = APIClient()

    res = client.post(
        "/api/v1/cms/contact/",
        {
            "name": "Asha Rao",
            "email": "asha@example.com",
            "phone": "+91 98765 43210",
            "topic": "b2b",
            "subject": "Bulk filament quote",
            "message": "We need 50 spools of PLA+ per month for our lab.",
        },
        format="json",
    )
    assert res.status_code == 201
    payload = res.json()
    assert payload["ticket_number"].startswith("SUP-")
    assert payload["status"] == SupportTicket.STATUS_OPEN

    ticket = SupportTicket.objects.get(ticket_number=payload["ticket_number"])
    assert ticket.customer_email == "asha@example.com"
    assert ticket.category == SupportTicket.CAT_ORDER
    assert "[Corporate / B2B] Bulk filament quote" in ticket.subject
    assert ticket.messages.count() == 1
    assert "Asha Rao" in ticket.messages.first().body

    # Validation check
    bad = client.post(
        "/api/v1/cms/contact/",
        {"name": "", "email": "bad", "subject": "Hi", "message": "short"},
        format="json",
    )
    assert bad.status_code == 400

    # Rate limit after 5 requests from the same IP (1 valid + 1 invalid + 3 valid = 5)
    for i in range(3):
        ok = client.post(
            "/api/v1/cms/contact/",
            {
                "name": "Asha Rao",
                "email": "asha@example.com",
                "topic": "general",
                "subject": f"Question {i}",
                "message": "Just checking on printer availability.",
            },
            format="json",
        )
        assert ok.status_code == 201

    limited = client.post(
        "/api/v1/cms/contact/",
        {
            "name": "Asha Rao",
            "email": "asha@example.com",
            "topic": "general",
            "subject": "One too many",
            "message": "This should be rate limited.",
        },
        format="json",
    )
    assert limited.status_code == 429


@pytest.mark.django_db
def test_about_settings_csv_import_populates_public_about_endpoint():
    csv_path = Path(__file__).resolve().parents[3] / "data" / "avn_nexora_about_settings.csv"
    csv_text = csv_path.read_text(encoding="utf-8")

    user = User.objects.create_user(email="csvadmin@example.com", password="StrongPassword123!")
    req = RequestFactory().post("/admin/cms/aboutsettings/import-csv/")
    req.user = user

    model_admin = AboutSettingsAdmin(AboutSettings, admin.site)
    imported, errors = model_admin.import_csv_text(csv_text, req)

    assert errors == []
    assert imported == 1

    res = APIClient().get("/api/v1/cms/about/")
    assert res.status_code == 200
    data = res.json()
    assert data["title"] == "About AVN Nexora"
    assert data["contact"]["email"] == "support@avnnexora.in"
    assert len(data["capabilities"]) == 4
    assert len(data["highlights"]) == 4
    assert len(data["contact"]["social"]) == 3

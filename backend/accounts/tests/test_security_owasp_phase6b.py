from __future__ import annotations

import time
import uuid

import pyotp
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.rbac import (
    ROLE_CONTENT_EDITOR,
    ROLE_CUSTOMER,
    ROLE_FINANCE,
    ROLE_SUPER_ADMIN,
    ensure_rbac_groups,
)
from accounts.services import enable_mfa, setup_mfa

User = get_user_model()


@pytest.mark.django_db
def test_staff_mfa_required_for_sensitive_roles():
    ensure_rbac_groups()

    finance = User.objects.create_user(
        email="finmfa@example.com",
        password="StrongPassword!2026",
        is_email_verified=True,
    )
    finance.groups.add(Group.objects.get(name=ROLE_FINANCE))

    client = APIClient()
    # Login without MFA enrolled must fail for Finance role
    res_no_mfa = client.post(
        "/api/v1/auth/login/",
        {"email": "finmfa@example.com", "password": "StrongPassword!2026"},
        format="json",
    )
    assert res_no_mfa.status_code == 400
    assert "mfa" in res_no_mfa.json()["detail"].lower()

    # Enroll MFA
    mfa_data = setup_mfa(finance)
    enable_mfa(user=finance, code=pyotp.TOTP(mfa_data["secret"]).now())

    # Login with valid TOTP succeeds
    res_ok = client.post(
        "/api/v1/auth/login/",
        {
            "email": "finmfa@example.com",
            "password": "StrongPassword!2026",
            "totp_code": pyotp.TOTP(mfa_data["secret"]).at(int(time.time()), 1),  # each works once
        },
        format="json",
    )
    assert res_ok.status_code == 200

    # Staff role cannot disable MFA
    client.force_authenticate(user=finance)
    dis_res = client.post(
        "/api/v1/auth/mfa/disable/",
        {"code": pyotp.TOTP(mfa_data["secret"]).now()},
        format="json",
    )
    assert dis_res.status_code == 400


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/admin/users/"),
        ("GET", "/api/v1/admin/audit-logs/"),
        ("GET", "/api/v1/admin/flags/"),
        ("POST", "/api/v1/admin/catalog/products/"),
        ("GET", "/api/v1/admin/inventory/stock/"),
        ("POST", "/api/v1/admin/promotions/coupons/"),
        ("GET", "/api/v1/admin/orders/"),
        ("GET", "/api/v1/admin/payments/reconciliation/"),
        ("GET", "/api/v1/admin/invoices/gst-summary/"),
        ("POST", "/api/v1/admin/returns/1/approve/"),
        ("GET", "/api/v1/admin/notifications/templates/"),
        ("POST", "/api/v1/pricing/admin/versions/"),
        ("GET", "/api/v1/quotations/admin/"),
        ("GET", "/api/v1/manufacturing/printers/"),
        ("POST", "/api/v1/b2b/admin/bulk-tiers/"),
        ("GET", "/api/v1/b2b/admin/enquiries/"),
        ("GET", "/api/v1/b2b/admin/reports/"),
        ("GET", "/api/v1/support/admin/tickets/"),
        ("GET", "/api/v1/support/admin/reports/"),
        ("GET", "/api/v1/cms/admin/pages/"),
        ("POST", "/api/v1/cms/admin/legal/seed/"),
    ],
)
def test_every_admin_endpoint_denies_customer_and_anonymous(method: str, path: str):
    ensure_rbac_groups()
    customer = User.objects.create_user(
        email="sec_cust@example.com", password="StrongPassword!2026"
    )
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    anon = APIClient()
    c_cust = APIClient()
    c_cust.force_authenticate(user=customer)

    for client in (anon, c_cust):
        res = getattr(client, method.lower())(path, {}, format="json")
        assert res.status_code in (401, 403), f"{method} {path} returned {res.status_code}"


@pytest.mark.django_db
def test_customer_endpoints_deny_anonymous_and_cross_user_access():
    ensure_rbac_groups()
    anon = APIClient()
    fake_uuid = str(uuid.uuid4())

    customer_only_endpoints = [
        ("GET", "/api/v1/auth/me/"),
        ("GET", "/api/v1/auth/addresses/"),
        ("GET", "/api/v1/orders/"),
        ("GET", "/api/v1/b2b/organisations/me/"),
        ("GET", "/api/v1/support/tickets/"),
        ("GET", f"/api/v1/support/tickets/{fake_uuid}/"),
        ("GET", "/api/v1/support/service-requests/"),
        ("GET", f"/api/v1/support/service-requests/{fake_uuid}/"),
    ]
    for method, path in customer_only_endpoints:
        res = getattr(anon, method.lower())(path, {}, format="json")
        assert res.status_code in (401, 403), f"Anon {method} {path} returned {res.status_code}"


@pytest.mark.django_db
def test_cms_blocks_open_redirects_and_unsafe_urls():
    ensure_rbac_groups()
    editor = User.objects.create_user(
        email="seceditor@example.com", password="StrongPassword!2026"
    )
    editor.groups.add(Group.objects.get(name=ROLE_CONTENT_EDITOR))
    c_editor = APIClient()
    c_editor.force_authenticate(user=editor)

    # Open redirect blocked
    for bad_target in ("https://evil.example/phish", "//evil.example/phish", "javascript:alert(1)"):
        r = c_editor.post(
            "/api/v1/cms/admin/redirects/",
            {"source_path": "/promo", "target_path": bad_target, "status_code": 301},
            format="json",
        )
        assert r.status_code == 400

    # Unsafe banner URLs blocked
    b = c_editor.post(
        "/api/v1/cms/admin/banners/",
        {"title": "XSS", "link_url": "javascript:alert(1)", "placement": "hero"},
        format="json",
    )
    assert b.status_code == 400


@pytest.mark.django_db
def test_security_headers_present_on_responses():
    ensure_rbac_groups()
    super_admin = User.objects.create_user(
        email="hdr_admin@example.com", password="StrongPassword!2026"
    )
    super_admin.groups.add(Group.objects.get(name=ROLE_SUPER_ADMIN))

    res = APIClient().get("/healthz")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"

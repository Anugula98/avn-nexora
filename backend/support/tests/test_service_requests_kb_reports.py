from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.rbac import (
    ROLE_CUSTOMER,
    ROLE_ORDER_MANAGER,
    ROLE_SUPPORT_AGENT,
    ensure_rbac_groups,
)
from audit.models import AuditLog
from support.models import ServiceRequest

User = get_user_model()


@pytest.mark.django_db
def test_repair_request_lifecycle_kb_and_cockpit_reports():
    ensure_rbac_groups()

    cust_a = User.objects.create_user(email="srva@example.com", password="StrongPassword123!")
    cust_a.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    cust_b = User.objects.create_user(email="srvb@example.com", password="StrongPassword123!")
    cust_b.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    agent = User.objects.create_user(email="srvagent@example.com", password="StrongPassword123!")
    agent.groups.add(Group.objects.get(name=ROLE_SUPPORT_AGENT))

    b2b_mgr = User.objects.create_user(email="b2bmgr@example.com", password="StrongPassword123!")
    b2b_mgr.groups.add(Group.objects.get(name=ROLE_ORDER_MANAGER))

    c_a = APIClient()
    c_a.force_authenticate(user=cust_a)
    c_b = APIClient()
    c_b.force_authenticate(user=cust_b)
    c_agent = APIClient()
    c_agent.force_authenticate(user=agent)
    c_b2b = APIClient()
    c_b2b.force_authenticate(user=b2b_mgr)

    # 1. Customer A submits repair request
    create_res = c_a.post(
        "/api/v1/support/service-requests/",
        {
            "service_type": "repair",
            "printer_model": "Bambu Lab H2D",
            "serial_number": "SN-REPAIR-01",
            "issue_description": "Z-axis lead screw binding",
        },
        format="json",
    )
    assert create_res.status_code == 201
    srv_id = create_res.json()["id"]
    assert create_res.json()["status"] == ServiceRequest.STATUS_SUBMITTED

    # Customer B gets 403
    assert c_b.get(f"/api/v1/support/service-requests/{srv_id}/").status_code == 403

    # 2. Agent schedules -> quotes -> customer accepts -> in_progress -> completed -> closed
    sched_res = c_agent.post(
        f"/api/v1/support/service-requests/{srv_id}/transition/",
        {
            "to_status": "scheduled",
            "scheduled_at": timezone.now().isoformat(),
            "assigned_to_id": agent.pk,
            "note": "Technician booked",
        },
        format="json",
    )
    assert sched_res.status_code == 200

    quote_res = c_agent.post(
        f"/api/v1/support/service-requests/{srv_id}/transition/",
        {
            "to_status": "quoted",
            "quoted_amount_inr": "2400.00",
            "quote_notes": "Replacement Z-axis bearing + labour",
            "note": "Paid service quote issued",
        },
        format="json",
    )
    assert quote_res.status_code == 200

    # Customer A cannot jump directly to completed
    assert (
        c_a.post(
            f"/api/v1/support/service-requests/{srv_id}/transition/",
            {"to_status": "completed"},
            format="json",
        ).status_code
        == 403
    )

    # Customer A accepts quote
    acc_res = c_a.post(
        f"/api/v1/support/service-requests/{srv_id}/transition/",
        {"to_status": "quote_accepted", "note": "Customer approved quote"},
        format="json",
    )
    assert acc_res.status_code == 200

    for next_st, note in [
        ("in_progress", "Repair started"),
        ("completed", "Z-axis calibrated and tested"),
        ("closed", "Handed back to customer"),
    ]:
        r = c_agent.post(
            f"/api/v1/support/service-requests/{srv_id}/transition/",
            {"to_status": next_st, "note": note, "is_paid": True},
            format="json",
        )
        assert r.status_code == 200

    detail = c_a.get(f"/api/v1/support/service-requests/{srv_id}/").json()
    assert detail["status"] == ServiceRequest.STATUS_CLOSED
    steps = [h["to_status"] for h in detail["history"]]
    assert steps == [
        "submitted",
        "scheduled",
        "quoted",
        "quote_accepted",
        "in_progress",
        "completed",
        "closed",
    ]

    # 3. Knowledge base & suggested articles
    assert (
        c_a.post(
            "/api/v1/support/admin/kb/",
            {
                "title": "Unauth",
                "slug": "unauth",
                "category": "repair",
                "body": "x",
            },
            format="json",
        ).status_code
        == 403
    )
    assert (
        c_agent.post(
            "/api/v1/support/admin/kb/",
            {
                "title": "How to lubricate Z-axis lead screws",
                "slug": "lubricate-z-axis",
                "category": "repair",
                "summary": "Prevent Z-axis binding on H2D printers.",
                "body": "Apply PTFE grease every 200 print hours.",
                "is_faq": True,
                "is_published": True,
            },
            format="json",
        ).status_code
        == 201
    )
    assert (
        c_agent.post(
            "/api/v1/support/admin/kb/",
            {
                "title": "Internal draft",
                "slug": "internal-draft",
                "category": "repair",
                "body": "Hidden draft",
                "is_published": False,
            },
            format="json",
        ).status_code
        == 201
    )

    kb_search = APIClient().get("/api/v1/support/kb/?q=lead+screws&faq=true").json()
    assert len(kb_search) == 1
    assert kb_search[0]["slug"] == "lubricate-z-axis"

    suggest = APIClient().get("/api/v1/support/kb/suggest/?q=Z-axis&category=repair").json()
    assert len(suggest) == 1

    # 4. Cockpit reports with RBAC & audit
    assert c_a.get("/api/v1/support/admin/reports/").status_code == 403
    assert c_a.get("/api/v1/b2b/admin/reports/").status_code == 403

    sup_rep = c_agent.get("/api/v1/support/admin/reports/")
    assert sup_rep.status_code == 200
    assert sup_rep.json()["service_requests_total"] == 1
    assert sup_rep.json()["help_articles_published"] == 1

    b2b_rep = c_b2b.get("/api/v1/b2b/admin/reports/")
    assert b2b_rep.status_code == 200
    assert "organisations_total" in b2b_rep.json()

    assert AuditLog.objects.filter(action="view_support_report").exists()
    assert AuditLog.objects.filter(action="view_b2b_report").exists()

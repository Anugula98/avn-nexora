from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.apps import apps
from django.db.models import Q, Sum
from django.http import HttpRequest
from django.urls import reverse
from django.utils import timezone

from accounts.rbac import has_permission


def _may(request: HttpRequest, *perms: str) -> bool:
    user = request.user
    return bool(user.is_superuser or any(has_permission(user, p) for p in perms))


def seller_panels(request: HttpRequest) -> dict[str, Any]:
    """The seller portal on the admin home: each card only for the roles that use it."""
    panels: dict[str, Any] = {"avn_quick_links": []}
    links = panels["avn_quick_links"]
    if _may(request, "accounts.manage_finance"):
        from checkout.sellers import seller_overview

        panels["avn_seller"] = seller_overview()
        now = timezone.localtime()
        invoice_model = apps.get_model("invoices", "Invoice")
        panels["avn_invoices_this_month"] = invoice_model.objects.filter(
            issued_at__year=now.year, issued_at__month=now.month
        ).count()
        panels["avn_invoices_link"] = (
            f"/admin/invoices/invoice/?issued_at__year={now.year}&issued_at__month={now.month}"
        )
        links.append({"title": "Invoices: download many", "href": panels["avn_invoices_link"]})
    if _may(request, "accounts.manage_inventory", "accounts.manage_product"):
        from inventory.services import get_stock_per_warehouse_summary

        panels["avn_godowns"] = get_stock_per_warehouse_summary()
        links.append({"title": "Godowns", "href": "/admin/inventory/warehouse/"})
    if _may(request, "accounts.manage_order"):
        order_model = apps.get_model("orders", "Order")
        to_ship = order_model.objects.filter(status__in=("paid", "processing"))
        panels["avn_to_ship"] = to_ship.count()
        links.append({"title": "Orders to ship (OMS)", "href": "/oms/"})
    from labels.scan import may_scan

    if may_scan(request.user):
        links.append({"title": "Scan barcode", "href": "/admin/scan/"})
    from labels.admin_nav import can_view_templates

    if can_view_templates(request):
        links.append({"title": "Label templates", "href": "/admin/labels/labeltemplate/"})
    if request.user.is_superuser:
        links.append({"title": "User activity", "href": "/admin/audit/auditlog/"})
    return panels


def attention_items(request: HttpRequest) -> list[dict[str, Any]]:
    """Work that waits, for the roles that do it. Each number is the length of the linked list."""
    items: list[dict[str, Any]] = []

    def add(label: str, count: int, app: str, model: str, query: str) -> None:
        if count:
            url = reverse(f"admin:{app}_{model}_changelist")
            items.append({"label": label, "count": count, "href": f"{url}?{query}"})

    def rows(label: str, **conditions: Any) -> int:
        return apps.get_model(label).objects.filter(**conditions).count()

    now = timezone.now()
    if _may(request, "accounts.manage_order"):
        late = rows(
            "orders.Order",
            status__in=("paid", "processing"),
            created_at__lt=now - timedelta(days=2),
        )
        add("Orders paid over 2 days ago, not shipped", late, "orders", "order", "waiting=late")
        add(
            "Returns waiting for approval",
            rows("returns.ReturnRequest", status="requested"),
            "returns",
            "returnrequest",
            "status__exact=requested",
        )
    if _may(request, "accounts.manage_finance"):
        add(
            "Payment differences to check",
            rows("payments.ReconciliationMismatch", resolved=False),
            "payments",
            "reconciliationmismatch",
            "resolved__exact=0",
        )
        add(
            "Refunds that failed",
            rows("payments.Refund", status="failed"),
            "payments",
            "refund",
            "status__exact=failed",
        )
    if _may(request, "accounts.manage_content"):
        gone = rows("editorial.SocialLink", is_active=True, check_result="missing")
        add("Social media links to a missing page", gone, "editorial", "socialsettings", "")
    if _may(request, "accounts.manage_support"):
        ticket_model = apps.get_model("support", "SupportTicket")
        still_open = ticket_model.objects.exclude(status__in=("resolved", "closed"))
        late_tickets = still_open.filter(
            Q(first_responded_at__isnull=True, first_response_due_at__lt=now)
            | Q(resolution_due_at__lt=now)
        ).count()
        add("Tickets past a deadline", late_tickets, "support", "supportticket", "work=late")
        unassigned = still_open.filter(assigned_to__isnull=True).count()
        add("Tickets nobody took", unassigned, "support", "supportticket", "work=unassigned")
    if _may(request, "accounts.manage_support", "accounts.manage_product"):
        for model, label in (
            ("ProductReview", "Reviews to read"),
            ("ProductQuestion", "Questions to answer"),
        ):
            waiting = rows(f"reviews.{model}", status="pending")
            add(label, waiting, "reviews", model.lower(), "status__exact=pending")
    if _may(request, "accounts.manage_inventory"):
        from catalog.services import variants_for_sale_without_stock
        from inventory.services import low_stock_level_ids

        missing = variants_for_sale_without_stock().count()
        # An inventory manager may not open the variant list: the stock list is where they enter it.
        if _may(request, "accounts.manage_product"):
            place = ("catalog", "productvariant", "stock=missing")
        else:
            place = ("inventory", "inventorylevel", "")
        add("Variants for sale with no stock entered", missing, *place)
        pending = rows("inventory.InventoryAdjustment", status="pending")
        add(
            "Stock changes to approve",
            pending,
            "inventory",
            "inventoryadjustment",
            "status__exact=pending",
        )
        low = len(low_stock_level_ids())
        add("Stock rows to reorder", low, "inventory", "inventorylevel", "stock=low")
    if request.user.is_superuser:
        failed = rows("notifications.NotificationLog", status="failed")
        query = "status__exact=failed"
        add("Emails that failed", failed, "notifications", "notificationlog", query)
        stuck = rows("common.DeadLetterTask", retried=False)
        add("Background jobs that gave up", stuck, "common", "deadlettertask", "retried__exact=0")
    return items


def dashboard_callback(request: HttpRequest, context: dict[str, Any]) -> dict[str, Any]:
    """Populate live operational KPIs and recent AuditLog activity for the Unfold admin home."""
    order_model = apps.get_model("orders", "Order")
    quote_model = apps.get_model("quotations", "QuoteRequest")
    audit_model = apps.get_model("audit", "AuditLog")

    revenue = order_model.objects.filter(
        status__in=("paid", "processing", "shipped", "delivered")
    ).aggregate(total=Sum("total_inr"))["total"] or Decimal("0.00")

    pending_orders = order_model.objects.filter(
        status__in=("pending_payment", "paid", "processing")
    ).count()

    from catalog.services import variants_for_sale_without_stock

    low_stock_skus = variants_for_sale_without_stock(or_low=True).count()

    open_quotes = quote_model.objects.filter(
        status__in=("submitted", "under_review", "quoted", "revision_requested")
    ).count()

    recent_logs = list(audit_model.objects.order_by("-created_at")[:10])

    context.update(
        {
            "avn_kpis": [
                {
                    "label": "Total Revenue",
                    "value": f"₹{revenue:,.2f}",
                    "href": "/admin/orders/order/",
                },
                {
                    "label": "Pending Orders",
                    "value": str(pending_orders),
                    "href": "/admin/orders/order/?status__in=pending_payment,paid,processing",
                },
                {
                    "label": "Low or No Stock",
                    "value": str(low_stock_skus),
                    "href": (
                        "/admin/catalog/productvariant/?stock=restock"
                        if _may(request, "accounts.manage_product")
                        else "/admin/inventory/inventorylevel/?stock=low"
                    ),
                },
                {
                    "label": "Open Quotes",
                    "value": str(open_quotes),
                    "href": "/admin/quotations/quoterequest/",
                },
            ],
            "avn_recent_audit_logs": recent_logs,
            "avn_attention": attention_items(request),
            **seller_panels(request),
        }
    )
    return context

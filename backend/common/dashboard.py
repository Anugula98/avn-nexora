from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.apps import apps
from django.db.models import Sum
from django.http import HttpRequest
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

    from inventory.services import count_low_stock_variants

    low_stock_skus = count_low_stock_variants()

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
                    "label": "Low-Stock SKUs",
                    "value": str(low_stock_skus),
                    "href": "/admin/inventory/inventorylevel/",
                },
                {
                    "label": "Open Quotes",
                    "value": str(open_quotes),
                    "href": "/admin/quotations/quoterequest/",
                },
            ],
            "avn_recent_audit_logs": recent_logs,
            **seller_panels(request),
        }
    )
    return context

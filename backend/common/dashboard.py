from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.apps import apps
from django.db.models import F, Sum
from django.http import HttpRequest


def dashboard_callback(request: HttpRequest, context: dict[str, Any]) -> dict[str, Any]:
    """Populate live operational KPIs and recent AuditLog activity for the Unfold admin home."""
    order_model = apps.get_model("orders", "Order")
    stock_model = apps.get_model("inventory", "StockLevel")
    quote_model = apps.get_model("quotations", "QuoteRequest")
    audit_model = apps.get_model("audit", "AuditLog")

    revenue = order_model.objects.filter(
        status__in=("paid", "processing", "shipped", "delivered")
    ).aggregate(total=Sum("total_inr"))["total"] or Decimal("0.00")

    pending_orders = order_model.objects.filter(
        status__in=("pending_payment", "paid", "processing")
    ).count()

    low_stock_skus = (
        stock_model.objects.filter(warehouse__is_active=True)
        .annotate(avail=F("quantity_on_hand") - F("quantity_reserved"))
        .filter(avail__lte=F("reorder_threshold"))
        .values("variant_id")
        .distinct()
        .count()
    )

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
                    "href": "/admin/inventory/stocklevel/",
                },
                {
                    "label": "Open Quotes",
                    "value": str(open_quotes),
                    "href": "/admin/quotations/quoterequest/",
                },
            ],
            "avn_recent_audit_logs": recent_logs,
        }
    )
    return context

"""Server-rendered Order Management System (OMS) portal on the Django backend (/oms/)."""

from __future__ import annotations

from datetime import date
from typing import Any

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from accounts.rbac import has_permission
from orders import services
from orders.models import Order
from shipping.models import Shipment
from shipping.services import create_shipment_for_order, parcel_for

MAX_WEIGHT_GRAMS = 100_000
MAX_SIDE_CM = 300
NEEDS_PARCEL = "Type the weight and size of the packed parcel first, then create the shipment."


def _parcel_from(post: Any) -> tuple[int, str]:
    """Weight and box size as staff typed them."""
    try:
        weight = int(post.get("weight_grams", ""))
        sides = [float(post.get(name, "")) for name in ("length_cm", "breadth_cm", "height_cm")]
    except ValueError:
        raise ValidationError(NEEDS_PARCEL) from None
    if not 0 < weight <= MAX_WEIGHT_GRAMS:
        raise ValidationError("The weight must be between 1 and 100,000 grams.")
    if not all(1 <= side <= MAX_SIDE_CM for side in sides):  # also refuses "nan"
        raise ValidationError("Each side of the box must be between 1 and 300 cm.")
    return weight, "x".join(f"{side:g}" for side in sides)


def _require_oms_permission(request: HttpRequest) -> None:
    if not (request.user.is_superuser or has_permission(request.user, "accounts.manage_order")):
        raise PermissionDenied("Order Manager role is required.")


@staff_member_required(view_func=None, login_url="/admin/login/")  # None: picks the stub overload
def oms_list_view(request: HttpRequest) -> HttpResponse:
    _require_oms_permission(request)

    if request.method == "POST" and request.POST.get("action") == "ship":
        order_id = int(request.POST.get("order_id", "0") or 0)
        if not all(parcel_for(get_object_or_404(Order, pk=order_id))):
            messages.error(request, NEEDS_PARCEL)
            return HttpResponseRedirect(reverse("oms-detail", args=[order_id]))
        try:
            shipment = create_shipment_for_order(order_id=order_id, actor=request.user)
            messages.success(
                request,
                (
                    f"Shipment created via {shipment.courier or 'courier'} "
                    f"(AWB: {shipment.awb_number})."
                ),
            )
        except ValidationError as exc:
            messages.error(request, exc.message)
        return HttpResponseRedirect(request.get_full_path())

    q = str(request.GET.get("q", "")).strip()
    status_filter = str(request.GET.get("status", "")).strip()

    qs = (
        Order.objects.select_related("shipping_address", "channel", "seller")
        .prefetch_related("lines")
        .all()
    )
    if status_filter:
        qs = qs.filter(status=status_filter)
    if q:
        qs = qs.filter(
            Q(order_number__icontains=q)
            | Q(customer_email__icontains=q)
            | Q(customer_name__icontains=q)
        )

    counts_raw = dict(Order.objects.values_list("status").annotate(c=Count("id")))
    counts = {
        "total": sum(counts_raw.values()),
        "paid": counts_raw.get(Order.STATUS_PAID, 0),
        "processing": counts_raw.get(Order.STATUS_PROCESSING, 0),
        "shipped": counts_raw.get(Order.STATUS_SHIPPED, 0),
        "delivered": counts_raw.get(Order.STATUS_DELIVERED, 0),
    }

    return render(
        request,
        "oms/portal.html",
        {
            "orders": qs[:100],
            "q": q,
            "status_filter": status_filter,
            "status_choices": Order.STATUS_CHOICES,
            "counts": counts,
        },
    )


@staff_member_required(view_func=None, login_url="/admin/login/")  # None: picks the stub overload
def oms_detail_view(request: HttpRequest, order_id: int) -> HttpResponse:
    _require_oms_permission(request)

    order = get_object_or_404(
        Order.objects.select_related("shipping_address", "channel", "seller").prefetch_related(
            "lines", "status_history"
        ),
        pk=order_id,
    )

    if request.method == "POST":
        action = str(request.POST.get("action", "")).strip()
        try:
            if action == "update_details":
                est_raw = str(request.POST.get("estimated_days", "")).strip()
                exp_raw = str(request.POST.get("expected_delivery_date", "")).strip()
                payload: dict[str, Any] = {
                    "customer_name": request.POST.get("customer_name", ""),
                    "estimated_days": int(est_raw) if est_raw else None,
                    "expected_delivery_date": date.fromisoformat(exp_raw) if exp_raw else None,
                }
                if getattr(order, "shipping_address", None) is not None:
                    payload["shipping_address"] = {
                        "recipient_name": request.POST.get("recipient_name", ""),
                        "phone": request.POST.get("phone", ""),
                        "line1": request.POST.get("line1", ""),
                        "line2": request.POST.get("line2", ""),
                        "city": request.POST.get("city", ""),
                        "state": request.POST.get("state", ""),
                        "pin_code": request.POST.get("pin_code", ""),
                    }
                services.update_order_details(order_id=order.pk, data=payload, actor=request.user)
                messages.success(request, f"Order {order.order_number} details updated.")

            elif action == "ship":
                weight, box = _parcel_from(request.POST)
                shipment = create_shipment_for_order(
                    order_id=order.pk, weight_grams=weight, dimensions_cm=box, actor=request.user
                )
                messages.success(
                    request,
                    f"Shipment created via {shipment.courier or 'courier'} "
                    f"(AWB: {shipment.awb_number}).",
                )

            elif action == "transition":
                to_status = str(request.POST.get("to_status", "")).strip()
                reason = (
                    str(request.POST.get("reason", "")).strip() or f"Updated via OMS to {to_status}"
                )
                if to_status == Order.STATUS_CANCELLED:
                    services.cancel_order(order.pk, actor=request.user, reason=reason)
                else:
                    services.transition(order.pk, to_status, actor=request.user, reason=reason)
                messages.success(request, f"Order status updated to {to_status}.")

        except (ValidationError, ValueError) as exc:
            msg = exc.message if isinstance(exc, ValidationError) else str(exc)
            messages.error(request, msg)

        return HttpResponseRedirect(reverse("oms-detail", args=[order.pk]))

    latest_shipment = Shipment.objects.filter(order_id=order.pk).first()
    weight_grams, box = parcel_for(order)
    length, breadth, height = (*box.split("x"), "", "", "")[:3]
    return render(
        request,
        "oms/order_detail.html",
        {
            "order": order,
            "address": getattr(order, "shipping_address", None),
            "shipment": latest_shipment,
            "weight_grams": weight_grams or "",
            "box_sides": [
                ("length_cm", "Length (cm)", length),
                ("breadth_cm", "Breadth (cm)", breadth),
                ("height_cm", "Height (cm)", height),
            ],
        },
    )

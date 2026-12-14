from typing import Any

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet
from django.http import HttpRequest
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin, ReadOnlyInlineMixin, StaffRBACMixin
from orders.models import Order, OrderAddress, OrderLine, OrderStatusHistory, SalesChannel
from orders.services import transition


def _error_text(exc: ValidationError) -> str:
    return "; ".join(exc.messages)


class OrderLineInline(ReadOnlyInlineMixin, TabularInline):
    model = OrderLine
    extra = 0


class OrderStatusHistoryInline(ReadOnlyInlineMixin, TabularInline):
    model = OrderStatusHistory
    extra = 0


class RefundDueFilter(admin.SimpleListFilter):
    title = "refund due"
    parameter_name = "refund_due"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [("yes", "Cancelled, customer not refunded yet")]

    def queryset(self, request: HttpRequest, queryset: QuerySet[Order]) -> QuerySet[Order]:
        if self.value() != "yes":
            return queryset
        from payments.models import Payment
        from payments.services import REFUNDABLE_STATUSES

        unpaid_back = Payment.objects.filter(status__in=REFUNDABLE_STATUSES).values("order_id")
        return queryset.filter(status=Order.STATUS_CANCELLED, pk__in=unpaid_back)


class ChannelFilter(admin.SimpleListFilter):
    """Unlike the built-in filter, this one also shows while there is only one channel."""

    title = "channel"
    parameter_name = "channel"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [(c.code, c.name) for c in SalesChannel.objects.all()]

    def queryset(self, request: HttpRequest, queryset: QuerySet[Order]) -> QuerySet[Order]:
        return queryset.filter(channel__code=self.value()) if self.value() else queryset


@admin.register(SalesChannel)
class SalesChannelAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_order",)
    list_display = ("code", "name", "type", "is_active")


@admin.register(Order)
class OrderAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    """Orders change only through actions that run the order rules (stock, shipment, audit)."""

    view_permissions = ("accounts.manage_order", "accounts.manage_finance")
    list_display = ("order_number", "customer_email", "channel", "status", "total_inr")
    list_filter = ("status", ChannelFilter, RefundDueFilter)
    search_fields = ("order_number", "customer_email", "lookup_token")
    inlines = [OrderLineInline, OrderStatusHistoryInline]
    actions = [
        *CSVAdminMixin.actions,
        "create_shipment_action",
        "mark_delivered_action",
        "refund_cancelled_action",
    ]

    @admin.action(
        description="Create shipment (marks the order shipped)", permissions=["manage_order"]
    )
    def create_shipment_action(self, request: HttpRequest, queryset: QuerySet[Order]) -> None:
        from shipping.services import create_shipment_for_order

        for order in queryset:
            try:
                shipment = create_shipment_for_order(order_id=order.pk, actor=request.user)
            except ValidationError as exc:
                messages.error(request, f"{order.order_number}: {_error_text(exc)}")
                continue
            messages.success(
                request,
                f"{order.order_number}: shipped via {shipment.courier or 'courier'}, "
                f"AWB {shipment.awb_number}.",
            )
            if shipment.last_error:
                messages.warning(request, f"{order.order_number}: {shipment.last_error}")

    @admin.action(description="Mark delivered", permissions=["manage_order"])
    def mark_delivered_action(self, request: HttpRequest, queryset: QuerySet[Order]) -> None:
        from shipping.models import Shipment
        from shipping.services import mark_shipment_delivered

        for order in queryset:
            if order.status != Order.STATUS_SHIPPED:
                messages.error(
                    request,
                    f"{order.order_number}: not shipped yet "
                    f"(status: {order.get_status_display()}).",
                )
                continue
            try:
                with transaction.atomic():
                    transition(
                        order.pk,
                        Order.STATUS_DELIVERED,
                        actor=request.user,
                        reason="Marked delivered in admin",
                    )
                    shipment = (
                        Shipment.objects.select_for_update()
                        .filter(order_id=order.pk)
                        .exclude(status=Shipment.STATUS_DELIVERED)
                        .first()
                    )
                    if shipment is not None:
                        mark_shipment_delivered(shipment, actor=request.user)
            except ValidationError as exc:
                messages.error(request, f"{order.order_number}: {_error_text(exc)}")
                continue
            messages.success(request, f"{order.order_number}: marked delivered.")

    @admin.action(
        description="Refund cancelled order in full (retry)", permissions=["manage_finance"]
    )
    def refund_cancelled_action(self, request: HttpRequest, queryset: QuerySet[Order]) -> None:
        """Cancelling refunds automatically; this is for when that refund did not go through."""
        from payments.services import refund_cancelled_order

        for order in queryset:
            try:
                refund = refund_cancelled_order(order_id=order.pk, actor=request.user)
            except ValidationError as exc:
                messages.error(request, f"{order.order_number}: {_error_text(exc)}")
                continue
            if refund is None:
                messages.warning(request, f"{order.order_number}: nothing left to refund.")
            else:
                messages.success(
                    request,
                    f"{order.order_number}: refund of INR {refund.amount_inr} sent to the "
                    "payment provider.",
                )


@admin.register(OrderLine)
class OrderLineAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_order", "accounts.manage_finance")
    list_display = ("order", "sku", "name", "variant_title", "quantity")
    search_fields = ("sku", "name", "order__order_number")


@admin.register(OrderAddress)
class OrderAddressAdmin(StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_order",)
    list_display = ("order", "recipient_name", "phone", "city")
    search_fields = ("order__order_number", "recipient_name", "phone", "city")


@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_order", "accounts.manage_finance")
    list_display = ("order", "from_status", "to_status", "actor_email")
    list_filter = ("to_status",)
    search_fields = ("order__order_number", "actor_email")

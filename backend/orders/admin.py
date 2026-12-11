from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils import timezone
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin, ReadOnlyInlineMixin, StaffRBACMixin
from orders.models import Order, OrderAddress, OrderLine, OrderStatusHistory
from orders.services import transition


def _error_text(exc: ValidationError) -> str:
    return "; ".join(exc.messages)


class OrderLineInline(ReadOnlyInlineMixin, TabularInline):
    model = OrderLine
    extra = 0


class OrderStatusHistoryInline(ReadOnlyInlineMixin, TabularInline):
    model = OrderStatusHistory
    extra = 0


@admin.register(Order)
class OrderAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    """Orders change only through actions that run the order rules (stock, shipment, audit)."""

    view_permissions = ("accounts.manage_order", "accounts.manage_finance")
    list_display = ("order_number", "customer_email", "status", "total_inr")
    list_filter = ("status",)
    search_fields = ("order_number", "customer_email", "lookup_token")
    inlines = [OrderLineInline, OrderStatusHistoryInline]
    actions = [*CSVAdminMixin.actions, "create_shipment_action", "mark_delivered_action"]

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

    @admin.action(description="Mark delivered", permissions=["manage_order"])
    def mark_delivered_action(self, request: HttpRequest, queryset: QuerySet[Order]) -> None:
        from shipping.models import Shipment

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
                    Shipment.objects.filter(order_id=order.pk).update(
                        status=Shipment.STATUS_DELIVERED, updated_at=timezone.now()
                    )
            except ValidationError as exc:
                messages.error(request, f"{order.order_number}: {_error_text(exc)}")
                continue
            messages.success(request, f"{order.order_number}: marked delivered.")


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

from datetime import timedelta
from typing import Any

from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin, ReadOnlyInlineMixin, StaffRBACMixin
from orders.models import (
    Order,
    OrderAddress,
    OrderLine,
    OrderNote,
    OrderStatusHistory,
    SalesChannel,
)
from orders.services import transition


def _error_text(exc: ValidationError) -> str:
    return "; ".join(exc.messages)


class OrderLineInline(ReadOnlyInlineMixin, TabularInline):
    model = OrderLine
    extra = 0


class OrderStatusHistoryInline(ReadOnlyInlineMixin, TabularInline):
    model = OrderStatusHistory
    extra = 0


class OrderNoteInline(ReadOnlyInlineMixin, TabularInline):
    model = OrderNote
    extra = 0
    verbose_name_plural = "Internal notes (add one with the list action)"


class WaitingToShipFilter(admin.SimpleListFilter):
    title = "waiting to ship"
    parameter_name = "waiting"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [("yes", "Paid, not shipped"), ("late", "Paid, not shipped for over 2 days")]

    def queryset(self, request: HttpRequest, queryset: QuerySet[Order]) -> QuerySet[Order]:
        if self.value() not in ("yes", "late"):
            return queryset
        waiting = queryset.filter(status__in=(Order.STATUS_PAID, Order.STATUS_PROCESSING))
        if self.value() == "late":
            waiting = waiting.filter(created_at__lt=timezone.now() - timedelta(days=2))
        return waiting


class OrderNoteForm(forms.Form):
    body = forms.CharField(
        label="Note for staff (the customer never sees it)",
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 4, "style": "width: 100%;"}),
    )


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


class CompanyPaymentFilter(admin.SimpleListFilter):
    title = "company payment"
    parameter_name = "company_payment"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [("credit", "On credit, not paid yet"), ("prepaid", "Prepaid, not paid yet")]

    def queryset(self, request: HttpRequest, queryset: QuerySet[Order]) -> QuerySet[Order]:
        if self.value() not in ("credit", "prepaid"):
            return queryset
        from b2b.services import company_order_ids
        from payments.services import paid_order_ids

        return queryset.filter(
            pk__in=company_order_ids(on_credit=self.value() == "credit")
        ).exclude(Q(status=Order.STATUS_CANCELLED) | Q(pk__in=paid_order_ids()))


class BankPaymentForm(forms.Form):
    reference = forms.CharField(label="Bank reference (UTR)", max_length=128)
    received_on = forms.DateField(
        label="Received on", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )


class BankRefundForm(forms.Form):
    reference = forms.CharField(label="Bank reference (UTR) of the money paid back", max_length=100)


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
    list_filter = (
        "status",
        WaitingToShipFilter,
        ChannelFilter,
        CompanyPaymentFilter,
        RefundDueFilter,
    )
    search_fields = (
        "order_number",
        "customer_email",
        "customer_name",
        "lookup_token",
        "lines__sku",
        "shipping_address__phone",
        "shipping_address__recipient_name",
        "shipping_address__pin_code",
    )
    inlines = [OrderLineInline, OrderNoteInline, OrderStatusHistoryInline]
    actions = [
        *CSVAdminMixin.actions,
        "create_shipment_action",
        "mark_delivered_action",
        "record_bank_payment_action",
        "refund_cancelled_action",
        "record_bank_refund_action",
        "add_note_action",
    ]

    @admin.action(description="Add an internal note", permissions=["manage_order"])
    def add_note_action(
        self, request: HttpRequest, queryset: QuerySet[Order]
    ) -> HttpResponse | None:
        from orders.services import add_order_note

        selected = request.POST.getlist(ACTION_CHECKBOX_NAME)
        order = self.get_queryset(request).filter(pk__in=selected).first()
        if len(selected) != 1 or order is None:
            messages.error(request, "Select a single order to add a note to.")
            return None
        form = OrderNoteForm(request.POST if request.POST.get("apply") else None)
        if form.is_valid():
            add_order_note(order_id=order.pk, body=form.cleaned_data["body"], actor=request.user)
            messages.success(request, f"{order.order_number}: note saved.")
            return None
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "order": order,
            "form": form,
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
            "title": f"Add a note to {order.order_number}",
        }
        return TemplateResponse(request, "admin/orders/add_note.html", context)

    @admin.action(
        description="Create shipment (marks the order shipped)", permissions=["manage_order"]
    )
    def create_shipment_action(self, request: HttpRequest, queryset: QuerySet[Order]) -> None:
        from orders.oms import NEEDS_PARCEL
        from shipping.services import create_shipment_for_order, parcel_for

        for order in queryset:
            if not all(parcel_for(order)):
                messages.error(
                    request,
                    format_html(
                        '{}: {} <a href="{}">Open the order in the OMS</a>',
                        order.order_number,
                        NEEDS_PARCEL,
                        reverse("oms-detail", args=[order.pk]),
                    ),
                )
                continue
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
        description="Record bank payment of a company order", permissions=["manage_finance"]
    )
    def record_bank_payment_action(
        self, request: HttpRequest, queryset: QuerySet[Order]
    ) -> HttpResponse | None:
        from payments.services import record_bank_payment

        selected = request.POST.getlist(ACTION_CHECKBOX_NAME)
        order = self.get_queryset(request).filter(pk__in=selected).first()
        if len(selected) != 1 or order is None:
            messages.error(request, "Select a single order to record a payment for.")
            return None
        form = BankPaymentForm(
            request.POST if request.POST.get("apply") else None,
            initial={"received_on": timezone.localdate()},
        )
        if form.is_valid():
            try:
                payment = record_bank_payment(
                    order_id=order.pk, actor=request.user, **form.cleaned_data
                )
            except ValidationError as exc:
                messages.error(request, f"{order.order_number}: {_error_text(exc)}")
                return None
            messages.success(
                request, f"{order.order_number}: payment of INR {payment.amount_inr} recorded."
            )
            return None
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "order": order,
            "form": form,
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
            "title": f"Record the payment of {order.order_number}",
        }
        return TemplateResponse(request, "admin/orders/record_bank_payment.html", context)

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


    @admin.action(
        description="Record bank refund of a cancelled company order",
        permissions=["manage_finance"],
    )
    def record_bank_refund_action(
        self, request: HttpRequest, queryset: QuerySet[Order]
    ) -> HttpResponse | None:
        """Company orders paid by bank are paid back by bank; this records it with a credit note."""
        from payments.services import amount_left_to_refund, paid_by_bank, refund_cancelled_order

        selected = request.POST.getlist(ACTION_CHECKBOX_NAME)
        order = self.get_queryset(request).filter(pk__in=selected).first()
        if len(selected) != 1 or order is None:
            messages.error(request, "Select a single order to record a refund for.")
            return None
        if not paid_by_bank(order.pk):
            messages.error(
                request,
                f"{order.order_number}: not paid by bank transfer. Use "
                "*Refund cancelled order in full*.",
            )
            return None
        form = BankRefundForm(request.POST if request.POST.get("apply") else None)
        if form.is_valid():
            try:
                refund = refund_cancelled_order(
                    order_id=order.pk,
                    actor=request.user,
                    bank_reference=form.cleaned_data["reference"],
                )
            except ValidationError as exc:
                messages.error(request, f"{order.order_number}: {_error_text(exc)}")
                return None
            if refund is None:
                messages.warning(request, f"{order.order_number}: nothing left to refund.")
            else:
                messages.success(
                    request,
                    f"{order.order_number}: bank refund of INR {refund.amount_inr} recorded, "
                    "credit note issued.",
                )
            return None
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "order": order,
            "amount": amount_left_to_refund(order.pk),
            "form": form,
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
            "title": f"Record the bank refund of {order.order_number}",
        }
        return TemplateResponse(request, "admin/orders/record_bank_refund.html", context)


@admin.register(OrderLine)
class OrderLineAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_order", "accounts.manage_finance")
    list_display = ("order", "sku", "name", "variant_title", "personal_text", "quantity")
    search_fields = ("sku", "name", "personal_text", "order__order_number")


@admin.register(OrderNote)
class OrderNoteAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_order", "accounts.manage_finance")
    list_display = ("order", "body", "author_email")
    list_select_related = ("order",)
    search_fields = ("order__order_number", "body", "author_email")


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

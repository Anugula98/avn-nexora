from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import CSVAdminMixin
from orders.models import Order, OrderAddress, OrderLine, OrderStatusHistory


class OrderLineInline(TabularInline):
    model = OrderLine
    extra = 0


class OrderStatusHistoryInline(TabularInline):
    model = OrderStatusHistory
    extra = 0


@admin.register(Order)
class OrderAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("order_number", "customer_email", "status", "subtotal_inr")
    list_filter = ("status",)
    search_fields = ("order_number", "customer_email", "lookup_token")
    inlines = [OrderLineInline, OrderStatusHistoryInline]


@admin.register(OrderLine)
class OrderLineAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("order", "sku", "name", "variant_title", "quantity")
    search_fields = ("sku", "name", "order__order_number")


@admin.register(OrderAddress)
class OrderAddressAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("order", "recipient_name", "phone", "city")
    search_fields = ("order__order_number", "recipient_name", "phone", "city")


@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("order", "from_status", "to_status", "actor_email")
    list_filter = ("to_status",)
    search_fields = ("order__order_number", "actor_email")

from django.contrib import admin
from unfold.admin import ModelAdmin

from promotions.models import Coupon, CouponRedemption


@admin.register(Coupon)
class CouponAdmin(ModelAdmin):
    list_display = (
        "code",
        "discount_type",
        "value",
        "valid_from",
        "valid_until",
        "min_cart_value_inr",
    )
    list_filter = ("discount_type",)
    search_fields = ("code",)


@admin.register(CouponRedemption)
class CouponRedemptionAdmin(ModelAdmin):
    list_display = ("coupon", "order_id", "customer_email", "discount_inr", "status")
    list_filter = ("status",)
    search_fields = ("coupon__code", "customer_email")

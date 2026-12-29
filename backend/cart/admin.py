from django.contrib import admin
from unfold.admin import ModelAdmin

from cart.models import Cart, CartItem, WishlistItem
from common.admin_mixins import CSVAdminMixin


@admin.register(Cart)
class CartAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("id", "user_id", "session_key", "updated_at")
    search_fields = ("session_key",)


@admin.register(CartItem)
class CartItemAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "cart", "variant_id", "personal_text", "quantity", "unit_price_snapshot", "updated_at",
    )


@admin.register(WishlistItem)
class WishlistItemAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("user_id", "variant_id", "created_at")

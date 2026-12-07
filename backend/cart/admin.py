from django.contrib import admin
from unfold.admin import ModelAdmin

from cart.models import Cart, CartItem, WishlistItem


@admin.register(Cart)
class CartAdmin(ModelAdmin):
    list_display = ("id", "user_id", "session_key", "updated_at")
    search_fields = ("session_key",)


@admin.register(CartItem)
class CartItemAdmin(ModelAdmin):
    list_display = ("cart", "variant_id", "quantity", "unit_price_snapshot", "updated_at")


@admin.register(WishlistItem)
class WishlistItemAdmin(ModelAdmin):
    list_display = ("user_id", "variant_id", "created_at")

from django.urls import path

from cart import views

urlpatterns = [
    path("cart/", views.CartView.as_view(), name="cart-detail"),
    path("cart/badges/", views.CartBadgeView.as_view(), name="cart-badges"),
    path("cart/items/", views.CartItemAddUpdateView.as_view(), name="cart-item-add"),
    path("cart/items/<int:variant_id>/", views.CartItemDeleteView.as_view(), name="cart-item-del"),
    path(
        "cart/items/<int:variant_id>/save/",
        views.CartItemSaveForLaterView.as_view(), name="cart-item-save",
    ),
    path("wishlist/", views.WishlistListCreateView.as_view(), name="wishlist-list"),
    path("wishlist/<int:variant_id>/", views.WishlistDeleteView.as_view(), name="wishlist-del"),
]

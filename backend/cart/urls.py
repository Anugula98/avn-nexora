from django.urls import path

from cart import views

urlpatterns = [
    path("cart/", views.CartView.as_view(), name="cart-detail"),
    path("cart/items/", views.CartItemAddUpdateView.as_view(), name="cart-item-add"),
    path("cart/items/<int:variant_id>/", views.CartItemDeleteView.as_view(), name="cart-item-del"),
    path("wishlist/", views.WishlistListCreateView.as_view(), name="wishlist-list"),
    path("wishlist/<int:variant_id>/", views.WishlistDeleteView.as_view(), name="wishlist-del"),
]

from django.urls import path

from reviews import views

urlpatterns = [
    path(
        "catalog/products/<slug:slug>/reviews/",
        views.ProductReviewListCreateView.as_view(),
        name="product-reviews",
    ),
    path(
        "catalog/products/<slug:slug>/reviews/mine/",
        views.MyProductReviewView.as_view(),
        name="my-product-review",
    ),
    path(
        "catalog/products/<slug:slug>/questions/",
        views.ProductQuestionListCreateView.as_view(),
        name="product-questions",
    ),
]

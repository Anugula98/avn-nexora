from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Product
from catalog.services import public_products
from common.ratelimit import is_rate_limited
from reviews import services
from reviews.models import ModerationStatus, ProductQuestion, ProductReview
from reviews.serializers import (
    MyReviewSerializer,
    PublicQuestionSerializer,
    PublicReviewSerializer,
    QuestionInputSerializer,
    QuestionListSerializer,
    ReviewInputSerializer,
    ReviewListSerializer,
    SavedForModerationSerializer,
)

PAGE_SIZE = 10
PAGE = OpenApiParameter("page", int, required=False)


def _product(slug: str) -> Product:
    product: Product = get_object_or_404(public_products(), slug=slug)
    return product


def _page(request: Request, rows: Any) -> tuple[dict[str, int], Any]:
    page = Paginator(rows, PAGE_SIZE).get_page(request.query_params.get("page"))
    return {"page": page.number, "pages": page.paginator.num_pages}, page.object_list


def _too_many(request: Request, scope: str) -> Response | None:
    if not is_rate_limited(scope, str(request.user.pk), limit=20, window_seconds=3600):
        return None
    return Response(
        {"detail": "Too many requests. Please try again later."},
        status=status.HTTP_429_TOO_MANY_REQUESTS,
    )


class ProductReviewListCreateView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]

    @extend_schema(parameters=[PAGE], responses=ReviewListSerializer)
    def get(self, request: Request, slug: str) -> Response:
        product = _product(slug)
        rows = ProductReview.objects.filter(product=product, status=ModerationStatus.PUBLISHED)
        page, shown = _page(request, rows)
        return Response(
            {
                "summary": services.rating_summary(product),
                **page,
                "results": PublicReviewSerializer(shown, many=True).data,
            }
        )

    @extend_schema(request=ReviewInputSerializer, responses={201: SavedForModerationSerializer})
    def post(self, request: Request, slug: str) -> Response:
        product = _product(slug)
        serializer = ReviewInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if refused := _too_many(request, "product_review"):
            return refused
        try:
            review = services.submit_review(
                user=request.user, product=product, **serializer.validated_data
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"status": review.status}, status=status.HTTP_201_CREATED)


class MyProductReviewView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MyReviewSerializer)
    def get(self, request: Request, slug: str) -> Response:
        product = _product(slug)
        review = ProductReview.objects.filter(
            product=product, customer_id=request.user.pk
        ).first()
        data = {"can_review": services.can_review(request.user, product), "review": review}
        return Response(MyReviewSerializer(data).data)


class ProductQuestionListCreateView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]

    @extend_schema(parameters=[PAGE], responses=QuestionListSerializer)
    def get(self, request: Request, slug: str) -> Response:
        rows = ProductQuestion.objects.filter(
            product=_product(slug), status=ModerationStatus.PUBLISHED
        )
        page, shown = _page(request, rows)
        return Response({**page, "results": PublicQuestionSerializer(shown, many=True).data})

    @extend_schema(request=QuestionInputSerializer, responses={201: SavedForModerationSerializer})
    def post(self, request: Request, slug: str) -> Response:
        product = _product(slug)
        serializer = QuestionInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if refused := _too_many(request, "product_question"):
            return refused
        try:
            question = services.ask_question(
                user=request.user, product=product, **serializer.validated_data
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"status": question.status}, status=status.HTTP_201_CREATED)

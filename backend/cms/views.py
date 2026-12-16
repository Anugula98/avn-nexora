from __future__ import annotations

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from audit.services import record_audit_event
from cms.models import Banner, BlogPost, NavigationItem, Page, RedirectRule
from cms.policy_values import fill_policy_values
from cms.serializers import (
    BannerSerializer,
    BlogPostSerializer,
    NavigationItemSerializer,
    PageSerializer,
    RedirectRuleSerializer,
)
from cms.services import (
    build_page_structured_data,
    build_sitemap_entries,
    get_active_banners,
    get_public_blog_post,
    get_public_page,
    publish_blog_post,
    publish_page,
    resolve_redirect,
    seed_default_legal_pages,
)


class PublicBannerListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=BannerSerializer(many=True))
    def get(self, request: Request) -> Response:
        banners = get_active_banners(placement=request.query_params.get("placement", ""))
        return Response(BannerSerializer(banners, many=True).data, status=status.HTTP_200_OK)


class PublicNavigationListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=NavigationItemSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = NavigationItem.objects.filter(is_published=True)
        if loc := request.query_params.get("location"):
            qs = qs.filter(location=loc)
        return Response(NavigationItemSerializer(qs, many=True).data, status=status.HTTP_200_OK)


class PublicPageDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, slug: str) -> Response:
        get_object_or_404(Page, slug=slug)
        preview = request.query_params.get("preview") == "true"
        try:
            page = get_public_page(slug=slug, preview=preview, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        data = dict(PageSerializer(page).data)
        data["body"] = fill_policy_values(page.body)
        site_url = getattr(settings, "PUBLIC_SITE_URL", "http://localhost")
        data["structured_data"] = build_page_structured_data(page=page, site_url=site_url)
        return Response(data, status=status.HTTP_200_OK)


class PublicLegalListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=PageSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = Page.objects.filter(page_type=Page.TYPE_LEGAL, status=Page.STATUS_PUBLISHED)
        pages = [
            {**page, "body": fill_policy_values(page["body"])}
            for page in PageSerializer(qs, many=True).data
        ]
        return Response(pages, status=status.HTTP_200_OK)


class PublicBlogListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=BlogPostSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = BlogPost.objects.filter(status=BlogPost.STATUS_PUBLISHED)
        return Response(BlogPostSerializer(qs, many=True).data, status=status.HTTP_200_OK)


class PublicBlogDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=BlogPostSerializer)
    def get(self, request: Request, slug: str) -> Response:
        get_object_or_404(BlogPost, slug=slug)
        preview = request.query_params.get("preview") == "true"
        try:
            post = get_public_blog_post(slug=slug, preview=preview, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(BlogPostSerializer(post).data, status=status.HTTP_200_OK)


class PublicSitemapView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response({"entries": build_sitemap_entries()}, status=status.HTTP_200_OK)


class PublicRedirectResolveView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        rule = resolve_redirect(path=request.query_params.get("path", "/"))
        if rule is None:
            return Response({"match": None}, status=status.HTTP_200_OK)
        return Response({"match": RedirectRuleSerializer(rule).data}, status=status.HTTP_200_OK)


class AdminPageListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(responses=PageSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            PageSerializer(Page.objects.all(), many=True).data, status=status.HTTP_200_OK
        )

    @extend_schema(request=PageSerializer, responses={201: PageSerializer})
    @transaction.atomic
    def post(self, request: Request) -> Response:
        serializer = PageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        page = serializer.save()
        record_audit_event(
            action="create_page",
            model_name="cms.Page",
            object_id=str(page.id),
            actor=request.user,
            new_values={"slug": page.slug, "status": page.status},
        )
        return Response(PageSerializer(page).data, status=status.HTTP_201_CREATED)


class AdminPageDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(request=PageSerializer, responses=PageSerializer)
    @transaction.atomic
    def patch(self, request: Request, page_id: str) -> Response:
        page = get_object_or_404(Page, id=page_id)
        serializer = PageSerializer(page, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        record_audit_event(
            action="update_page",
            model_name="cms.Page",
            object_id=str(updated.id),
            actor=request.user,
            new_values={"slug": updated.slug, "status": updated.status},
        )
        return Response(PageSerializer(updated).data, status=status.HTTP_200_OK)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, page_id: str) -> Response:
        page = get_object_or_404(Page, id=page_id)
        page.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminPagePublishView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=PageSerializer)
    def post(self, request: Request, page_id: str) -> Response:
        page = get_object_or_404(Page, id=page_id)
        published = publish_page(page=page, actor=request.user)
        return Response(PageSerializer(published).data, status=status.HTTP_200_OK)


class AdminBlogListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(responses=BlogPostSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            BlogPostSerializer(BlogPost.objects.all(), many=True).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=BlogPostSerializer, responses={201: BlogPostSerializer})
    def post(self, request: Request) -> Response:
        serializer = BlogPostSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = serializer.save(author=request.user)
        return Response(BlogPostSerializer(post).data, status=status.HTTP_201_CREATED)


class AdminBlogPublishView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=BlogPostSerializer)
    def post(self, request: Request, post_id: str) -> Response:
        post = get_object_or_404(BlogPost, id=post_id)
        published = publish_blog_post(post=post, actor=request.user)
        return Response(BlogPostSerializer(published).data, status=status.HTTP_200_OK)


class AdminBannerListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(responses=BannerSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            BannerSerializer(Banner.objects.all(), many=True).data, status=status.HTTP_200_OK
        )

    @extend_schema(request=BannerSerializer, responses={201: BannerSerializer})
    def post(self, request: Request) -> Response:
        serializer = BannerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        banner = serializer.save()
        return Response(BannerSerializer(banner).data, status=status.HTTP_201_CREATED)


class AdminNavigationListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(responses=NavigationItemSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            NavigationItemSerializer(NavigationItem.objects.all(), many=True).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=NavigationItemSerializer, responses={201: NavigationItemSerializer})
    def post(self, request: Request) -> Response:
        serializer = NavigationItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = serializer.save()
        return Response(NavigationItemSerializer(item).data, status=status.HTTP_201_CREATED)


class AdminRedirectListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(responses=RedirectRuleSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            RedirectRuleSerializer(RedirectRule.objects.all(), many=True).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=RedirectRuleSerializer, responses={201: RedirectRuleSerializer})
    def post(self, request: Request) -> Response:
        serializer = RedirectRuleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rule = serializer.save()
        return Response(RedirectRuleSerializer(rule).data, status=status.HTTP_201_CREATED)


class AdminSeedLegalPagesView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=PageSerializer(many=True))
    def post(self, request: Request) -> Response:
        pages = seed_default_legal_pages(actor=request.user)
        return Response(PageSerializer(pages, many=True).data, status=status.HTTP_200_OK)

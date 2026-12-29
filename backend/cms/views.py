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

from accounts.rbac import RBACPermission, has_permission
from audit.services import record_audit_event
from checkout.sellers import seller_information
from cms.models import AboutSettings, Banner, BlogPost, NavigationItem, Page, RedirectRule
from cms.policy_values import fill_policy_values, policy_values
from cms.serializers import (
    AboutSettingsSerializer,
    BannerSerializer,
    BlogPostSerializer,
    ContactInquirySerializer,
    NavigationItemSerializer,
    PageSerializer,
    RedirectRuleSerializer,
    SellerInformationSerializer,
)
from cms.services import (
    build_page_structured_data,
    build_sitemap_entries,
    get_about_payload,
    get_active_banners,
    get_public_blog_post,
    get_public_page,
    publish_blog_post,
    publish_page,
    resolve_redirect,
    seed_default_legal_pages,
)
from cms.wagtail_pages import policy_page, policy_pages, policy_payload
from common.ratelimit import get_client_ip, is_rate_limited
from support.models import SupportTicket
from support.services import create_ticket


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
        preview = request.query_params.get("preview") == "true"
        site_url = settings.FRONTEND_URL
        if policy := policy_page(slug):
            if policy.live or (preview and has_permission(request.user, "accounts.manage_content")):
                return Response(policy_payload(policy, site_url=site_url))
            return Response(
                {"detail": "This page is not published."}, status=status.HTTP_403_FORBIDDEN
            )
        get_object_or_404(Page, slug=slug)
        try:
            page = get_public_page(slug=slug, preview=preview, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        data = dict(PageSerializer(page).data)
        data["body"] = fill_policy_values(page.body)
        data["structured_data"] = build_page_structured_data(page=page, site_url=site_url)
        return Response(data, status=status.HTTP_200_OK)


class PublicLegalListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=PageSerializer(many=True))
    def get(self, request: Request) -> Response:
        in_wagtail = policy_pages()
        qs = Page.objects.filter(
            page_type=Page.TYPE_LEGAL, status=Page.STATUS_PUBLISHED
        ).exclude(slug__in=[page.slug for page in in_wagtail])
        values = policy_values()
        pages = [policy_payload(page, values=values) for page in in_wagtail if page.live] + [
            {**page, "body": fill_policy_values(page["body"], values=values)}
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


class PublicAboutView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response(
            get_about_payload(site_url=settings.FRONTEND_URL), status=status.HTTP_200_OK
        )


class PublicSellerInformationView(APIView):
    """Who sells: for the Seller information page. Holds nothing that is not public."""

    permission_classes = [AllowAny]

    @extend_schema(responses=SellerInformationSerializer)
    def get(self, request: Request) -> Response:
        data = SellerInformationSerializer(seller_information()).data
        return Response(data, status=status.HTTP_200_OK)


class PublicContactInquiryView(APIView):
    permission_classes = [AllowAny]

    _TOPIC_TO_CATEGORY = {
        ContactInquirySerializer.TOPIC_GENERAL: SupportTicket.CAT_PRODUCT,
        ContactInquirySerializer.TOPIC_CUSTOM_PRINT: SupportTicket.CAT_TECHNICAL,
        ContactInquirySerializer.TOPIC_B2B: SupportTicket.CAT_ORDER,
        ContactInquirySerializer.TOPIC_SUPPORT: SupportTicket.CAT_TECHNICAL,
    }

    @extend_schema(request=ContactInquirySerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        if is_rate_limited("contact_inquiry", get_client_ip(request), limit=5, window_seconds=300):
            return Response(
                {"detail": "Too many inquiries submitted. Please try again in a few minutes."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        serializer = ContactInquirySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        topic_labels = dict(ContactInquirySerializer.TOPIC_CHOICES)
        topic_label = topic_labels.get(data["topic"], "General Inquiry")
        phone_line = f"\nPhone: {data['phone'].strip()}" if data.get("phone", "").strip() else ""
        full_body = (
            f"From: {data['name']} <{data['email']}>{phone_line}\n"
            f"Topic: {topic_label}\n\n"
            f"{data['message']}"
        )

        ticket = create_ticket(
            customer=request.user if request.user.is_authenticated else None,
            customer_email=data["email"],
            subject=f"[{topic_label}] {data['subject']}"[:200],
            category=self._TOPIC_TO_CATEGORY.get(data["topic"], SupportTicket.CAT_PRODUCT),
            body=full_body,
        )
        return Response(
            {
                "ticket_number": ticket.ticket_number,
                "status": ticket.status,
                "message": "Thank you for reaching out. Our team has received your inquiry.",
            },
            status=status.HTTP_201_CREATED,
        )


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


class AdminAboutSettingsView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(responses=AboutSettingsSerializer)
    def get(self, request: Request) -> Response:
        obj = AboutSettings.objects.order_by("-updated_at").first()
        if obj is None:
            obj = AboutSettings.objects.create()
        return Response(AboutSettingsSerializer(obj).data, status=status.HTTP_200_OK)

    @extend_schema(request=AboutSettingsSerializer, responses=AboutSettingsSerializer)
    @transaction.atomic
    def put(self, request: Request) -> Response:
        obj = AboutSettings.objects.order_by("-updated_at").first()
        serializer = AboutSettingsSerializer(obj, data=request.data)
        serializer.is_valid(raise_exception=True)
        saved = serializer.save()
        record_audit_event(
            action="update_about_settings",
            model_name="cms.AboutSettings",
            object_id=str(saved.id),
            actor=request.user,
            new_values={"title": saved.title},
        )
        return Response(AboutSettingsSerializer(saved).data, status=status.HTTP_200_OK)

    @extend_schema(request=AboutSettingsSerializer, responses=AboutSettingsSerializer)
    @transaction.atomic
    def patch(self, request: Request) -> Response:
        obj = AboutSettings.objects.order_by("-updated_at").first()
        serializer = AboutSettingsSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        saved = serializer.save()
        record_audit_event(
            action="update_about_settings",
            model_name="cms.AboutSettings",
            object_id=str(saved.id),
            actor=request.user,
            new_values={"title": saved.title},
        )
        return Response(AboutSettingsSerializer(saved).data, status=status.HTTP_200_OK)

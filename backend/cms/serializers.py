from __future__ import annotations

from rest_framework import serializers

from cms.models import Banner, BlogPost, NavigationItem, Page, RedirectRule


class BannerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Banner
        fields = [
            "id",
            "title",
            "subtitle",
            "image_url",
            "link_url",
            "cta_label",
            "placement",
            "sort_order",
            "is_published",
            "starts_at",
            "ends_at",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_link_url(self, value: str) -> str:
        lowered = value.strip().lower()
        if lowered.startswith(("javascript:", "data:", "vbscript:")):
            raise serializers.ValidationError("Unsafe URL scheme is not allowed.")
        return value

    def validate_image_url(self, value: str) -> str:
        lowered = value.strip().lower()
        if lowered.startswith(("javascript:", "data:", "vbscript:")):
            raise serializers.ValidationError("Unsafe URL scheme is not allowed.")
        return value


class NavigationItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = NavigationItem
        fields = ["id", "label", "href", "location", "parent", "sort_order", "is_published"]
        read_only_fields = ["id"]


class PageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Page
        fields = [
            "id",
            "title",
            "slug",
            "page_type",
            "body",
            "status",
            "seo_title",
            "seo_description",
            "canonical_url",
            "requires_professional_review",
            "review_disclaimer",
            "published_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "published_at", "created_at", "updated_at"]


class BlogPostSerializer(serializers.ModelSerializer):
    class Meta:
        model = BlogPost
        fields = [
            "id",
            "title",
            "slug",
            "excerpt",
            "body",
            "author",
            "status",
            "seo_title",
            "seo_description",
            "canonical_url",
            "published_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "author", "published_at", "created_at", "updated_at"]


class RedirectRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = RedirectRule
        fields = ["id", "source_path", "target_path", "status_code", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_target_path(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith("/") or cleaned.startswith("//"):
            raise serializers.ValidationError(
                "Redirect target_path must be a relative path starting with '/'."
            )
        return cleaned

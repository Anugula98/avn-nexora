from __future__ import annotations

from rest_framework import serializers

from cms.models import AboutSettings, Banner, BlogPost, NavigationItem, Page, RedirectRule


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


class ContactInquirySerializer(serializers.Serializer):
    TOPIC_GENERAL = "general"
    TOPIC_CUSTOM_PRINT = "custom_print"
    TOPIC_B2B = "b2b"
    TOPIC_SUPPORT = "support"
    TOPIC_CHOICES = [
        (TOPIC_GENERAL, "General Inquiry"),
        (TOPIC_CUSTOM_PRINT, "Custom 3D Printing"),
        (TOPIC_B2B, "Corporate / B2B"),
        (TOPIC_SUPPORT, "Technical Support"),
    ]

    name = serializers.CharField(max_length=120)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    topic = serializers.ChoiceField(choices=TOPIC_CHOICES, default=TOPIC_GENERAL)
    subject = serializers.CharField(max_length=160)
    message = serializers.CharField(max_length=4000)

    def validate_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Name is required.")
        return cleaned

    def validate_subject(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Subject is required.")
        return cleaned

    def validate_message(self, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise serializers.ValidationError("Please enter at least 10 characters.")
        return cleaned


class AboutSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = AboutSettings
        fields = [
            "id",
            "title",
            "tagline",
            "subtitle",
            "story",
            "contact_email",
            "contact_phone",
            "contact_city",
            "contact_address",
            "gstin",
            "support_hours",
            "social_links",
            "capabilities",
            "highlights",
            "seo_title",
            "seo_description",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]


class SellerInformationSerializer(serializers.Serializer):
    """Empty texts are details that staff have not filled in, or chose not to show."""

    company_name = serializers.CharField()
    legal_name = serializers.CharField(allow_blank=True)
    address = serializers.CharField(allow_blank=True)
    state = serializers.CharField(allow_blank=True)
    email = serializers.CharField(allow_blank=True)
    phone = serializers.CharField(allow_blank=True)
    support_hours = serializers.CharField(allow_blank=True)
    gst_registered = serializers.BooleanField()
    gstin = serializers.CharField(allow_blank=True)
    complaints_name = serializers.CharField(allow_blank=True)
    complaints_email = serializers.CharField(allow_blank=True)

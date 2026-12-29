from typing import Any

from django.contrib import admin, messages
from django.http import HttpRequest
from unfold.admin import ModelAdmin

from checkout.models import Seller
from checkout.sellers import legal_name_warnings
from cms.models import AboutSettings, Banner, BlogPost, NavigationItem, Page, RedirectRule
from common.admin_mixins import CSVAdminMixin


@admin.register(Banner)
class BannerAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("title", "placement", "sort_order", "is_published")
    list_filter = ("placement", "is_published")


@admin.register(NavigationItem)
class NavigationItemAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("label", "href", "location", "sort_order", "is_published")
    list_editable = ("sort_order", "is_published")
    search_fields = ("label", "href")
    list_filter = ("location", "is_published")


@admin.register(Page)
class PageAdmin(CSVAdminMixin, ModelAdmin):
    csv_match_field = "slug"  # importing a page again replaces it
    list_display = ("title", "slug", "page_type", "status", "requires_professional_review")
    list_filter = ("page_type", "status", "requires_professional_review")
    search_fields = ("title", "slug", "body")
    prepopulated_fields = {"slug": ("title",)}

    def save_model(self, request: HttpRequest, obj: Page, form: Any, change: bool) -> None:
        super().save_model(request, obj, form, change)
        texts = {
            Seller.PLACE_POLICIES: [obj.body],
            None: [obj.title, obj.seo_title, obj.seo_description],
        }
        for warning in legal_name_warnings(texts):
            messages.warning(request, warning)


@admin.register(BlogPost)
class BlogPostAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("title", "slug", "status", "published_at")
    list_filter = ("status",)
    search_fields = ("title", "slug")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(RedirectRule)
class RedirectRuleAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("source_path", "target_path", "status_code", "is_active")
    list_editable = ("is_active",)
    search_fields = ("source_path", "target_path")
    list_filter = ("status_code", "is_active")


@admin.register(AboutSettings)
class AboutSettingsAdmin(CSVAdminMixin, ModelAdmin):
    csv_match_field = "title"
    list_display = ("title", "updated_at")
    search_fields = ("title",)
    #: Asked elsewhere now: the seller (Dashboard > Seller > Edit) and, for the social pages,
    #: CMS & Content > WhatsApp and social media.
    exclude = (
        "contact_email",
        "contact_phone",
        "contact_city",
        "contact_address",
        "gstin",
        "support_hours",
        "social_links",
    )

    def save_model(self, request: HttpRequest, obj: AboutSettings, form: Any, change: bool) -> None:
        super().save_model(request, obj, form, change)
        texts = [value for value in form.cleaned_data.values() if isinstance(value, str)]
        for warning in legal_name_warnings({Seller.PLACE_ABOUT: texts}):
            messages.warning(request, warning)

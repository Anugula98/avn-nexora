from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class Banner(models.Model):
    """Promotional or hero banner editable without a deployment."""

    PLACEMENT_HERO = "hero"
    PLACEMENT_PROMO_BAR = "promo_bar"
    PLACEMENT_CATEGORY = "category"
    PLACEMENT_CHOICES = [
        (PLACEMENT_HERO, "Hero"),
        (PLACEMENT_PROMO_BAR, "Promo Bar"),
        (PLACEMENT_CATEGORY, "Category"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    subtitle = models.CharField(max_length=300, blank=True, default="")
    image_url = models.CharField(max_length=500, blank=True, default="")
    link_url = models.CharField(max_length=500, blank=True, default="")
    cta_label = models.CharField(max_length=80, blank=True, default="")
    placement = models.CharField(
        max_length=24, choices=PLACEMENT_CHOICES, default=PLACEMENT_HERO, db_index=True
    )
    sort_order = models.PositiveIntegerField(default=0)
    is_published = models.BooleanField(default=False, db_index=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.placement})"


class NavigationItem(models.Model):
    """Editable header, footer, or mega-menu navigation item."""

    LOC_HEADER = "header"
    LOC_FOOTER = "footer"
    LOC_MEGA_MENU = "mega_menu"
    LOCATION_CHOICES = [
        (LOC_HEADER, "Header"),
        (LOC_FOOTER, "Footer"),
        (LOC_MEGA_MENU, "Mega Menu"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    label = models.CharField(max_length=100)
    href = models.CharField(max_length=300)
    location = models.CharField(
        max_length=24, choices=LOCATION_CHOICES, default=LOC_HEADER, db_index=True
    )
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="children",
    )
    sort_order = models.PositiveIntegerField(default=0)
    is_published = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["location", "sort_order", "label"]

    def __str__(self) -> str:
        return f"{self.label} ({self.location})"


class Page(models.Model):
    """Editable landing or legal page with SEO metadata and previewable draft state."""

    TYPE_LANDING = "landing"
    TYPE_LEGAL = "legal"
    PAGE_TYPE_CHOICES = [
        (TYPE_LANDING, "Landing Page"),
        (TYPE_LEGAL, "Legal Page"),
    ]

    STATUS_DRAFT = "draft"
    STATUS_PUBLISHED = "published"
    STATUS_ARCHIVED = "archived"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_PUBLISHED, "Published"),
        (STATUS_ARCHIVED, "Archived"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    page_type = models.CharField(
        max_length=24, choices=PAGE_TYPE_CHOICES, default=TYPE_LANDING, db_index=True
    )
    body = models.TextField()
    status = models.CharField(
        max_length=24, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True
    )
    seo_title = models.CharField(max_length=200, blank=True, default="")
    seo_description = models.CharField(max_length=320, blank=True, default="")
    canonical_url = models.CharField(max_length=500, blank=True, default="")
    requires_professional_review = models.BooleanField(default=False)
    review_disclaimer = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="published_cms_pages",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"


class BlogPost(models.Model):
    """Editable blog article with SEO metadata."""

    STATUS_DRAFT = "draft"
    STATUS_PUBLISHED = "published"
    STATUS_ARCHIVED = "archived"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_PUBLISHED, "Published"),
        (STATUS_ARCHIVED, "Archived"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    excerpt = models.CharField(max_length=400, blank=True, default="")
    body = models.TextField()
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cms_blog_posts",
    )
    status = models.CharField(
        max_length=24, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True
    )
    seo_title = models.CharField(max_length=200, blank=True, default="")
    seo_description = models.CharField(max_length=320, blank=True, default="")
    canonical_url = models.CharField(max_length=500, blank=True, default="")
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"


class RedirectRule(models.Model):
    """URL redirect rule managed in CMS."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source_path = models.CharField(max_length=300, unique=True)
    target_path = models.CharField(max_length=300)
    status_code = models.PositiveSmallIntegerField(default=301)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["source_path"]

    def __str__(self) -> str:
        return f"{self.source_path} -> {self.target_path} ({self.status_code})"


class AboutSettings(models.Model):
    """Database-backed About & Contact page content editable in Django Admin or CMS API."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200, default="About AVN Nexora")
    tagline = models.CharField(max_length=160, blank=True, default="")
    subtitle = models.CharField(max_length=320, blank=True, default="")
    story = models.TextField(blank=True, default="")

    contact_email = models.EmailField(blank=True, default="")
    contact_phone = models.CharField(max_length=40, blank=True, default="")
    contact_city = models.CharField(max_length=120, blank=True, default="")
    contact_address = models.TextField(blank=True, default="")
    gstin = models.CharField(max_length=32, blank=True, default="")
    support_hours = models.CharField(max_length=120, blank=True, default="")
    social_links = models.JSONField(default=list, blank=True)

    capabilities = models.JSONField(default=list, blank=True)
    highlights = models.JSONField(default=list, blank=True)

    seo_title = models.CharField(max_length=200, blank=True, default="")
    seo_description = models.CharField(max_length=320, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "About Settings"
        verbose_name_plural = "About Settings"
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return self.title

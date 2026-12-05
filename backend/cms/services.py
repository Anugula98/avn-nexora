from __future__ import annotations

from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.rbac import has_permission
from audit.services import record_audit_event
from cms.models import Banner, BlogPost, Page, RedirectRule

LEGAL_DISCLAIMER = "Requires professional legal review before launch."

DEFAULT_LEGAL_TEMPLATES: tuple[dict[str, str], ...] = (
    {
        "slug": "terms",
        "title": "Terms and Conditions",
        "seo_title": "Terms and Conditions | AVN Nexora",
        "seo_description": "Terms of service and sale for AVN Nexora.",
        "body": (
            "# Terms and Conditions\n\n"
            f"> *{LEGAL_DISCLAIMER}*\n\n"
            "These terms govern purchases and custom 3D printing services on AVN Nexora."
        ),
    },
    {
        "slug": "privacy",
        "title": "Privacy Policy",
        "seo_title": "Privacy Policy | AVN Nexora",
        "seo_description": "How AVN Nexora handles personal and uploaded 3D model data.",
        "body": (
            "# Privacy Policy\n\n"
            f"> *{LEGAL_DISCLAIMER}*\n\n"
            "We collect only the information required to process orders, quotes, and support."
        ),
    },
    {
        "slug": "shipping",
        "title": "Shipping Policy",
        "seo_title": "Shipping Policy | AVN Nexora",
        "seo_description": "Dispatch timelines, serviceability, and delivery policies.",
        "body": (
            "# Shipping Policy\n\n"
            f"> *{LEGAL_DISCLAIMER}*\n\n"
            "Orders are dispatched across serviceable Indian PIN codes with live tracking."
        ),
    },
    {
        "slug": "returns",
        "title": "Returns and Refunds Policy",
        "seo_title": "Returns and Refunds | AVN Nexora",
        "seo_description": "Return eligibility, inspection, and refund policy.",
        "body": (
            "# Returns and Refunds Policy\n\n"
            f"> *{LEGAL_DISCLAIMER}*\n\n"
            "Eligible items may be returned within the configured policy window after inspection."
        ),
    },
    {
        "slug": "warranty",
        "title": "Warranty Policy",
        "seo_title": "Warranty Policy | AVN Nexora",
        "seo_description": "Serial-number warranty registration and claim coverage.",
        "body": (
            "# Warranty Policy\n\n"
            f"> *{LEGAL_DISCLAIMER}*\n\n"
            "Registered hardware products are covered for the specified warranty period."
        ),
    },
)


@transaction.atomic
def seed_default_legal_pages(*, actor: Any = None) -> list[Page]:
    """Create editable legal page templates marked as requiring professional review."""
    pages: list[Page] = []
    for tpl in DEFAULT_LEGAL_TEMPLATES:
        page, created = Page.objects.get_or_create(
            slug=tpl["slug"],
            defaults={
                "title": tpl["title"],
                "page_type": Page.TYPE_LEGAL,
                "body": tpl["body"],
                "status": Page.STATUS_PUBLISHED,
                "seo_title": tpl["seo_title"],
                "seo_description": tpl["seo_description"],
                "canonical_url": f"/legal/{tpl['slug']}",
                "requires_professional_review": True,
                "review_disclaimer": LEGAL_DISCLAIMER,
                "published_at": timezone.now(),
                "published_by": actor if getattr(actor, "is_authenticated", False) else None,
            },
        )
        if created:
            record_audit_event(
                action="seed_legal_page",
                model_name="cms.Page",
                object_id=str(page.id),
                actor=actor if getattr(actor, "is_authenticated", False) else None,
                new_values={"slug": page.slug, "requires_professional_review": True},
            )
        pages.append(page)
    return pages


@transaction.atomic
def publish_page(*, page: Page, actor: Any) -> Page:
    old_status = page.status
    page.status = Page.STATUS_PUBLISHED
    page.published_at = timezone.now()
    page.published_by = actor
    if not page.canonical_url:
        prefix = "/legal/" if page.page_type == Page.TYPE_LEGAL else "/pages/"
        page.canonical_url = f"{prefix}{page.slug}"
    page.save(
        update_fields=[
            "status",
            "published_at",
            "published_by",
            "canonical_url",
            "updated_at",
        ]
    )
    record_audit_event(
        action="publish_page",
        model_name="cms.Page",
        object_id=str(page.id),
        actor=actor,
        old_values={"status": old_status},
        new_values={"status": page.status, "slug": page.slug},
    )
    return page


@transaction.atomic
def publish_blog_post(*, post: BlogPost, actor: Any) -> BlogPost:
    old_status = post.status
    post.status = BlogPost.STATUS_PUBLISHED
    post.published_at = timezone.now()
    if not post.canonical_url:
        post.canonical_url = f"/blog/{post.slug}"
    post.save(update_fields=["status", "published_at", "canonical_url", "updated_at"])
    record_audit_event(
        action="publish_blog_post",
        model_name="cms.BlogPost",
        object_id=str(post.id),
        actor=actor,
        old_values={"status": old_status},
        new_values={"status": post.status, "slug": post.slug},
    )
    return post


def get_public_page(*, slug: str, preview: bool = False, user: Any = None) -> Page:
    page = Page.objects.get(slug=slug)
    if page.status == Page.STATUS_PUBLISHED:
        return page
    if preview and user is not None and has_permission(user, "accounts.manage_content"):
        return page
    raise PermissionError("This page is not published.")


def get_public_blog_post(*, slug: str, preview: bool = False, user: Any = None) -> BlogPost:
    post = BlogPost.objects.get(slug=slug)
    if post.status == BlogPost.STATUS_PUBLISHED:
        return post
    if preview and user is not None and has_permission(user, "accounts.manage_content"):
        return post
    raise PermissionError("This blog post is not published.")


def get_active_banners(*, placement: str = "") -> list[Banner]:
    now = timezone.now()
    qs = Banner.objects.filter(is_published=True).filter(
        Q(starts_at__isnull=True) | Q(starts_at__lte=now),
        Q(ends_at__isnull=True) | Q(ends_at__gte=now),
    )
    if placement:
        qs = qs.filter(placement=placement)
    return list(qs)


def build_page_structured_data(*, page: Page, site_url: str = "") -> dict[str, Any]:
    """Build Schema.org WebPage JSON-LD using real values only (no invented ratings/counts)."""
    base = site_url.rstrip("/")
    path = page.canonical_url or (
        f"/legal/{page.slug}" if page.page_type == Page.TYPE_LEGAL else f"/pages/{page.slug}"
    )
    url = f"{base}{path}" if path.startswith("/") else path
    data: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": page.seo_title or page.title,
        "description": page.seo_description or "",
        "url": url,
        "dateModified": page.updated_at.isoformat(),
    }
    if page.published_at:
        data["datePublished"] = page.published_at.isoformat()
    return data


def build_sitemap_entries() -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for p in Page.objects.filter(status=Page.STATUS_PUBLISHED):
        path = p.canonical_url or (
            f"/legal/{p.slug}" if p.page_type == Page.TYPE_LEGAL else f"/pages/{p.slug}"
        )
        entries.append(
            {
                "loc": path,
                "lastmod": p.updated_at.isoformat(),
                "type": p.page_type,
            }
        )
    for post in BlogPost.objects.filter(status=BlogPost.STATUS_PUBLISHED):
        path = post.canonical_url or f"/blog/{post.slug}"
        entries.append(
            {
                "loc": path,
                "lastmod": post.updated_at.isoformat(),
                "type": "blog",
            }
        )
    return entries


def resolve_redirect(*, path: str) -> RedirectRule | None:
    normalized = "/" + path.strip("/") if path.strip("/") else "/"
    return RedirectRule.objects.filter(source_path=normalized, is_active=True).first()

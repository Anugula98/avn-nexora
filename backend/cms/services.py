from __future__ import annotations

import os
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.rbac import has_permission
from audit.services import record_audit_event
from cms.models import AboutSettings, Banner, BlogPost, Page, RedirectRule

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
    from cms.wagtail_pages import policy_pages, policy_payload

    in_wagtail = policy_pages()
    entries: list[dict[str, str]] = [
        {"loc": data["canonical_url"], "lastmod": data["updated_at"], "type": "legal"}
        for data in (policy_payload(page) for page in in_wagtail if page.live)
    ]
    for p in Page.objects.filter(status=Page.STATUS_PUBLISHED).exclude(
        page_type=Page.TYPE_LEGAL, slug__in=[page.slug for page in in_wagtail]
    ):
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


def _web_url(value: str | None) -> str:
    url = (value or "").strip()
    return url if url.lower().startswith(("http://", "https://")) else ""


def _normalize_social_links(raw: Any) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        return []
    links: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label", "")).strip()
        href = _web_url(str(item.get("href", "")))
        if label and href:
            links.append({"label": label, "href": href})
    return links


def _older_contact(about_cfg: AboutSettings | None) -> dict[str, str]:
    """Contact details from before the seller had them: About settings, then the environment."""

    def pick(name: str, variable: str) -> str:
        stored = getattr(about_cfg, name).strip() if about_cfg else ""
        return stored or os.environ.get(variable, "").strip()

    return {
        "email": pick("contact_email", "NEXT_PUBLIC_CONTACT_EMAIL"),
        "phone": pick("contact_phone", "NEXT_PUBLIC_CONTACT_PHONE"),
        "city": pick("contact_city", "NEXT_PUBLIC_CONTACT_CITY"),
        "address": about_cfg.contact_address.strip() if about_cfg else "",
        "gstin": pick("gstin", "NEXT_PUBLIC_GSTIN"),
        "support_hours": pick("support_hours", "SUPPORT_HOURS"),
    }


def _older_social(about_cfg: AboutSettings | None) -> list[dict[str, str]]:
    """Social pages from before they had their own page in the admin."""
    return _normalize_social_links(about_cfg.social_links if about_cfg else [])


def get_about_payload(*, site_url: str = "") -> dict[str, Any]:
    """Build the public About & Contact payload from database records and site configuration."""
    from catalog.spools import range_numbers
    from checkout.models import Seller
    from checkout.sellers import (
        current_seller,
        hide_legal_name,
        public_company,
        shown_legal_name,
    )
    from cms.policy_values import fill_policy_values
    from cms.wagtail_pages import about_page_payload
    from editorial.social import social_links, whatsapp_link

    about_page = about_page_payload()
    about_cfg = AboutSettings.objects.order_by("-updated_at").first()
    page = Page.objects.filter(slug="about", status=Page.STATUS_PUBLISHED).first()

    # The seller decides once it has an email. Before that, the older About settings still count.
    seller = current_seller()
    company = public_company(Seller.PLACE_ABOUT, seller=seller)
    if company["email"]:
        contact = {name: company[name] for name in ("email", "phone", "city", "address", "gstin")}
        contact["support_hours"] = company["support_hours"]
    else:
        contact = _older_contact(about_cfg)

    social = social_links(_older_social(about_cfg))

    title = (
        (page.title if page else "").strip()
        or (about_cfg.title if about_cfg else "").strip()
        or "About AVN Nexora"
    )
    tagline = (about_cfg.tagline if about_cfg else "").strip()
    subtitle = (about_cfg.subtitle if about_cfg else "").strip()
    raw_story = (
        (page.body if page and page.body.strip() else "")
        or (about_cfg.story if about_cfg else "")
    )
    story = fill_policy_values(raw_story, place=Seller.PLACE_ABOUT) if raw_story else ""

    seo_title = (
        about_page["seo_title"].strip()
        or (page.seo_title if page and page.seo_title else "").strip()
        or (about_cfg.seo_title if about_cfg else "").strip()
        or title
    )
    seo_description = (
        about_page["seo_description"].strip()
        or (page.seo_description if page and page.seo_description else "").strip()
        or (about_cfg.seo_description if about_cfg else "").strip()
        or subtitle
    )

    capabilities = (
        list(about_cfg.capabilities)
        if about_cfg and isinstance(about_cfg.capabilities, list)
        else []
    )
    highlights = (
        list(about_cfg.highlights)
        if about_cfg and isinstance(about_cfg.highlights, list)
        else []
    )

    stats = range_numbers()

    def public(value: Any, name: str = "") -> Any:
        """What staff wrote, without the legal name where it may not show."""
        if isinstance(value, dict):
            return {key: public(item, key) for key, item in value.items()}
        if isinstance(value, list):
            return [public(item, name) for item in value]
        if isinstance(value, str) and name not in ("src", "srcset", "href", "icon"):
            html = name.endswith("_html")
            return hide_legal_name(value, seller, Seller.PLACE_ABOUT, html=html)
        return value

    title, tagline, subtitle = public([title, tagline, subtitle])
    seo_title, seo_description = public([seo_title, seo_description])
    capabilities, highlights = public([capabilities, highlights])
    about_page = public(about_page)

    base = site_url.rstrip("/")
    page_url = f"{base}/about" if base else "/about"

    org: dict[str, Any] = {
        "@type": "Organization",
        "name": company["company_name"],
        "url": base or "/",
    }
    if legal_name := shown_legal_name(seller, Seller.PLACE_SEARCH):
        org["legalName"] = legal_name
    if contact["email"]:
        org["email"] = contact["email"]
    if contact["phone"]:
        org["telephone"] = contact["phone"]
    if contact["city"] or contact["address"]:
        postal: dict[str, str] = {"@type": "PostalAddress", "addressCountry": "IN"}
        if contact["city"]:
            postal["addressLocality"] = contact["city"]
        if contact["address"]:
            postal["streetAddress"] = contact["address"]
        org["address"] = postal
    if social:
        org["sameAs"] = [item["href"] for item in social]

    structured_data: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "AboutPage",
        "name": seo_title,
        "description": seo_description,
        "url": page_url,
        "mainEntity": org,
    }
    if page is not None:
        structured_data["dateModified"] = page.updated_at.isoformat()
    elif about_cfg is not None:
        structured_data["dateModified"] = about_cfg.updated_at.isoformat()

    return {
        "title": title,
        "tagline": tagline,
        "subtitle": subtitle,
        "story": story,
        "seo_title": seo_title,
        "seo_description": seo_description,
        "canonical_url": "/about",
        "contact": {
            "company_name": company["company_name"],
            # Each place has its own, so that a page never receives a name it may not show.
            "legal_names": {
                place: shown_legal_name(seller, place)
                for place in (Seller.PLACE_FOOTER, Seller.PLACE_ABOUT, Seller.PLACE_SEARCH)
            },
            **contact,
            "social": social,
            "whatsapp": whatsapp_link(contact["phone"]),
        },
        "capabilities": capabilities,
        "highlights": highlights,
        "stats": stats,
        "page": about_page,
        "structured_data": structured_data,
    }

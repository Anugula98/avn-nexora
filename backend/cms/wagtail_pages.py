"""Policies and About text from Wagtail, in the shape the shop already reads.

A policy that has a Wagtail page is decided there: live means public. A policy without one is still
read from cms.Page, so an older installation keeps its pages.
"""

from __future__ import annotations

from typing import Any

from wagtail.models import Page as WagtailPage
from wagtail.rich_text import expand_db_html

from banners.cloudinary_urls import resized, srcset
from cms.policy_values import PolicyValues, fill_policy_values, policy_values
from editorial.content_pages import ABOUT
from editorial.models import AboutPage, PolicyPage


def policy_pages() -> list[PolicyPage]:
    return list(PolicyPage.objects.order_by("path"))


def policy_page(slug: str) -> PolicyPage | None:
    """The page that decides about this policy: the live one if there are several."""
    return PolicyPage.objects.filter(slug=slug).order_by("-live", "path").first()


def _date(page: WagtailPage) -> str:
    changed = page.last_published_at or page.latest_revision_created_at
    return changed.isoformat() if changed else ""


def policy_payload(
    page: PolicyPage, *, site_url: str = "", values: PolicyValues | None = None
) -> dict[str, Any]:
    values = values or policy_values()
    path = f"/legal/{page.slug}"
    seo_title = fill_policy_values(
        page.seo_title or f"{page.title} | AVN Nexora", values=values
    )
    description = fill_policy_values(page.search_description, values=values)
    data: dict[str, Any] = {
        "id": str(page.pk),
        "title": page.title,
        "slug": page.slug,
        "page_type": "legal",
        "body": "",
        "body_html": fill_policy_values(
            expand_db_html(page.policy_text), html=True, values=values
        ),
        "status": "published" if page.live else "draft",
        "seo_title": seo_title,
        "seo_description": description,
        "canonical_url": path,
        "requires_professional_review": False,
        "review_disclaimer": "",
        "updated_at": _date(page),
    }
    if site_url:
        data["structured_data"] = {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": seo_title,
            "description": description,
            "url": f"{site_url.rstrip('/')}{path}",
            "dateModified": _date(page),
        }
    return data


def page_picture(url: str, alt: str) -> dict[str, str] | None:
    if not url:
        return None
    return {
        "src": resized(url, 1440) or url,
        "srcset": srcset(url, (480, 960, 1440, 2000)),
        "alt": alt,
    }


def about_page_payload() -> dict[str, Any]:
    """The About page from Wagtail, or the starting text while there is no live page."""
    page = AboutPage.objects.live().first()
    if page is None:
        return {
            "seo_title": "",
            "seo_description": "",
            "hero_title": ABOUT["hero_title"],
            "hero_text": ABOUT["hero_text"],
            "hero_picture": None,
            "who_title": ABOUT["who_title"],
            "who_html": ABOUT["who_text"],
            "who_picture": None,
            "points": [item["value"] for item in ABOUT["points"]],
            "services": [{**item["value"], "picture": None} for item in ABOUT["services"]],
        }
    return {
        "seo_title": page.seo_title,
        "seo_description": page.search_description,
        "hero_title": page.hero_title,
        "hero_text": page.hero_text,
        "hero_picture": page_picture(page.hero_picture, page.hero_picture_alt),
        "who_title": page.who_title,
        "who_html": expand_db_html(page.who_text),
        "who_picture": page_picture(page.who_picture, page.who_picture_alt),
        "points": [str(block.value) for block in page.points],
        "services": [
            {
                "title": block.value["title"],
                "text": block.value["text"],
                "link_label": block.value["link_label"],
                "href": block.value["href"],
                "picture": page_picture(block.value["picture"], ""),
            }
            for block in page.services
        ],
    }

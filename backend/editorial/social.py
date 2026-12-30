"""The WhatsApp chat and the social media pages, as the shop links to them."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote, urlsplit

from editorial.models import SOCIAL_NETWORKS, SocialSettings


def _follow_link(kind: str, href: str) -> str:
    """YouTube can ask a visitor to subscribe. No network lets a link follow by itself."""
    parts = urlsplit(href)
    if kind == "youtube" and not parts.query and re.match(r"/(@|channel/|c/|user/)", parts.path):
        return f"{href}?sub_confirmation=1"
    return href


def social_links(older: list[dict[str, str]]) -> list[dict[str, Any]]:
    """The active pages that show somewhere, in their order.

    ``older`` counts only until the setting is saved.
    """
    settings = SocialSettings.objects.first()
    if settings is None:
        kinds = {label: kind for kind, (label, *_) in SOCIAL_NETWORKS.items()}
        rows = [
            (kinds.get(row["label"], ""), row["label"], row["href"], ["footer", "about"])
            for row in older
        ]
    else:
        rows = [
            # No kind for a site without its own icon.
            (
                "" if link.network == "other" else link.network,
                link.label,
                link.address,
                link.places,
            )
            for link in settings.links.filter(is_active=True)
            if link.places
        ]
    return [
        {
            "kind": kind, "label": label, "href": href, "follow": _follow_link(kind, href),
            "places": places,
        }
        for kind, label, href, places in rows
    ]


def whatsapp_link(seller_phone: str) -> dict[str, str] | None:
    """The number for wa.me and the first message, or None when there is nothing to show."""
    settings = SocialSettings.objects.first() or SocialSettings()
    digits = re.sub(r"\D", "", settings.whatsapp_number or seller_phone).lstrip("0")
    if not settings.whatsapp_visible or not digits:
        return None
    number = f"91{digits}" if len(digits) == 10 else digits
    message = settings.whatsapp_message
    query = f"?text={quote(message)}" if message else ""
    return {"href": f"https://wa.me/{number}{query}", "number": number, "message": message}

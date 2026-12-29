"""Tells the editor in Wagtail when a page names the seller's legal name."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

from django.http import HttpRequest
from wagtail import hooks
from wagtail.admin import messages
from wagtail.models import Page

from checkout.models import Seller
from checkout.sellers import legal_name_warnings
from editorial.models import AboutPage, PolicyPage

#: The shop replaces the name on these pages. On any other page it shows as written.
PLACES: dict[type[Page], str] = {
    PolicyPage: Seller.PLACE_POLICIES,
    AboutPage: Seller.PLACE_ABOUT,
}


def _texts(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        for item in value.values():
            yield from _texts(item)
    elif isinstance(value, list):
        for item in value:
            yield from _texts(item)
    elif isinstance(value, str) and value[:1] in ("[", "{"):  # a stream field, stored as JSON
        try:
            yield from _texts(json.loads(value))
        except ValueError:
            yield value
    elif isinstance(value, str):
        yield value


@hooks.register("after_create_page")
@hooks.register("after_edit_page")
def warn_about_the_legal_name(request: HttpRequest, page: Page) -> None:
    if request.method != "POST":
        return
    place = PLACES.get(page.specific_class)
    data = page.specific.serializable_data()
    texts = {place: list(_texts(data))}
    if place == Seller.PLACE_POLICIES:  # the shop shows the title of a policy as written
        texts[None] = [data.pop("title"), data.pop("draft_title", "")]
        texts[place] = list(_texts(data))
    for warning in legal_name_warnings(texts):
        messages.warning(request, warning)

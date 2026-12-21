"""Search boxes for every link to another record in Django admin (owner, 2026-12-21).

A plain dropdown loads every row of the linked table: slow with thousands of orders or users,
and it lists rows the staff member may not see. A search box loads 20 matches at a time and
only from screens the staff member may view.

``use_search_boxes`` runs once, after every app has registered its admin. It gives each screen
without search fields a default search, then turns each link (foreign key, one-to-one or
many-to-many) on screens and inline tables into a search box, unless the screen chose
``raw_id_fields``. Choices a screen made itself stay as they are.

Django's search box answers only people who may view the linked screen. A support agent may
assign a ticket to a colleague without access to the Users screen, so the search also answers
people who may edit the screen that holds the link (``LinkSearchView``), for that link only.
"""

from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.contrib.admin.views.autocomplete import AutocompleteJsonView
from django.db import models
from django.http import HttpRequest, HttpResponse

#: Text fields searched by default, in this order, when a screen sets no search fields.
DEFAULT_SEARCH = (
    "code",
    "sku",
    "name",
    "title",
    "number",
    "order_number",
    "job_number",
    "serial_number",
    "subject",
    "email",
    "slug",
)


def default_search_fields(model: type[models.Model]) -> tuple[str, ...]:
    """Name, code and similar text fields of ``model``; the record number when it has none."""
    text = {
        f.name
        for f in model._meta.get_fields()
        if isinstance(f, models.CharField | models.TextField) and not f.is_relation
    }
    found = tuple(name for name in DEFAULT_SEARCH if name in text)
    return found or ("=id",)


def _links(model: type[models.Model]) -> list[Any]:
    return [
        f
        for f in model._meta.get_fields()
        if isinstance(f, models.ForeignKey | models.ManyToManyField)
        and f.editable
        and not f.auto_created
    ]


def _searchable(site: admin.AdminSite, model: type[models.Model]) -> bool:
    linked = site._registry.get(model)
    return bool(linked and linked.search_fields)


def _apply(site: admin.AdminSite, owner: Any, model: type[models.Model]) -> None:
    """Add every searchable link of ``model`` to ``owner.autocomplete_fields``."""
    chosen = set(owner.autocomplete_fields or ()) | set(owner.raw_id_fields or ())
    extra = [
        f.name
        for f in _links(model)
        if f.name not in chosen and _searchable(site, f.related_model)
    ]
    if extra:
        owner.autocomplete_fields = (*tuple(owner.autocomplete_fields or ()), *extra)


def may_edit_link(site: admin.AdminSite, request: HttpRequest, model: type[models.Model]) -> bool:
    """Whether ``request.user`` may fill in links on ``model``: on its screen or in an inline."""
    own = site._registry.get(model)
    if own and (own.has_add_permission(request) or own.has_change_permission(request)):
        return True
    for parent in site._registry.values():
        for inline_class in parent.inlines:
            if inline_class.model is not model:
                continue
            inline = inline_class(parent.model, site)
            if inline.has_add_permission(request, None) or inline.has_change_permission(request):
                return True
    return False


class LinkSearchView(AutocompleteJsonView):
    admin_site: admin.AdminSite
    source_field: Any  # set by Django's process_request before has_perm runs

    def has_perm(self, request: HttpRequest, obj: Any = None) -> bool:
        if super().has_perm(request, obj):
            return True
        return may_edit_link(self.admin_site, request, self.source_field.model)


def use_search_boxes(site: admin.AdminSite = admin.site) -> None:
    def search(request: HttpRequest) -> HttpResponse:
        return LinkSearchView.as_view(admin_site=site)(request)  # type: ignore[return-value]

    site.autocomplete_view = search  # type: ignore[method-assign]
    for model, model_admin in site._registry.items():
        if not model_admin.search_fields:
            model_admin.search_fields = default_search_fields(model)
    for model, model_admin in site._registry.items():
        _apply(site, model_admin, model)
        for inline in model_admin.inlines:
            # Inline classes are shared by their screen only; setting the attribute is safe.
            _apply(site, inline, inline.model)

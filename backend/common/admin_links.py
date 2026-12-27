"""Names instead of record numbers in Django admin lists (owner, 2026-12-27).

Many tables keep a variant, customer or order as a plain number (``common.integrity.SOFT_LINKS``),
and some lists show the number of a real link (``order_id``). Staff know SKUs, email addresses and
order numbers, not those. ``SoftLinkMixin`` shows the name in the list, reading all names of one
page in one query per table, and lets the search box find a row by it.

Customer and order names are shown and searched only for staff who may open those screens.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.contrib import admin
from django.contrib.admin.views.main import ChangeList
from django.db import models
from django.db.models import Q, QuerySet
from django.http import HttpRequest
from django.utils.html import format_html

from common.integrity import SOFT_LINKS, USER

#: Per linked table: the fields to search, and the fields that make up the name.
NAMED: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "catalog.ProductVariant": (("sku", "title", "product__name"), ("sku", "product__name")),
    "catalog.Product": (("name", "slug"), ("name",)),
    "inventory.Warehouse": (("code", "name"), ("code", "name")),
    "orders.Order": (("order_number", "customer_email"), ("order_number",)),
    "accounts.User": (("email", "full_name"), ("email",)),
}
#: Tables with customer data: the name shows only to staff who may open the screen itself.
PRIVATE = {"orders.Order", "accounts.User"}


def _named_model(label: str) -> type[models.Model] | None:
    from common.integrity import _model

    model = _model(label)
    return model if model._meta.label in NAMED else None


def linked_fields(
    model: type[models.Model], shown: tuple[str, ...]
) -> dict[str, type[models.Model]]:
    """Columns of ``model`` that hold a record number, with the table each one points to."""
    found: dict[str, type[models.Model]] = {}
    for link in SOFT_LINKS:
        if link.model == model._meta.label:
            target = _named_model(USER if link.target == USER else link.target)
            if target is not None:
                found[link.field] = target
    for field in model._meta.fields:
        related = field.related_model
        if (
            field.attname != field.name
            and field.attname in shown
            and isinstance(related, type)
            and related._meta.label in NAMED
        ):
            found[field.attname] = related
    return found


def _column(name: str, title: str) -> Callable[[Any], str]:
    @admin.display(description=title, ordering=name)
    def show(obj: Any) -> str:
        number = getattr(obj, name)
        if number is None:
            return "-"
        names: dict[Any, str] = getattr(obj, "_linked_names", {}).get(name, {})
        text = names.get(number, f"#{number}")
        return format_html('<span style="white-space:nowrap">{}</span>', text)

    show.__name__ = f"{name}_name"
    return show


class SoftLinkMixin:
    def _links(self, request: HttpRequest) -> dict[str, type[models.Model]]:
        shown = tuple(c for c in self.list_display if isinstance(c, str))  # type: ignore[attr-defined]
        return {
            name: target
            for name, target in linked_fields(self.model, shown).items()  # type: ignore[attr-defined]
            if target._meta.label not in PRIVATE or self._may_open(request, target)
        }

    def _may_open(self, request: HttpRequest, target: type[models.Model]) -> bool:
        screen = self.admin_site._registry.get(target)  # type: ignore[attr-defined]
        return bool(screen and screen.has_view_permission(request))

    def get_list_display(self, request: HttpRequest) -> Any:
        links = self._links(request)
        return [
            _column(col, col.removesuffix("_id").replace("_", " ").capitalize())
            if col in links
            else col
            for col in super().get_list_display(request)  # type: ignore[misc]
        ]

    def get_changelist(self, request: HttpRequest, **kwargs: Any) -> type[ChangeList]:
        base: type[ChangeList] = super().get_changelist(request, **kwargs)  # type: ignore[misc]
        links = self._links(request)
        if not links:
            return base

        class NamedLinksChangeList(base):  # type: ignore[valid-type, misc]
            def get_results(self, request: HttpRequest) -> None:
                super().get_results(request)
                rows: list[Any] = list(self.result_list)  # type: ignore[has-type]
                names: dict[str, dict[Any, str]] = {}
                for name, target in links.items():
                    numbers = {getattr(row, name) for row in rows} - {None}
                    parts = NAMED[target._meta.label][1]
                    names[name] = {
                        pk: " - ".join(str(p) for p in values if p)
                        for pk, *values in target._default_manager.filter(
                            pk__in=numbers
                        ).values_list("pk", *parts)
                    }
                for row in rows:
                    row._linked_names = names
                self.result_list = rows

        # list_editable reads result_list as a queryset, so those lists keep the plain numbers.
        return base if self.list_editable else NamedLinksChangeList  # type: ignore[attr-defined]

    def get_search_results(
        self, request: HttpRequest, queryset: QuerySet[Any], search_term: str
    ) -> tuple[QuerySet[Any], bool]:
        found, duplicates = super().get_search_results(  # type: ignore[misc]
            request, queryset, search_term
        )
        links = self._links(request)
        words = search_term.split()
        if not words or not links:
            return found, duplicates
        match = Q(pk__in=found.order_by().values("pk"))
        for name, target in links.items():
            wanted = Q()
            for word in words:  # every word must match, as in Django's own search
                one = Q()
                for field in NAMED[target._meta.label][0]:
                    one |= Q(**{f"{field}__icontains": word})
                wanted &= one
            match |= Q(
                **{f"{name}__in": target._default_manager.filter(wanted).order_by().values("pk")}
            )
        return queryset.filter(match), False

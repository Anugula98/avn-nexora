"""Filters that every Django admin list gets by itself (owner, 2026-12-27).

``use_filters`` runs once, after every app has registered its admin, like ``use_search_boxes``.
A screen keeps the filters it chose, in its order. Added after them, when missing:

- one filter per choice and yes/no field;
- a from-to filter for the main date of the record, and for its deadline or end date;
- a search box for links people filter by: product, customer, warehouse, supplier and so on.

A new model gets these without writing them. A screen opts out with ``extra_filters = False``.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

from django.contrib import admin
from django.db import models
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils import timezone
from unfold.admin import ModelAdmin
from unfold.contrib.filters.admin import (
    AutocompleteSelectFilter,
    ChoicesDropdownFilter,
    RangeDateFilter,
)
from unfold.utils import parse_date_str

#: The first of these a table has says when its record was made.
MAIN_DATES = (
    "created_at",
    "issued_at",
    "occurred_at",
    "changed_at",
    "requested_at",
    "reserved_at",
    "uploaded_at",
    "received_date",
    "date_joined",
    "packed_at",
    "updated_at",
)
#: Deadlines and end dates worth filtering besides the main date.
OTHER_DATES = (
    "due_at",
    "expires_at",
    "expected_delivery_date",
    "expiry_date",
    "valid_until",
    "effective_to",
    "ends_at",
    "published_at",
    "next_maintenance_due_at",
    "warranty_end_date",
    "last_login",
    "scheduled_at",
    "resolution_due_at",
    "captured_at",
)
#: Links people filter by. Others (who approved it, the parent row) stay in the search box.
LINKS = (
    "product",
    "variant",
    "category",
    "brand",
    "warehouse",
    "source_warehouse",
    "destination_warehouse",
    "supplier",
    "order",
    "customer",
    "user",
    "organisation",
    "assigned_to",
    "assigned_printer",
    "assigned_operator",
    "coupon",
    "ticket",
)
#: More choices than this go into a dropdown, so that the filter panel stays short.
MAX_LISTED_CHOICES = 8


class DayRangeFilter(RangeDateFilter):
    """From-to for a date with time. The last day counts in full (Unfold's own stops at 00:00)."""

    def queryset(self, request: HttpRequest, queryset: QuerySet[Any]) -> QuerySet[Any]:
        def midnight(name: str, days: int = 0) -> datetime | None:
            raw = self.used_parameters.get(f"{self.parameter_name}_{name}")
            day = parse_date_str(raw) if isinstance(raw, str) and raw else None
            if day is None:
                return None
            start = datetime(day.year, day.month, day.day) + timedelta(days=days)
            return timezone.make_aware(start)

        if start := midnight("from"):
            queryset = queryset.filter(**{f"{self.parameter_name}__gte": start})
        if end := midnight("to", days=1):
            queryset = queryset.filter(**{f"{self.parameter_name}__lt": end})
        return queryset


class LinkFilter(AutocompleteSelectFilter):
    """A search box for a link, shown only to staff whose search would be answered."""

    def has_output(self) -> bool:
        from common.admin_search import may_edit_link

        site = self.model_admin.admin_site
        linked = site._registry.get(self.field.related_model)
        return bool(
            linked
            and (
                linked.has_view_permission(self.request)
                or may_edit_link(site, self.request, self.field.model)
            )
        )


def _filtered_fields(list_filter: Any) -> set[str]:
    names = set()
    for item in list_filter:
        name = item[0] if isinstance(item, tuple | list) else item
        if isinstance(name, str):
            names.add(name)
        else:
            names.add(getattr(name, "parameter_name", "") or "")
    return names


def extra_filters(site: admin.AdminSite, model_admin: Any) -> Iterator[Any]:
    model = model_admin.model
    taken = _filtered_fields(model_admin.list_filter)
    fields = {f.name: f for f in model._meta.fields if f.name not in taken}
    for name, field in fields.items():
        if isinstance(field, models.BooleanField):
            yield name
        elif field.choices:
            many = len(field.flatchoices) > MAX_LISTED_CHOICES
            yield (name, ChoicesDropdownFilter) if many else name
    main = next((d for d in MAIN_DATES if d in {f.name for f in model._meta.fields}), "")
    for name in dict.fromkeys((main, *OTHER_DATES)):
        date_field = fields.get(name)
        if isinstance(date_field, models.DateTimeField):
            yield (name, DayRangeFilter)
        elif isinstance(date_field, models.DateField):
            yield (name, RangeDateFilter)
    for name in LINKS:
        link = fields.get(name)
        if isinstance(link, models.ForeignKey):
            linked = site._registry.get(link.related_model)  # type: ignore[arg-type]
            if linked and linked.search_fields:
                yield (name, LinkFilter)


def use_filters(site: admin.AdminSite = admin.site) -> None:
    for model_admin in site._registry.values():
        if not isinstance(model_admin, ModelAdmin) or not getattr(
            model_admin, "extra_filters", True
        ):
            continue
        extra = tuple(extra_filters(site, model_admin))
        if extra:
            model_admin.list_filter = (*model_admin.list_filter, *extra)
        # Dates and search boxes are form fields: they need the "Apply Filters" button.
        if any(isinstance(item, tuple) for item in model_admin.list_filter) or any(
            hasattr(item, "form_class") for item in model_admin.list_filter
        ):
            model_admin.list_filter_submit = True

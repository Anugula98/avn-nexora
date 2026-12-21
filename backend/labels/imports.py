"""Label templates to and from CSV, so a new shop imports its templates instead of seeding them.

One row per template: ``code, name, category, width_mm, height_mm, sheet_config, layout, publish``.
``layout`` and ``sheet_config`` are JSON. Every row goes through the same services as the Label
Studio: the layout is checked, a new template starts at version 1, and a changed one gets a new
draft version, so labels printed earlier keep the version they were printed with.
"""

from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction

from labels import services
from labels.models import LabelTemplate, LabelTemplateVersion
from labels.schema import SCHEMA_VERSION

COLUMNS = [
    "code",
    "name",
    "category",
    "width_mm",
    "height_mm",
    "sheet_config",
    "layout",
    "publish",
]
CREATED, UPDATED, UNCHANGED = "created", "updated", "unchanged"


def _json(raw: str, column: str, empty: Any) -> Any:
    raw = (raw or "").strip()
    if not raw:
        return empty
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise services.LabelError(f"{column} is not valid JSON: {exc.msg}.") from exc


def _size(raw: str, column: str) -> Decimal:
    try:
        return Decimal((raw or "").strip())
    except InvalidOperation as exc:
        raise services.LabelError(f"{column} must be a number of millimetres.") from exc


def _current(template: LabelTemplate) -> LabelTemplateVersion | None:
    return services.published_version(template) or template.versions.order_by("-version").first()


@transaction.atomic
def import_template_row(row: dict[str, str], actor: Any = None) -> str:
    """Create or update one template from a CSV row. Returns created, updated or unchanged."""
    code = (row.get("code") or "").strip()
    name = (row.get("name") or "").strip()
    category = (row.get("category") or "").strip()
    if not code or not name:
        raise services.LabelError("code and name are required.")
    if category not in dict(LabelTemplate.CATEGORIES):
        allowed = ", ".join(dict(LabelTemplate.CATEGORIES))
        raise services.LabelError(f"category must be one of {allowed}.")
    width, height = _size(row.get("width_mm", ""), "width_mm"), _size(
        row.get("height_mm", ""), "height_mm"
    )
    sheet = _json(row.get("sheet_config", ""), "sheet_config", {})
    layout = _json(row.get("layout", ""), "layout", None)
    if isinstance(layout, list):  # just the elements
        layout = {"schema_version": SCHEMA_VERSION, "elements": layout}
    if not isinstance(layout, dict):
        raise services.LabelError("layout is required: the JSON of the label's elements.")
    publish = (row.get("publish") or "").strip().lower() in {"1", "true", "yes", "y"}

    template = LabelTemplate.objects.filter(code=code).first()
    if template is None:
        template = services.create_template(
            code=code,
            name=name,
            category=category,
            width_mm=width,
            height_mm=height,
            sheet_config=sheet,
            layout=layout,
            actor=actor,
        )
        if publish:
            services.publish_template(template=template, actor=actor)
        return CREATED

    current = _current(template)
    same_layout = bool(
        current
        and current.schema_json == layout
        and current.width_mm == width
        and current.height_mm == height
        and (current.sheet_config or {}) == sheet
    )
    is_published = bool(current and current.status == LabelTemplateVersion.STATUS_PUBLISHED)
    renamed = (template.name, template.category) != (name, category)
    if renamed:
        template.name, template.category = name, category
        template.save(update_fields=["name", "category", "updated_at"])
    if same_layout and (is_published or not publish):
        return UPDATED if renamed else UNCHANGED
    if not same_layout:
        services.save_draft(
            template=template,
            layout=layout,
            width_mm=width,
            height_mm=height,
            sheet_config=sheet,
            actor=actor,
        )
    if publish:
        services.publish_template(template=template, actor=actor)
    return UPDATED


def export_template_row(template: LabelTemplate) -> list[str]:
    current = _current(template)
    layout = current.schema_json if current else {}
    published = bool(current and current.status == LabelTemplateVersion.STATUS_PUBLISHED)
    return [
        template.code,
        template.name,
        template.category,
        str(template.width_mm),
        str(template.height_mm),
        json.dumps(template.sheet_config) if template.sheet_config else "",
        json.dumps(layout, ensure_ascii=False),
        "yes" if published else "no",
    ]

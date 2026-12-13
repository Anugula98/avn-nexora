"""Report rows that would violate the model constraints and foreign keys.

Run it against a database *before* ``migrate`` to see what the F1 constraint migrations
would reject (each migration also runs the same check and stops with the same list).
Afterwards it doubles as a health check and should report zero rows.

    python manage.py schema_precheck            # human-readable
    python manage.py schema_precheck --json     # machine-readable
    python manage.py schema_precheck --soft     # also count soft-link orphans
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import models, transaction
from django.db.utils import DatabaseError

from common.integrity import find_soft_link_orphans
from common.migration_utils import find_violations


def _local_models() -> list[Any]:
    base = Path(settings.BASE_DIR).resolve()
    out: list[Any] = []
    for cfg in apps.get_app_configs():
        if Path(cfg.path).resolve().parent == base:
            out.extend(cfg.get_models())
    return out


class Command(BaseCommand):
    help = "List existing rows that violate model constraints or foreign keys."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--json", action="store_true")
        parser.add_argument("--soft", action="store_true", help="Include soft-link orphans")
        parser.add_argument(
            "--fail",
            action="store_true",
            help="Exit non-zero if any constraint violation or FK orphan is found",
        )

    def handle(self, *args: Any, **opts: Any) -> None:
        report: dict[str, Any] = {"constraints": [], "foreign_keys": [], "errors": []}
        checked = 0
        for model in _local_models():
            label = f"{model._meta.app_label}.{model.__name__}"
            for constraint in model._meta.constraints:
                checked += 1
                try:
                    with transaction.atomic():
                        bad = find_violations(model, constraint)
                except DatabaseError as exc:  # column not created yet on an old schema
                    report["errors"].append(f"{label} {constraint.name}: {exc}".strip())
                    continue
                if bad:
                    report["constraints"].append(
                        {
                            "model": label,
                            "constraint": constraint.name,
                            "rows": [str(b) for b in bad],
                        }
                    )
            for field in model._meta.concrete_fields:
                if not isinstance(field, models.ForeignKey):
                    continue
                checked += 1
                target: Any = field.related_model
                qs = model._default_manager.filter(**{f"{field.attname}__isnull": False}).exclude(
                    **{f"{field.attname}__in": target._default_manager.values("pk")}
                )
                try:
                    with transaction.atomic():
                        rows = list(qs.values_list("pk", flat=True)[:50])
                except DatabaseError as exc:
                    report["errors"].append(f"{label}.{field.name}: {exc}".strip())
                    continue
                if rows:
                    report["foreign_keys"].append(
                        {"model": label, "field": field.name, "orphan_pks": rows}
                    )
        if opts["soft"]:
            report["soft_links"] = find_soft_link_orphans()
        report["checked"] = checked
        if opts["json"]:
            self.stdout.write(json.dumps(report, indent=2, default=str))
        else:
            self._write_text(report, checked)
        if opts["fail"] and (report["constraints"] or report["foreign_keys"]):
            raise CommandError("schema_precheck found rows that violate the F1 constraints")

    def _write_text(self, report: dict[str, Any], checked: int) -> None:
        self.stdout.write(f"Checked {checked} constraints/foreign keys.")
        for key in ("constraints", "foreign_keys", "soft_links", "errors"):
            items = report.get(key, [])
            self.stdout.write(f"{key}: {len(items)} problem(s)")
            for item in items:
                self.stdout.write(f"  - {item}")

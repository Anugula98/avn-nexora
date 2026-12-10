"""Reusable, data-safe migration operations used by the F1 schema-hardening migrations.

Converting ``order_id = PositiveBigIntegerField()`` into ``order = ForeignKey(...)`` keeps
the same column (``order_id``), so no data is copied. It is done in two migrations:

1. *prepare*  - ``int_to_fk_state`` swaps the field in Django's state only (no SQL),
   ``drop_positive_check`` removes PostgreSQL's ``order_id >= 0`` check that belonged to
   the old field type, and any data fix (e.g. sentinel ``0`` -> ``NULL``) runs.
2. *constrain* - ``assert_no_orphans`` aborts with a report if any row points at a missing
   parent, then ``AlterField`` to ``db_constraint=True`` makes PostgreSQL add the real
   foreign key. Keeping data fixes and ``ALTER TABLE`` in separate migrations (separate
   transactions) avoids PostgreSQL's "pending trigger events" error.

``precheck_constraints`` runs before ``AddConstraint`` operations and fails the migration
with the offending primary keys instead of PostgreSQL's generic violation message.
"""

from __future__ import annotations

from typing import Any

from django.db import migrations, models
from django.db.models import BooleanField, Count, ExpressionWrapper, Value
from django.db.models.functions import Coalesce


class MigrationPrecheckError(RuntimeError):
    """Raised when existing rows would violate a constraint about to be added."""


def int_to_fk_state(
    model_name: str, old_name: str, new_name: str, field: models.Field[Any, Any]
) -> migrations.SeparateDatabaseAndState:
    """Replace an integer ``<x>_id`` field by a relation in migration state only.

    ``field`` must be declared with ``db_constraint=False`` and the *current* nullability
    and uniqueness of the column, so that state and database stay identical.
    """
    return migrations.SeparateDatabaseAndState(
        database_operations=[],
        state_operations=[
            migrations.RemoveField(model_name=model_name, name=old_name),
            migrations.AddField(model_name=model_name, name=new_name, field=field),
        ],
    )


def drop_positive_check(table: str, column: str) -> migrations.RunPython:
    """Drop PostgreSQL CHECK (column >= 0) left behind by PositiveBigIntegerField."""

    def forwards(apps: Any, schema_editor: Any) -> None:
        if schema_editor.connection.vendor != "postgresql":
            return
        with schema_editor.connection.cursor() as cur:
            cur.execute(
                """
                SELECT c.conname
                  FROM pg_constraint c
                  JOIN pg_class t ON t.oid = c.conrelid
                 WHERE t.relname = %s AND c.contype = 'c'
                   AND pg_get_constraintdef(c.oid) = %s
                """,
                [table, f"CHECK (({column} >= 0))"],
            )
            for (name,) in cur.fetchall():
                cur.execute(f'ALTER TABLE "{table}" DROP CONSTRAINT "{name}"')

    return migrations.RunPython(forwards, migrations.RunPython.noop, elidable=False)


def _orphans(apps: Any, app_label: str, model_name: str, field_name: str) -> list[Any]:
    model = apps.get_model(app_label, model_name)
    field = model._meta.get_field(field_name)
    target = field.related_model
    column = field.attname
    existing = target._default_manager.values("pk")
    return list(
        model._default_manager.filter(**{f"{column}__isnull": False})
        .exclude(**{f"{column}__in": existing})
        .values_list("pk", column)[:50]
    )


def assert_no_orphans(app_label: str, refs: list[tuple[str, str]]) -> migrations.RunPython:
    """Fail the migration (listing up to 50 rows per reference) if any orphan exists."""

    def forwards(apps: Any, schema_editor: Any) -> None:
        problems = []
        for model_name, field_name in refs:
            rows = _orphans(apps, app_label, model_name, field_name)
            if rows:
                problems.append(f"{app_label}.{model_name}.{field_name}: (pk, value) {rows}")
        if problems:
            raise MigrationPrecheckError(
                "Orphaned references must be fixed before the foreign key can be added:\n  "
                + "\n  ".join(problems)
            )

    return migrations.RunPython(forwards, migrations.RunPython.noop, elidable=False)


def find_violations(model: Any, constraint: Any, limit: int = 50) -> list[Any]:
    """Return primary keys (or duplicate key tuples) violating ``constraint``."""
    qs = model._default_manager.all()
    if isinstance(constraint, models.CheckConstraint):
        ok = Coalesce(
            ExpressionWrapper(constraint.condition, output_field=BooleanField()),
            Value(True),
        )
        return list(
            qs.annotate(_f1_ok=ok).filter(_f1_ok=False).values_list("pk", flat=True)[:limit]
        )
    if isinstance(constraint, models.UniqueConstraint) and constraint.fields:
        if constraint.condition is not None:
            qs = qs.filter(constraint.condition)
        fields = list(constraint.fields)
        for name in fields:
            if any(f.name == name for f in model._meta.fields):
                null_ok = model._meta.get_field(name).null
                if null_ok:  # NULLs never collide in a unique index
                    qs = qs.filter(**{f"{name}__isnull": False})
        return list(
            qs.values(*fields)
            .annotate(_f1_n=Count("pk"))
            .filter(_f1_n__gt=1)
            .values_list(*fields)[:limit]
        )
    return []


def precheck_constraints(
    app_label: str, constraints: list[tuple[str, Any]]
) -> migrations.RunPython:
    """Fail before AddConstraint if existing rows would violate any listed constraint."""

    def forwards(apps: Any, schema_editor: Any) -> None:
        problems = []
        for model_name, constraint in constraints:
            model = apps.get_model(app_label, model_name)
            bad = find_violations(model, constraint)
            if bad:
                problems.append(f"{app_label}.{model_name} {constraint.name}: {bad}")
        if problems:
            raise MigrationPrecheckError(
                "Existing rows violate new constraints (fix the data, then re-run):\n  "
                + "\n  ".join(problems)
            )

    return migrations.RunPython(forwards, migrations.RunPython.noop, elidable=False)


def with_precheck(app_label: str, operations: list[Any]) -> list[Any]:
    """Insert a precheck covering every AddConstraint, just before the first of them.

    Placing it after any AddField/AlterField in the same migration means the fields the
    constraints refer to already exist when the check query runs.
    """
    adds: list[Any] = [op for op in operations if isinstance(op, migrations.AddConstraint)]
    pending = [(op.model_name, op.constraint) for op in adds]
    if not pending:
        return operations
    first = next(i for i, op in enumerate(operations) if isinstance(op, migrations.AddConstraint))
    return [*operations[:first], precheck_constraints(app_label, pending), *operations[first:]]

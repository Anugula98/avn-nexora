"""PostgreSQL-only trigger helpers for rules a CHECK constraint cannot express.

A CHECK constraint only sees one row, so "sum of child amounts <= parent amount" needs a
trigger. The trigger locks the parent row (FOR UPDATE) so concurrent inserts serialise,
then raises SQLSTATE 23514 (check_violation), which Django surfaces as IntegrityError.
On other databases (SQLite in local unit tests) these operations are no-ops; the service
layer enforces the same rule there.
"""

from __future__ import annotations

import re
from typing import Any

from django.db import migrations

_IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")


def _ident(*names: str) -> None:
    """Identifiers are interpolated into SQL, so only plain lowercase names are allowed."""
    for n in names:
        if not _IDENT.match(n):
            raise ValueError(f"Unsafe SQL identifier: {n!r}")


def sum_cap_trigger(
    *,
    name: str,
    child_table: str,
    child_fk: str,
    child_amount: str,
    parent_table: str,
    parent_amount: str,
    message: str,
    exclude: tuple[str, str] | None = None,
) -> migrations.RunPython:
    """`exclude=(column, value)` leaves child rows with that value out of the sum."""
    _ident(name, child_table, child_fk, child_amount, parent_table, parent_amount)
    if "'" in message:
        raise ValueError("message must not contain quotes")
    where_extra, update_cols = "", f"{child_amount}, {child_fk}"
    if exclude is not None:
        column, value = exclude
        _ident(column, value)
        where_extra = f" AND {column} <> '{value}'"
        update_cols += f", {column}"
    fn = f"{name}_fn"
    # Identifiers validated by _ident above; no user input reaches this SQL.
    create = f"""
CREATE OR REPLACE FUNCTION {fn}() RETURNS trigger AS $$
DECLARE
    cap numeric;
    used numeric;
    parent_id bigint;
BEGIN
    IF TG_TABLE_NAME = '{child_table}' THEN
        parent_id := NEW.{child_fk};
    ELSE
        parent_id := NEW.id;
    END IF;
    SELECT {parent_amount} INTO cap FROM {parent_table} WHERE id = parent_id FOR UPDATE;
    SELECT COALESCE(SUM({child_amount}), 0) INTO used FROM {child_table}
     WHERE {child_fk} = parent_id{where_extra};
    IF used > cap THEN
        RAISE EXCEPTION '{message}: % > % (parent id %)', used, cap, parent_id
            USING ERRCODE = '23514', CONSTRAINT = '{name}';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS {name} ON {child_table};
CREATE TRIGGER {name} AFTER INSERT OR UPDATE OF {update_cols} ON {child_table}
    FOR EACH ROW EXECUTE FUNCTION {fn}();
DROP TRIGGER IF EXISTS {name}_parent ON {parent_table};
CREATE TRIGGER {name}_parent AFTER UPDATE OF {parent_amount} ON {parent_table}
    FOR EACH ROW EXECUTE FUNCTION {fn}();
"""  # noqa: S608
    drop = f"""
DROP TRIGGER IF EXISTS {name} ON {child_table};
DROP TRIGGER IF EXISTS {name}_parent ON {parent_table};
DROP FUNCTION IF EXISTS {fn}();
"""

    def forwards(apps: Any, schema_editor: Any) -> None:
        if schema_editor.connection.vendor == "postgresql":
            with schema_editor.connection.cursor() as cur:  # no params: '%' is literal
                cur.execute(create)

    def backwards(apps: Any, schema_editor: Any) -> None:
        if schema_editor.connection.vendor == "postgresql":
            with schema_editor.connection.cursor() as cur:
                cur.execute(drop)

    return migrations.RunPython(forwards, backwards, elidable=False)


def existing_sum_violations(
    connection: Any,
    *,
    child_table: str,
    child_fk: str,
    child_amount: str,
    parent_table: str,
    parent_amount: str,
) -> list[tuple[Any, ...]]:
    _ident(child_table, child_fk, child_amount, parent_table, parent_amount)
    with connection.cursor() as cur:
        cur.execute(
            f"""
            SELECT p.id, p.{parent_amount}, SUM(c.{child_amount})
              FROM {parent_table} p JOIN {child_table} c ON c.{child_fk} = p.id
             GROUP BY p.id, p.{parent_amount}
            HAVING SUM(c.{child_amount}) > p.{parent_amount}
            """  # noqa: S608
        )
        return list(cur.fetchall())

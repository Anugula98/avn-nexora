"""Static guard against ``select_for_update()`` + ``select_related(<nullable FK>)``.

PostgreSQL rejects ``SELECT ... FOR UPDATE`` when the query LEFT OUTER JOINs a nullable
relation ("FOR UPDATE cannot be applied to the nullable side of an outer join"). SQLite
ignores FOR UPDATE, so the bug only appears on PostgreSQL. This module scans source code
for one query chain that uses both, resolves the model from the chain root
(``Model.objects...``) and flags every ``select_related`` path that crosses a nullable
foreign key. ``select_for_update(of=("self",))`` is allowed because it only locks the
main table. ``select_related()`` with no arguments is allowed because Django then follows
non-null foreign keys only.

Used by ``common/tests/test_lock_pattern_guard.py``; see docs/TESTING.md.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.apps import apps


@dataclass(frozen=True)
class LockViolation:
    filename: str
    line: int
    model: str
    path: str

    def __str__(self) -> str:
        return (
            f"{self.filename}:{self.line}: {self.model}.select_for_update() with "
            f"select_related('{self.path}') crosses a nullable relation"
        )


def _chain(node: ast.AST) -> tuple[list[ast.Call], str | None]:
    """Return the method calls of a chain (outermost first) and the root model name."""
    calls: list[ast.Call] = []
    cur: Any = node
    while True:
        if isinstance(cur, ast.Call) and isinstance(cur.func, ast.Attribute):
            calls.append(cur)
            cur = cur.func.value
        elif isinstance(cur, ast.Attribute):
            if cur.attr in ("objects", "_default_manager", "_base_manager"):
                root = cur.value
                return calls, root.id if isinstance(root, ast.Name) else None
            cur = cur.value
        else:
            return calls, None


def _models_named(name: str) -> list[Any]:
    return [m for m in apps.get_models() if m.__name__ == name]


def _nullable_hop(model: Any, path: str) -> bool:
    current = model
    for part in path.split("__"):
        try:
            field = current._meta.get_field(part)
        except Exception:  # noqa: BLE001 - unknown path: cannot judge, do not flag
            return False
        if not getattr(field, "is_relation", False) or field.related_model is None:
            return False
        # Reverse one-to-one and nullable forward FKs both become LEFT OUTER JOINs.
        if getattr(field, "null", False) or not getattr(field, "concrete", True):
            return True
        current = field.related_model
    return False


def _locks_only_self(call: ast.Call) -> bool:
    for kw in call.keywords:
        if kw.arg == "of" and isinstance(kw.value, ast.Tuple | ast.List):
            vals = [e.value for e in kw.value.elts if isinstance(e, ast.Constant)]
            return vals == ["self"]
    return False


def find_violations_in_source(source: str, filename: str = "<string>") -> list[LockViolation]:
    tree = ast.parse(source, filename=filename)
    found: list[LockViolation] = []
    seen: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or id(node) in seen:
            continue
        calls, root = _chain(node)
        for c in calls:
            seen.add(id(c))
        names = {c.func.attr: c for c in calls if isinstance(c.func, ast.Attribute)}
        sfu = names.get("select_for_update")
        sr = names.get("select_related")
        if sfu is None or sr is None or root is None or _locks_only_self(sfu):
            continue
        paths = [a.value for a in sr.args if isinstance(a, ast.Constant)]
        for model in _models_named(root):
            for path in paths:
                if _nullable_hop(model, path):
                    found.append(LockViolation(filename, node.lineno, root, path))
    return found


def scan_project(base_dir: Path) -> list[LockViolation]:
    skip = {"migrations", "venv", ".venv", "node_modules", "__pycache__"}
    out: list[LockViolation] = []
    for py in base_dir.rglob("*.py"):
        if skip.intersection(py.parts):
            continue
        out.extend(find_violations_in_source(py.read_text(encoding="utf-8"), str(py)))
    return out

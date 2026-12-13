"""Static guards for the transaction policy (docs/ARCHITECTURE.md, "Transactions").

1. ``find_unguarded_integrity_errors``: catching IntegrityError (or DatabaseError) around a call
   that is not inside ``with transaction.atomic()``. PostgreSQL aborts the whole surrounding
   transaction on such an error, so the next query raises TransactionManagementError. The savepoint
   limits the damage to the failed insert (PF1).
2. ``find_unguarded_audit_writes``: ``record_audit_event`` outside a transaction. Requests run in
   autocommit, so the change would be kept even if its audit row could not be written (PF2).

Where the pattern is right, say why on the line itself: ``# transaction-ok: <reason>``.
Used by ``common/tests/test_transaction_guard.py``.
"""

from __future__ import annotations

import ast
from pathlib import Path

ALLOW = "# transaction-ok:"
SKIP_DIRS = {"migrations", "tests", "venv", ".venv", "node_modules", "__pycache__", "scripts"}
DATABASE_ERRORS = {"IntegrityError", "DatabaseError"}


def _name(node: ast.AST | None) -> str:
    if isinstance(node, ast.Call):
        node = node.func
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""


def _is_atomic_with(node: ast.AST) -> bool:
    return isinstance(node, ast.With) and any(
        _name(item.context_expr) == "atomic" for item in node.items
    )


def _calls_outside_atomic(node: ast.AST) -> bool:
    if _is_atomic_with(node):
        return False
    return isinstance(node, ast.Call) or any(
        _calls_outside_atomic(child) for child in ast.iter_child_nodes(node)
    )


def _allowed(lines: list[str], line: int) -> bool:
    _, marker, reason = lines[line - 1].partition(ALLOW)
    return bool(marker and reason.strip())


def find_unguarded_integrity_errors(source: str, filename: str = "<string>") -> list[str]:
    lines = source.splitlines()
    found = []
    for node in ast.walk(ast.parse(source, filename=filename)):
        if not isinstance(node, ast.Try) or not any(_calls_outside_atomic(s) for s in node.body):
            continue
        for handler in node.handlers:
            caught: list[ast.expr | None] = [handler.type]
            if isinstance(handler.type, ast.Tuple):
                caught = list(handler.type.elts)
            if any(_name(c) in DATABASE_ERRORS for c in caught) and not _allowed(
                lines, handler.lineno
            ):
                found.append(
                    f"{filename}:{handler.lineno}: database error caught without a savepoint"
                )
    return found


def find_unguarded_audit_writes(source: str, filename: str = "<string>") -> list[str]:
    lines = source.splitlines()
    found = []

    def visit(node: ast.AST, atomic: bool) -> None:
        for child in ast.iter_child_nodes(node):
            inside = atomic or _is_atomic_with(child)
            if isinstance(child, ast.FunctionDef):
                inside = any(_name(d) == "atomic" for d in child.decorator_list)
            elif (
                isinstance(child, ast.Call)
                and _name(child) == "record_audit_event"
                and not inside
                and not _allowed(lines, child.lineno)
            ):
                found.append(f"{filename}:{child.lineno}: audit row written outside a transaction")
            visit(child, inside)

    visit(ast.parse(source, filename=filename), False)
    return found


def scan_project(base_dir: Path) -> list[str]:
    out: list[str] = []
    for py in sorted(base_dir.rglob("*.py")):
        relative = py.relative_to(base_dir)
        if SKIP_DIRS.intersection(relative.parts):
            continue
        source = py.read_text(encoding="utf-8")
        out += find_unguarded_integrity_errors(source, str(relative))
        out += find_unguarded_audit_writes(source, str(relative))
    return out

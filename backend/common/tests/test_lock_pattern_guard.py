"""Guard: no query may combine select_for_update() with select_related(<nullable FK>).

The pattern raised "FOR UPDATE cannot be applied to the nullable side of an outer join"
on PostgreSQL only. See common/lockguard.py and docs/TESTING.md.
"""

from __future__ import annotations

from pathlib import Path

from django.conf import settings

from common.lockguard import find_violations_in_source, scan_project


def test_codebase_has_no_lock_and_nullable_join() -> None:
    violations = scan_project(Path(settings.BASE_DIR))
    assert not violations, "\n".join(str(v) for v in violations)


def test_guard_detects_reintroduced_pattern() -> None:
    # Order.user is a nullable FK since F1, so this is exactly the bug the guard exists for.
    bad = (
        "def f(pk):\n"
        "    return Order.objects.select_for_update().select_related('user').get(pk=pk)\n"
    )
    reversed_order = "x = Order.objects.select_related('user').select_for_update().first()\n"
    assert len(find_violations_in_source(bad)) == 1
    assert len(find_violations_in_source(reversed_order)) == 1


def test_guard_allows_safe_variants() -> None:
    ok = (
        # non-null FK
        "a = Payment.objects.select_for_update().select_related('order').get(pk=1)\n"
        # lock only the main table
        "b = Order.objects.select_for_update(of=('self',)).select_related('user').get(pk=1)\n"
        # no-arg select_related follows non-null FKs only
        "c = Order.objects.select_for_update().select_related().get(pk=1)\n"
        # different queries
        "d = Order.objects.select_for_update().get(pk=1)\n"
        "e = Order.objects.select_related('user').get(pk=1)\n"
    )
    assert find_violations_in_source(ok) == []

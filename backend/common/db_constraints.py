"""Helpers that build database CHECK constraints for money, rate and quantity columns.

Every constraint gets a deterministic name ``<prefix>_<field>_<rule>`` so the pre-check
report, the ERD and PostgreSQL error messages all use the same identifier.

NULL values pass a CHECK constraint in SQL, so nullable columns (for example an optional
MRP) are only validated when a value is present.
"""

from __future__ import annotations

from decimal import Decimal

from django.db.models import CheckConstraint, F, Q

ZERO = Decimal("0")
HUNDRED = Decimal("100")


def _name(prefix: str, field: str, rule: str) -> str:
    name = f"{prefix}_{field}_{rule}"
    if len(name) > 63:  # PostgreSQL identifier limit
        raise ValueError(f"Constraint name too long: {name}")
    return name


def non_negative(prefix: str, *fields: str) -> list[CheckConstraint]:
    """value >= 0 for each field."""
    return [
        CheckConstraint(condition=Q(**{f"{f}__gte": ZERO}), name=_name(prefix, f, "gte0"))
        for f in fields
    ]


def positive(prefix: str, *fields: str) -> list[CheckConstraint]:
    """value > 0 for each field."""
    return [
        CheckConstraint(condition=Q(**{f"{f}__gt": ZERO}), name=_name(prefix, f, "gt0"))
        for f in fields
    ]


def percent(prefix: str, *fields: str) -> list[CheckConstraint]:
    """0 <= value <= 100 for each field."""
    return [
        CheckConstraint(
            condition=Q(**{f"{f}__gte": ZERO, f"{f}__lte": HUNDRED}),
            name=_name(prefix, f, "0_100"),
        )
        for f in fields
    ]


def lte(prefix: str, lower: str, upper: str) -> CheckConstraint:
    """lower <= upper (passes when either side is NULL)."""
    return CheckConstraint(
        condition=Q(**{f"{lower}__lte": F(upper)}), name=_name(prefix, lower, f"lte_{upper}")
    )

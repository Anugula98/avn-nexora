"""Compare stock quantities with the ledger. It alerts and never corrects anything.

* On hand must equal the sum of the row's movements. Reservation movements do not change on-hand,
  and the history copied from the legacy tables is already contained in the opening figures, so
  neither counts.
* Reserved must equal the active reservations that hold the row.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.db.models import F, IntegerField, OuterRef, QuerySet, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from accounts.services import get_role_emails
from inventory.models import (
    NON_LEDGER_TYPES,
    InventoryLevel,
    InventoryMovement,
    InventoryReservation,
)

logger = logging.getLogger(__name__)

LAST_CHECK_KEY = "metrics:stock_check"

# NULL never equals NULL in SQL, so "no bin" is compared as 0.
BIN = Coalesce("warehouse_location_id", Value(0))


def _ledger() -> QuerySet[InventoryMovement]:
    return (
        InventoryMovement.objects.exclude(movement_type__in=NON_LEDGER_TYPES)
        .exclude(reference_type="legacy_stock_movement")
        .annotate(bin=BIN)
        .order_by()
    )


def _total(rows: QuerySet[Any], group: str) -> Coalesce:
    total = rows.values(group).annotate(n=Sum("quantity")).values("n")
    return Coalesce(Subquery(total, output_field=IntegerField()), Value(0))


def find_stock_mismatches() -> list[dict[str, Any]]:
    """Rows whose quantities differ from the ledger or the reservations.

    Each comparison is one query, so a sale in progress cannot look like a mismatch.
    """
    same_row = {name: OuterRef(name) for name in ("variant_id", "warehouse_id", "bin")}
    levels = (
        InventoryLevel.objects.annotate(bin=BIN)
        .annotate(
            ledger=_total(_ledger().filter(**same_row), "variant_id"),
            held=_total(
                InventoryReservation.objects.filter(
                    inventory_level_id=OuterRef("pk"), status=InventoryReservation.STATUS_ACTIVE
                ).order_by(),
                "inventory_level_id",
            ),
        )
        .order_by("variant_id", "warehouse_id", "pk")
    )
    found: list[dict[str, Any]] = []
    for problem, shown, expected in (
        ("on_hand", "quantity_on_hand", "ledger"),
        ("reserved", "quantity_reserved", "held"),
    ):
        for row in levels.exclude(**{shown: F(expected)}).values(
            "variant_id", "warehouse__code", "bin", shown, expected
        ):
            found.append(
                {
                    "problem": problem,
                    "variant_id": row["variant_id"],
                    "warehouse": row["warehouse__code"],
                    "location_id": row["bin"] or None,
                    "shown": row[shown],
                    "expected": row[expected],
                }
            )

    # Movements whose stock row is gone.
    has_row = InventoryLevel.objects.annotate(bin=BIN).filter(**same_row)
    for row in (
        _ledger()
        .annotate(level=Subquery(has_row.values("pk")[:1]))
        .filter(level=None)
        .values("variant_id", "warehouse__code", "bin")
        .annotate(n=Sum("quantity"))
        .exclude(n=0)
    ):
        found.append(
            {
                "problem": "missing_row",
                "variant_id": row["variant_id"],
                "warehouse": row["warehouse__code"],
                "location_id": row["bin"] or None,
                "shown": 0,
                "expected": row["n"],
            }
        )
    return found


def report_stock_mismatches() -> int:
    """Log every mismatch and email the Inventory Managers. Returns how many there are."""
    found = find_stock_mismatches()
    # For /metrics: the check is too heavy to run at every scrape.
    cache.set(LAST_CHECK_KEY, {"mismatches": len(found), "at": time.time()}, timeout=None)
    if not found:
        return 0
    for row in found:
        # In the message: the JSON log format drops extra fields.
        logger.error("stock_mismatch %s", row)
    recipients = get_role_emails("Inventory Manager")
    if recipients:
        lines = [
            f"- {r['problem']}: variant {r['variant_id']} @ {r['warehouse']}"
            f"{' bin ' + str(r['location_id']) if r['location_id'] else ''}: "
            f"shows {r['shown']}, should be {r['expected']}"
            for r in found
        ]
        send_mail(
            subject="AVN Nexora stock does not match the ledger",
            message="Nothing was corrected. A stock adjustment cannot clear a difference, "
            "because it changes the stock and the ledger alike. Count these items and pass "
            "the result to engineering to find the cause:\n\n" + "\n".join(lines),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipients,
            fail_silently=True,
        )
    return len(found)

"""P1.3: the stock check finds mismatches without correcting them; legacy tables stay frozen."""

from __future__ import annotations

import ast
import re
from datetime import timedelta
from pathlib import Path

import pytest
from django.contrib.auth.models import Group
from django.utils import timezone

from accounts.models import User
from accounts.rbac import ROLE_INVENTORY_MANAGER, ensure_rbac_groups
from common.testing import make_variant
from inventory.models import (
    InventoryLevel,
    InventoryMovement,
    StockLevel,
    StockMovement,
    StockReservation,
    Warehouse,
    WarehouseLocation,
)
from inventory.reconciliation import find_stock_mismatches
from inventory.services import adjust_stock, commit_reservation, reserve_stock
from inventory.tasks import reconcile_stock_task
from inventory.wms_services import record_opening_stock

BACKEND = Path(__file__).resolve().parents[2]


@pytest.fixture
def level(db) -> InventoryLevel:
    """Healthy stock, including a second row in a bin, a cart hold and a sale."""
    variant = make_variant()
    warehouse = Warehouse.objects.create(name="RC", code="RC-1", city="B", state="Karnataka")
    adjust_stock(variant_id=variant.pk, warehouse=warehouse, quantity_delta=10)
    record_opening_stock(
        variant_id=variant.pk,
        warehouse=warehouse,
        location=WarehouseLocation.objects.create(warehouse=warehouse, code="A1", name="A1"),
        quantity=4,
        idempotency_key="rc-open",
    )
    commit_reservation(owner_key="n", variant_id=variant.pk, quantity=1, reference_id="AVN-1")
    reserve_stock(variant_id=variant.pk, owner_key="session:rc", quantity=2)
    return InventoryLevel.objects.get(variant_id=variant.pk, warehouse_location=None)


def test_healthy_stock_has_no_mismatch(level: InventoryLevel, mailoutbox) -> None:
    assert find_stock_mismatches() == []
    assert reconcile_stock_task() == 0
    assert mailoutbox == []


@pytest.mark.parametrize(
    ("field", "problem", "expected"),
    [("quantity_on_hand", "on_hand", 9), ("quantity_reserved", "reserved", 2)],
)
def test_a_mismatch_alerts_and_is_not_corrected(
    level: InventoryLevel, mailoutbox, caplog, field: str, problem: str, expected: int
) -> None:
    ensure_rbac_groups()
    manager = User.objects.create_user(email="rc-mgr@avnnexora.in", password="x-Rc-Pass-2026")
    manager.groups.add(Group.objects.get(name=ROLE_INVENTORY_MANAGER))
    InventoryLevel.objects.filter(pk=level.pk).update(**{field: 7})
    movements = InventoryMovement.objects.count()

    assert find_stock_mismatches() == [
        {
            "problem": problem,
            "variant_id": level.variant_id,
            "warehouse": "RC-1",
            "location_id": None,
            "shown": 7,
            "expected": expected,
        }
    ]
    assert reconcile_stock_task() == 1
    assert "stock_mismatch" in caplog.text
    assert "RC-1" in caplog.text
    assert mailoutbox[0].to == [manager.email]
    assert f"shows 7, should be {expected}" in mailoutbox[0].body
    level.refresh_from_db()
    assert getattr(level, field) == 7
    assert InventoryMovement.objects.count() == movements


def test_movements_without_a_stock_row_are_found(level: InventoryLevel) -> None:
    other = make_variant()
    InventoryMovement.objects.create(
        variant_id=other.pk,
        warehouse=level.warehouse,
        movement_type="adjustment_in",
        quantity=3,
    )
    (found,) = find_stock_mismatches()
    assert found["problem"] == "missing_row"
    assert (found["variant_id"], found["shown"], found["expected"]) == (other.pk, 0, 3)


def test_history_copied_from_the_legacy_tables_is_not_counted_twice(level: InventoryLevel) -> None:
    InventoryMovement.objects.create(
        variant_id=level.variant_id,
        warehouse=level.warehouse,
        movement_type="adjustment_in",
        quantity=50,
        reference_type="legacy_stock_movement",
    )
    assert find_stock_mismatches() == []


# --- frozen legacy tables ---------------------------------------------------------------------

#: The compatibility layer: the only non-test files that may name the legacy stock models.
LEGACY_STOCK_FILES = {
    "inventory/models.py": "defines them, read-only",
    "inventory/admin.py": "view-only screens",
    "inventory/migrations/0001_initial.py": "created the tables",
    "inventory/migrations/0005_f1_merge_legacy_stock.py": "copied them into the current tables",
    "common/integrity.py": "orphan check (reads)",
    "scripts/generate_erd.py": "documentation text",
}
LEGACY_NAMES = {"StockLevel", "StockMovement", "StockReservation"}
LEGACY_REVERSE = {"stock_levels", "movements", "reservations"}
WRITES = {
    *("create", "acreate", "bulk_create", "bulk_update", "update", "delete", "save"),
    *("get_or_create", "update_or_create", "add", "set", "clear", "remove"),
}
LEGACY_TABLE = re.compile(r"\binventory_stock(level|movement|reservation)\b", re.IGNORECASE)


def _legacy_uses(source: str) -> list[int]:
    """Lines that name a legacy model or table, or write through a warehouse's reverse link."""
    lines = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.expr | ast.stmt):
            continue
        name = getattr(node, "id", None) or getattr(node, "attr", None)
        text = node.value if isinstance(node, ast.Constant) else None
        names = {a.name for a in node.names} if isinstance(node, ast.ImportFrom) else {str(name)}
        if (
            names & LEGACY_NAMES
            or (
                isinstance(text, str)
                and (text.rpartition(".")[2] in LEGACY_NAMES or LEGACY_TABLE.search(text))
            )
            or (
                isinstance(node, ast.Attribute)
                and node.attr in WRITES
                and isinstance(node.value, ast.Attribute)
                and node.value.attr in LEGACY_REVERSE
            )
        ):
            lines.append(node.lineno)
    return lines


def test_only_the_compatibility_layer_uses_the_legacy_stock_models() -> None:
    offenders = {}
    for path in BACKEND.rglob("*.py"):
        relative = path.relative_to(BACKEND)
        if {"tests", ".venv", "venv", "node_modules"} & set(relative.parts):
            continue
        if relative.as_posix() in LEGACY_STOCK_FILES:
            continue
        if lines := _legacy_uses(path.read_text(encoding="utf-8")):
            offenders[relative.as_posix()] = lines
    assert offenders == {}, "Use InventoryLevel, InventoryMovement or InventoryReservation."


@pytest.mark.parametrize(
    "source",
    [
        "from inventory.models import StockLevel",
        "models.StockMovement.objects.create(quantity_delta=1)",
        "apps.get_model('inventory', 'StockReservation')",
        "apps.get_model('inventory.StockLevel')",
        "cursor.execute('UPDATE inventory_stocklevel SET quantity_on_hand = 1')",
        "warehouse.stock_levels.update(quantity_on_hand=1)",
    ],
)
def test_the_legacy_guard_catches_a_write(source: str) -> None:
    assert _legacy_uses(source) == [1]


def test_the_legacy_guard_ignores_the_current_tables() -> None:
    assert _legacy_uses("InventoryLevel.objects.create(); level.save(); 'Stock Levels'") == []


@pytest.mark.django_db
@pytest.mark.parametrize("model", [StockLevel, StockMovement, StockReservation])
def test_legacy_tables_refuse_every_write(model) -> None:
    warehouse = Warehouse.objects.create(name="L", code="L-1", city="B", state="Karnataka")
    values = {
        StockLevel: {},
        StockMovement: {"movement_type": "sale", "quantity_delta": 1},
        StockReservation: {
            "owner_key": "x",
            "quantity": 1,
            "expires_at": timezone.now() + timedelta(hours=1),
        },
    }[model]
    row = model(variant_id=1, warehouse=warehouse, **values)
    for write in (
        row.save,
        row.delete,
        lambda: model.objects.create(variant_id=1, warehouse=warehouse, **values),
        lambda: model.objects.bulk_create([row]),
        lambda: model.objects.bulk_update([row], ["variant_id"]),
        lambda: model.objects.update(variant_id=2),
        lambda: model.objects.filter(variant_id=1).update(variant_id=2),
        lambda: model.objects.all().delete(),
    ):
        with pytest.raises(PermissionError):
            write()
    assert model.objects.count() == 0

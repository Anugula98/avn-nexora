from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import connections
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_CUSTOMER, ROLE_INVENTORY_MANAGER, ensure_rbac_groups
from catalog.models import Brand, Category, Product, ProductVariant
from inventory.models import InventoryLevel, InventoryReservation, Warehouse
from inventory.services import adjust_stock, release_expired_reservations, reserve_stock

pytestmark = pytest.mark.django_db(transaction=True)


def _setup_variant_with_stock(qty: int, threshold: int = 1) -> tuple[ProductVariant, Warehouse]:
    brand, _ = Brand.objects.get_or_create(slug="inv-brand", defaults={"name": "InvBrand"})
    cat, _ = Category.objects.get_or_create(slug="inv-cat", defaults={"name": "InvCat"})
    prod = Product.objects.create(
        name="Last Unit Printer",
        slug=f"last-unit-{qty}",
        product_type="printer",
        brand=brand,
        category=cat,
    )
    var = ProductVariant.objects.create(
        product=prod, sku=f"INV-SKU-{prod.pk}", title="Std", price_inr=Decimal("50000.00")
    )
    wh = Warehouse.objects.create(
        name="Mumbai Hub", code=f"BOM-{prod.pk}", city="Mumbai", state="MH", pin_code="400001"
    )
    adjust_stock(variant_id=var.pk, warehouse=wh, quantity_delta=qty, reorder_threshold=threshold)
    return var, wh


def test_50_concurrent_reservations_for_last_unit() -> None:
    var, wh = _setup_variant_with_stock(qty=1)

    def attempt(idx: int) -> bool:
        try:
            reserve_stock(variant_id=var.pk, owner_key=f"buyer-{idx}", quantity=1)
            return True
        except ValidationError:
            return False
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=50) as pool:
        results = list(pool.map(attempt, range(50)))

    assert sum(results) == 1
    level = InventoryLevel.objects.get(variant_id=var.pk, warehouse=wh)
    assert level.quantity_reserved == 1
    assert level.available_to_sell == 0


def test_expired_reservation_released_and_low_stock_alert_sent() -> None:
    ensure_rbac_groups()
    inv_mgr = User.objects.create_user(
        email="invmgr@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    inv_mgr.groups.add(Group.objects.get(name=ROLE_INVENTORY_MANAGER))

    var, wh = _setup_variant_with_stock(qty=2, threshold=2)
    res = reserve_stock(variant_id=var.pk, owner_key="buyer-exp", quantity=1)
    assert res is not None
    InventoryReservation.objects.filter(pk=res.pk).update(
        expires_at=timezone.now() - timedelta(minutes=1)
    )

    mail.outbox.clear()
    released = release_expired_reservations()
    assert released == 1

    level = InventoryLevel.objects.get(variant_id=var.pk, warehouse=wh)
    assert level.quantity_reserved == 0
    assert level.available_to_sell == 2
    assert len(mail.outbox) == 1
    assert "Low Stock Alert" in mail.outbox[0].subject


def test_inventory_admin_rbac() -> None:
    ensure_rbac_groups()
    cust = User.objects.create_user(
        email="c@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    cust.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    mgr = User.objects.create_user(
        email="m@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    mgr.groups.add(Group.objects.get(name=ROLE_INVENTORY_MANAGER))

    c_client = APIClient()
    c_client.force_authenticate(user=cust)
    assert c_client.get("/api/v1/admin/inventory/stock/").status_code == 403

    m_client = APIClient()
    m_client.force_authenticate(user=mgr)
    assert m_client.get("/api/v1/admin/inventory/stock/").status_code == 200

"""Registry and checker for cross-app references that deliberately stay plain integers.

F1 converted money and legal references (payments, invoices, credit notes, refunds,
shipments, returns, print jobs, order lines, coupon redemptions, quotes, B2B POs) to real
foreign keys. The references below stay soft on purpose; each entry says why. Because the
database cannot stop them from dangling, ``find_soft_link_orphans`` counts dangling rows
and the ``check-soft-link-orphans`` Celery beat task runs it daily (see settings).
``docs/DATABASE_ERD.md`` lists the decision for every reference.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from django.apps import apps
from django.conf import settings

logger = logging.getLogger(__name__)

USER = "AUTH_USER_MODEL"
VARIANT = "catalog.ProductVariant"


@dataclass(frozen=True)
class SoftLink:
    model: str  # "app_label.ModelName"
    field: str  # integer column holding the id
    target: str  # "app_label.ModelName" or USER
    reason: str


_EPHEMERAL = "Ephemeral row (cart/session data); deleting the parent may leave it behind."
_CATALOG_UPSTREAM = (
    "Inventory/B2B pricing keyed by catalogue variant; catalogue must stay deletable in "
    "staging, and a PROTECT FK on 14 ledger tables would block variant clean-up."
)
_AUDIT = "Audit/actor trail: the e-mail snapshot is kept, the account may be deleted."
_LEGACY = "Frozen legacy stock table (read-only since F1)."

SOFT_LINKS: tuple[SoftLink, ...] = (
    SoftLink("b2b.BulkPriceTier", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("b2b.OrganisationPriceListItem", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("b2b.PurchaseOrderLineItem", "variant_id", VARIANT, "Optional; free-text lines."),
    SoftLink("b2b.RFQLineItem", "variant_id", VARIANT, "Optional; RFQs may name new items."),
    SoftLink("cart.Cart", "user_id", USER, _EPHEMERAL),
    SoftLink("cart.CartItem", "variant_id", VARIANT, _EPHEMERAL),
    SoftLink("cart.WishlistItem", "user_id", USER, _EPHEMERAL),
    SoftLink("cart.WishlistItem", "variant_id", VARIANT, _EPHEMERAL),
    SoftLink("checkout.CheckoutSession", "cart_id", "cart.Cart", _EPHEMERAL),
    SoftLink("checkout.CheckoutSession", "user_id", USER, _EPHEMERAL),
    SoftLink("inventory.GoodsReceiptItem", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("inventory.InventoryAdjustment", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("inventory.InventoryBatch", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("inventory.InventoryLevel", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("inventory.InventoryMovement", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("inventory.InventoryReservation", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("inventory.InventoryReservation", "cart_id", "cart.Cart", _EPHEMERAL),
    SoftLink(
        "inventory.InventoryReservation",
        "order_id",
        "orders.Order",
        "Inventory must not depend on orders (orders depends on inventory).",
    ),
    SoftLink("inventory.InventoryTransferItem", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("inventory.PurchaseOrderItem", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("inventory.ReorderRule", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("inventory.SerialNumber", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("inventory.SupplierProduct", "variant_id", VARIANT, _CATALOG_UPSTREAM),
    SoftLink("inventory.StockLevel", "variant_id", VARIANT, _LEGACY),
    SoftLink("inventory.StockMovement", "variant_id", VARIANT, _LEGACY),
    SoftLink("inventory.StockReservation", "variant_id", VARIANT, _LEGACY),
    SoftLink("manufacturing.Spool", "inventory_variant_id", VARIANT, "Optional stock link."),
    SoftLink("manufacturing.Spool", "inventory_warehouse_id", "inventory.Warehouse", "Optional."),
    SoftLink(
        "manufacturing.Spool",
        "inventory_movement_id",
        "inventory.InventoryMovement",
        "Points at an immutable ledger row; informational only.",
    ),
    SoftLink("orders.OrderStatusHistory", "actor_id", USER, _AUDIT),
    SoftLink("promotions.CouponRedemption", "user_id", USER, _AUDIT),
    SoftLink("quotations.QuoteStatusHistory", "actor_id", USER, _AUDIT),
    SoftLink("returns.WarrantyRegistration", "user_id", USER, _AUDIT),
    SoftLink(
        "returns.WarrantyClaim",
        "support_ticket_id",
        "support.SupportTicket",
        "DEFECT (F1): bigint column but SupportTicket.id is a UUID, and no code writes it. "
        "The working link is SupportTicket.warranty_claim_id. Drop or convert on approval.",
    ),
    SoftLink(
        "shipping.Shipment",
        "warehouse_id",
        "inventory.Warehouse",
        "Default of 1 predates multi-warehouse; fix before converting.",
    ),
    SoftLink("support.SupportTicket", "order_id", "orders.Order", "Tickets may cite any order id."),
    SoftLink("support.SupportTicket", "product_id", "catalog.Product", "Context only."),
    SoftLink(
        "support.SupportTicket",
        "warranty_claim_id",
        "returns.WarrantyClaim",
        "Context only.",
    ),
)


def _model(label: str) -> Any:
    if label == USER:
        return apps.get_model(settings.AUTH_USER_MODEL)
    return apps.get_model(label)


def find_soft_link_orphans(sample: int = 10) -> list[dict[str, Any]]:
    """Return one entry per soft link that has dangling rows."""
    findings = []
    for link in SOFT_LINKS:
        model = _model(link.model)
        target = _model(link.target)
        src_int = model._meta.get_field(link.field).get_internal_type().endswith("IntegerField")
        dst_int = target._meta.pk.get_internal_type() in ("AutoField", "BigAutoField")
        if src_int != dst_int:
            filled = model._default_manager.filter(**{f"{link.field}__isnull": False}).count()
            findings.append(
                {
                    "model": link.model,
                    "field": link.field,
                    "target": link.target,
                    "count": filled,
                    "type_mismatch": True,
                    "sample_pks": [],
                }
            )
            continue
        qs = model._default_manager.filter(**{f"{link.field}__isnull": False}).exclude(
            **{f"{link.field}__in": target._default_manager.values("pk")}
        )
        count = qs.count()
        if count:
            findings.append(
                {
                    "model": link.model,
                    "field": link.field,
                    "target": link.target,
                    "count": count,
                    "sample_pks": list(qs.values_list("pk", flat=True)[:sample]),
                }
            )
    return findings


def report_soft_link_orphans() -> int:
    findings = find_soft_link_orphans()
    for f in findings:
        logger.warning(
            "soft_link_orphans",
            extra={k: (str(v) if k == "sample_pks" else v) for k, v in f.items()},
        )
    return sum(f["count"] for f in findings)

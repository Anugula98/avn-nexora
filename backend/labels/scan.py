"""Scan a barcode in Django admin: the product, its price and its stock in every godown.

A USB or Bluetooth scanner types the code and presses Enter, so the page is a search box that
keeps the focus. On a phone or a laptop with a camera, "Use camera" reads the code with the
browser's own barcode reader (Chrome and Edge; elsewhere type or scan instead). A code that is
not a barcode is tried as a SKU.
"""

from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse

from accounts.rbac import has_permission
from catalog.services import get_variant_id_by_sku, get_variant_label_data
from inventory.services import get_stock_by_warehouse
from labels.services import lookup_barcode

#: Who may look up stock by scanning.
SCAN_PERMISSIONS = (
    "accounts.manage_inventory",
    "accounts.manage_product",
    "accounts.manage_order",
    "accounts.print_labels",
)


def may_scan(user: Any) -> bool:
    return bool(user.is_superuser or any(has_permission(user, p) for p in SCAN_PERMISSIONS))


def find(code: str) -> dict[str, Any] | None:
    """The variant a scanned code names: by barcode first, then by SKU."""
    code = code.strip()[:64]
    if not code:
        return None
    found = lookup_barcode(code)
    if found is None:
        variant_id = get_variant_id_by_sku(code)
        data = get_variant_label_data(variant_id) if variant_id else None
        found = {**data, "barcode": "", "barcode_active": True} if data else None
    if found is not None:
        stock = get_stock_by_warehouse(int(found["id"]))
        found["godowns"] = stock
        found["available"] = sum(row["available"] for row in stock)
        found["on_hand"] = sum(row["on_hand"] for row in stock)
    return found


@staff_member_required(view_func=None, login_url="/admin/login/")  # None: picks the stub overload
def scan_view(request: HttpRequest) -> HttpResponse:
    if not may_scan(request.user):
        raise PermissionDenied("Inventory, product, order or label rights are needed.")
    code = request.GET.get("code", "")
    context = {
        **admin.site.each_context(request),
        "title": "Scan barcode",
        "code": code,
        "result": find(code) if code.strip() else None,
        "searched": bool(code.strip()),
    }
    return TemplateResponse(request, "admin/labels/scan.html", context)

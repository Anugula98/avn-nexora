"""Django admin sidebar entries for label printing (config/settings/base.py, UNFOLD SIDEBAR).

The staff label screens live in the shop (``/admin/labels``), so the sidebar links there. Those
links show only to staff who may print labels, and only while ``label_management`` is on; the
Django admin tables show only to staff who may view them.
"""

from __future__ import annotations

from collections.abc import Callable

from django.http import HttpRequest

from accounts.rbac import has_permission
from common.services import is_enabled


def can_use_shop_label_screens(request: HttpRequest) -> bool:
    return is_enabled("label_management") and has_permission(request.user, "print_labels")


def can_scan(request: HttpRequest) -> bool:
    from labels.scan import may_scan

    return may_scan(request.user)


def _can_view(perm: str) -> Callable[[HttpRequest], bool]:
    def check(request: HttpRequest) -> bool:
        return bool(request.user.has_perm(perm))

    return check


can_view_templates = _can_view("labels.view_labeltemplate")
can_view_jobs = _can_view("labels.view_labeljob")
can_view_barcodes = _can_view("labels.view_barcodeidentifier")
can_view_agents = _can_view("labelprint.view_printagent")
can_view_printers = _can_view("labelprint.view_labelprinter")
can_view_print_orders = _can_view("labelprint.view_printtask")

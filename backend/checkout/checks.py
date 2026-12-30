"""Warn while the seller still has placeholder details.

Tagged ``database``: ``migrate`` runs it, and every deployment migrates before it starts the server.
By hand: ``python manage.py check --database default``.
"""

from __future__ import annotations

from typing import Any

from django.core.checks import Tags, Warning, register
from django.db import DatabaseError, transaction


def _placeholders() -> list[str]:
    from checkout.models import Seller, is_sample_gstin

    placeholder = Seller()
    seller = Seller.objects.filter(is_default=True).first() or placeholder
    unset = [
        name
        for name in ("legal_name", "pan", "address", "bank_details")
        if getattr(seller, name) in ("", getattr(placeholder, name))
    ]
    # An empty GSTIN is an answer: not registered for GST.
    if is_sample_gstin(seller.gstin):
        unset.append("gstin")
    if seller.requires_professional_review:
        unset.append("professional review")
    return unset


@register(Tags.database)
def check_seller_details(app_configs: Any, databases: Any = None, **kwargs: Any) -> list[Warning]:
    if not databases or "default" not in databases:
        return []
    try:
        with transaction.atomic():
            unset = _placeholders()
    except DatabaseError:  # before the first migration there is no table yet
        return []
    if not unset:
        return []
    return [
        Warning(
            f"The seller still has placeholder details: {', '.join(unset)}.",
            hint="Invoices would carry them. Edit the seller in Django admin (Checkout, Sellers).",
            id="avn.W002",
        )
    ]

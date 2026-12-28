"""The switch that pauses ordering (feature flag ``ordering_paused``, Django admin)."""

from __future__ import annotations

from typing import Any

from rest_framework import status
from rest_framework.exceptions import APIException

from common.flags import is_enabled


class OrderingPausedError(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Ordering is paused for now. Please come back soon."
    default_code = "ordering_paused"


def ordering_paused(user: Any) -> bool:
    """Whether this visitor cannot order. Staff still can, to try a payment before reopening."""
    if getattr(user, "is_authenticated", False) and getattr(user, "is_staff", False):
        return False
    return is_enabled("ordering_paused")


def refuse_while_paused(user: Any) -> None:
    """Call first in every view where a customer places an order or starts a payment.

    Not where a payment is confirmed (verify, webhook): money already paid must reach its order.
    """
    if ordering_paused(user):
        raise OrderingPausedError

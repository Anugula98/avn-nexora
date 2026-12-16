from __future__ import annotations

import logging
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from accounts.rbac import has_permission
from audit.services import record_audit_event
from checkout.sellers import charges_gst
from events.models import EventType
from events.services import emit
from integrations.payment import PaymentProvider, get_checkout_provider
from orders.services import create_order_from_quote, get_order_by_id
from payments.services import checkout_payment_payload, initiate_payment
from pricing.services import (
    PricingConfigNotFoundError,
    PricingRateNotFoundError,
    estimate_for_configuration,
)
from printing.services import (
    assert_model_file_available,
    get_configuration_full_snapshot,
    get_configuration_pricing_context,
)
from quotations.models import QuotationSettings, QuoteRequest, QuoteStatusHistory
from shipping.areas import delivery_area_problem

logger = logging.getLogger(__name__)

PAISA = Decimal("0.01")
HUNDRED = Decimal("100")


class QuoteTransitionError(ValueError):
    """Raised on an illegal quote status transition or expired quote action."""


class QuotePermissionError(PermissionError):
    """Raised when a user tries to view or mutate another customer's quote."""


ALLOWED_QUOTE_TRANSITIONS: dict[str, set[str]] = {
    QuoteRequest.STATUS_SUBMITTED: {
        QuoteRequest.STATUS_UNDER_REVIEW,
        QuoteRequest.STATUS_QUOTED,
        QuoteRequest.STATUS_REJECTED,
        QuoteRequest.STATUS_EXPIRED,
    },
    QuoteRequest.STATUS_UNDER_REVIEW: {
        QuoteRequest.STATUS_QUOTED,
        QuoteRequest.STATUS_REJECTED,
        QuoteRequest.STATUS_EXPIRED,
    },
    QuoteRequest.STATUS_QUOTED: {
        QuoteRequest.STATUS_ACCEPTED,
        QuoteRequest.STATUS_REVISION_REQUESTED,
        QuoteRequest.STATUS_EXPIRED,
        QuoteRequest.STATUS_REJECTED,
    },
    QuoteRequest.STATUS_REVISION_REQUESTED: {
        QuoteRequest.STATUS_UNDER_REVIEW,
        QuoteRequest.STATUS_QUOTED,
        QuoteRequest.STATUS_REJECTED,
        QuoteRequest.STATUS_EXPIRED,
    },
    QuoteRequest.STATUS_ACCEPTED: {
        QuoteRequest.STATUS_PAID,
        QuoteRequest.STATUS_EXPIRED,
    },
    QuoteRequest.STATUS_EXPIRED: set(),
    QuoteRequest.STATUS_REJECTED: set(),
    QuoteRequest.STATUS_PAID: set(),
}


def _round_inr(value: Decimal) -> Decimal:
    return value.quantize(PAISA, rounding=ROUND_HALF_UP)


def assert_quote_access(quote: QuoteRequest, *, user: Any) -> None:
    if user is None or not getattr(user, "is_authenticated", False):
        raise QuotePermissionError("Authentication required.")
    if quote.customer_id == user.pk:
        return
    if has_permission(user, "accounts.manage_quotation"):
        return
    raise QuotePermissionError("You do not have permission to access this quote.")


@transaction.atomic
def transition_quote(
    quote: QuoteRequest,
    to_status: str,
    *,
    actor: Any = None,
    reason: str = "",
) -> QuoteRequest:
    """Enforce allowed quote status transitions and record history + AuditLog."""
    locked = QuoteRequest.objects.select_for_update().get(pk=quote.pk)
    from_status = locked.status
    if to_status not in ALLOWED_QUOTE_TRANSITIONS.get(from_status, set()):
        raise QuoteTransitionError(
            f"Illegal quote transition from '{from_status}' to '{to_status}'."
        )

    locked.status = to_status
    locked.save(update_fields=["status", "updated_at"])

    actor_id = actor.pk if actor is not None and getattr(actor, "is_authenticated", False) else None
    actor_email = getattr(actor, "email", "") if actor_id else ""
    QuoteStatusHistory.objects.create(
        quote=locked,
        from_status=from_status,
        to_status=to_status,
        actor_id=actor_id,
        actor_email=actor_email,
        reason=reason[:255],
    )
    record_audit_event(
        action="quote_transition",
        model_name="quotations.QuoteRequest",
        object_id=str(locked.id),
        actor=actor,
        old_values={"status": from_status},
        new_values={"status": to_status, "reason": reason},
    )
    if to_status == QuoteRequest.STATUS_ACCEPTED:
        emit(
            EventType.QUOTE_ACCEPTED,
            locked,
            {"quote_number": locked.quote_number, "total_inr": locked.final_total_inr},
            actor=actor,
        )
    return locked


def _send_quote_email(*, quote: QuoteRequest, subject: str, body: str) -> None:
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[quote.customer_email],
            fail_silently=True,
        )
    except Exception:
        logger.warning("Failed sending quote email for %s", quote.quote_number, exc_info=True)


@transaction.atomic
def submit_quote_request(
    *,
    user: Any,
    configuration_id: str,
    customer_notes: str = "",
) -> QuoteRequest:
    """Create a submitted QuoteRequest from a saved ModelConfiguration with auto-estimate."""
    ctx = get_configuration_pricing_context(configuration_id=configuration_id, user=user)
    assert_model_file_available(ctx["model_file_id"])

    estimate_payload: dict[str, Any] = {}
    pricing_version = 1
    try:
        estimate_payload = estimate_for_configuration(
            configuration_id=configuration_id,
            user=user,
        )
        pricing_version = int(estimate_payload.get("pricing_version", 1))
    except (PricingConfigNotFoundError, PricingRateNotFoundError):
        estimate_payload = {}

    quote = QuoteRequest.objects.create(
        customer=user,
        customer_email=user.email,
        configuration_id=ctx["configuration_id"],
        model_file_id=ctx["model_file_id"],
        status=QuoteRequest.STATUS_SUBMITTED,
        pricing_version=pricing_version,
        auto_estimate_snapshot=estimate_payload,
        customer_notes=customer_notes.strip(),
    )
    QuoteStatusHistory.objects.create(
        quote=quote,
        from_status="",
        to_status=QuoteRequest.STATUS_SUBMITTED,
        actor_id=user.pk,
        actor_email=user.email,
        reason="Quote request submitted",
    )
    record_audit_event(
        action="create",
        model_name="quotations.QuoteRequest",
        object_id=str(quote.id),
        actor=user,
        new_values={"quote_number": quote.quote_number, "status": quote.status},
    )
    return quote


@transaction.atomic
def start_quote_review(*, quote: QuoteRequest, actor: Any) -> QuoteRequest:
    return transition_quote(
        quote,
        QuoteRequest.STATUS_UNDER_REVIEW,
        actor=actor,
        reason="Staff started review",
    )


@transaction.atomic
def send_manual_quote(
    *,
    quote: QuoteRequest,
    actor: Any,
    final_subtotal_inr: Decimal,
    shipping_inr: Decimal = Decimal("0.00"),
    gst_rate_percent: Decimal = Decimal("18.00"),
    staff_notes: str = "",
    expiry_hours: int | None = None,
) -> QuoteRequest:
    """Set editable final price + expiry on a quote and transition it to 'quoted'."""
    locked = QuoteRequest.objects.select_for_update().get(pk=quote.pk)
    if locked.status in (QuoteRequest.STATUS_ACCEPTED, QuoteRequest.STATUS_PAID):
        raise QuoteTransitionError("Cannot edit price after quote has been accepted or paid.")

    if not charges_gst():
        gst_rate_percent = Decimal("0.00")
    subtotal = _round_inr(final_subtotal_inr)
    shipping = _round_inr(shipping_inr)
    gst_amount = _round_inr(subtotal * (gst_rate_percent / HUNDRED))
    total = _round_inr(subtotal + gst_amount + shipping)

    settings_obj = QuotationSettings.get_solo()
    hours = expiry_hours if expiry_hours is not None else settings_obj.default_expiry_hours
    expires_at = timezone.now() + timedelta(hours=hours)

    locked.final_subtotal_inr = subtotal
    locked.gst_rate_percent = gst_rate_percent
    locked.gst_amount_inr = gst_amount
    locked.shipping_inr = shipping
    locked.final_total_inr = total
    locked.staff_notes = staff_notes.strip()
    locked.expires_at = expires_at
    locked.save(
        update_fields=[
            "final_subtotal_inr",
            "gst_rate_percent",
            "gst_amount_inr",
            "shipping_inr",
            "final_total_inr",
            "staff_notes",
            "expires_at",
            "updated_at",
        ]
    )

    updated = transition_quote(
        locked,
        QuoteRequest.STATUS_QUOTED,
        actor=actor,
        reason=f"Quoted INR {total}",
    )
    _send_quote_email(
        quote=updated,
        subject=f"Your AVN Nexora Quote {updated.quote_number} is Ready",
        body=(
            f"Your custom print quote {updated.quote_number} is ready for review.\n"
            f"Total: INR {updated.final_total_inr} (valid until {updated.expires_at}).\n"
            f"Notes: {updated.staff_notes or 'None'}"
        ),
    )
    return updated


def accept_quote(*, quote: QuoteRequest, user: Any) -> QuoteRequest:
    assert_quote_access(quote, user=user)
    if quote.customer_id != user.pk:
        raise QuotePermissionError("Only the quote owner can accept this quote.")

    if quote.expires_at and quote.expires_at <= timezone.now():
        if quote.status in (
            QuoteRequest.STATUS_SUBMITTED,
            QuoteRequest.STATUS_UNDER_REVIEW,
            QuoteRequest.STATUS_QUOTED,
            QuoteRequest.STATUS_REVISION_REQUESTED,
        ):
            transition_quote(quote, QuoteRequest.STATUS_EXPIRED, actor=user, reason="Quote expired")
        raise QuoteTransitionError("This quote has expired and cannot be accepted.")

    return transition_quote(
        quote,
        QuoteRequest.STATUS_ACCEPTED,
        actor=user,
        reason="Customer accepted quote",
    )


@transaction.atomic
def request_quote_revision(
    *,
    quote: QuoteRequest,
    user: Any,
    customer_notes: str,
) -> QuoteRequest:
    assert_quote_access(quote, user=user)
    if quote.customer_id != user.pk:
        raise QuotePermissionError("Only the quote owner can request a revision.")

    locked = QuoteRequest.objects.select_for_update().get(pk=quote.pk)
    locked.customer_notes = customer_notes.strip()
    locked.save(update_fields=["customer_notes", "updated_at"])
    return transition_quote(
        locked,
        QuoteRequest.STATUS_REVISION_REQUESTED,
        actor=user,
        reason="Customer requested revision",
    )


@transaction.atomic
def reject_quote(*, quote: QuoteRequest, actor: Any, reason: str = "") -> QuoteRequest:
    assert_quote_access(quote, user=actor)
    return transition_quote(
        quote,
        QuoteRequest.STATUS_REJECTED,
        actor=actor,
        reason=reason or "Quote rejected",
    )


@transaction.atomic
def _order_for_accepted_quote(
    *,
    quote: QuoteRequest,
    user: Any,
    address_data: dict[str, str],
) -> tuple[QuoteRequest, Any]:
    assert_quote_access(quote, user=user)
    if quote.customer_id != user.pk:
        raise QuotePermissionError("Only the quote owner can pay for this quote.")

    locked = QuoteRequest.objects.select_for_update().get(pk=quote.pk)
    if locked.status != QuoteRequest.STATUS_ACCEPTED:
        raise QuoteTransitionError("Only accepted quotes can proceed to checkout.")
    if locked.final_subtotal_inr is None or locked.final_total_inr is None:
        raise QuoteTransitionError("Quote has no finalized price.")

    ctx = get_configuration_pricing_context(
        configuration_id=str(locked.configuration_id),
        user=user,
    )

    if locked.order_id is None:
        if problem := delivery_area_problem(address_data["pin_code"]):
            raise QuoteTransitionError(problem)
        order = create_order_from_quote(
            user_id=user.pk,
            customer_email=locked.customer_email,
            address_data=address_data,
            quote_number=locked.quote_number,
            item_name=f"Custom 3D Print ({ctx['material_name']})",
            variant_title=f"{ctx['finish_name']}, {ctx['infill_percent']}% infill",
            quantity=int(ctx["quantity"]),
            subtotal_inr=locked.final_subtotal_inr,
            gst_rate=locked.gst_rate_percent,
            tax_inr=locked.gst_amount_inr or Decimal("0.00"),
            shipping_inr=locked.shipping_inr,
            total_inr=locked.final_total_inr,
            actor=user,
        )
        locked.order_id = order.pk
        locked.save(update_fields=["order_id", "updated_at"])
    else:
        order = get_order_by_id(locked.order_id)

    return locked, order


def checkout_accepted_quote(
    *, quote: QuoteRequest, user: Any, address_data: dict[str, str],
    provider: PaymentProvider | None = None,
) -> dict[str, Any]:
    """Create or reuse the order and then initiate the payment outside the quote lock."""
    provider = provider or get_checkout_provider()
    if provider is None:
        raise QuoteTransitionError("Online payment is temporarily unavailable.")
    locked, order = _order_for_accepted_quote(quote=quote, user=user, address_data=address_data)
    payment_obj = initiate_payment(order=order, provider=provider)
    provider_name = "fake" if "fake" in payment_obj.provider else payment_obj.provider
    return {
        "quote_id": str(locked.id),
        "quote_number": locked.quote_number,
        "order_id": order.pk,
        "order_number": order.order_number,
        "payment": {
            "provider": provider_name,
            **checkout_payment_payload(payment_obj, provider),
            "amount_inr": str(payment_obj.amount_inr),
        },
    }


def mark_quote_paid_for_order(*, order_id: int, actor: Any = None) -> None:
    """Transition an accepted QuoteRequest linked to order_id to 'paid'."""
    quote = QuoteRequest.objects.filter(
        order_id=order_id,
        status=QuoteRequest.STATUS_ACCEPTED,
    ).first()
    if quote is not None:
        transition_quote(
            quote,
            QuoteRequest.STATUS_PAID,
            actor=actor,
            reason=f"Order #{order_id} paid",
        )


def expire_stale_quotes() -> int:
    """Expire open quotes whose expires_at has passed."""
    now = timezone.now()
    stale = QuoteRequest.objects.filter(
        status__in=[
            QuoteRequest.STATUS_SUBMITTED,
            QuoteRequest.STATUS_UNDER_REVIEW,
            QuoteRequest.STATUS_QUOTED,
            QuoteRequest.STATUS_REVISION_REQUESTED,
        ],
        expires_at__isnull=False,
        expires_at__lte=now,
    )
    count = 0
    for q in stale:
        transition_quote(q, QuoteRequest.STATUS_EXPIRED, reason="Expired automatically")
        count += 1
    return count


def get_paid_quote_job_context(order_id: int) -> dict[str, Any] | None:
    """Return manufacturing PrintJob context if order_id belongs to a paid QuoteRequest."""
    quote = QuoteRequest.objects.filter(order_id=order_id).first()
    if quote is None:
        return None

    cfg = get_configuration_full_snapshot(str(quote.configuration_id))
    est = (quote.auto_estimate_snapshot or {}).get("estimate", {})
    return {
        "order_id": order_id,
        "quote_id": str(quote.id),
        "quote_number": quote.quote_number,
        "model_file_id": cfg["model_file_id"],
        "material_code": cfg["material_code"],
        "color_name": cfg["color_name"],
        "settings_snapshot": cfg,
        "estimated_grams": str(est.get("estimated_grams", "0.0000")),
        "estimated_time_hours": str(est.get("estimated_hours", "0.0000")),
        "priority": 2 if cfg.get("delivery_code") == "express" else 3,
    }


def get_quote_financial_summary(order_id: int) -> dict[str, Any] | None:
    """Return quoted subtotal & customer email for an order_id."""
    quote = QuoteRequest.objects.filter(order_id=order_id).first()
    if quote is None:
        return None
    return {
        "quote_id": str(quote.id),
        "quote_number": quote.quote_number,
        "customer_email": quote.customer_email,
        "quoted_subtotal_inr": str(quote.final_subtotal_inr or Decimal("0.00")),
    }

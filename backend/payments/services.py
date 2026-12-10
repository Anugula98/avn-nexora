from __future__ import annotations

import threading
from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from integrations.payment import (
    FakePaymentProvider,
    PaymentProvider,
    RazorpayPaymentProvider,
    get_payment_provider,
)
from orders.models import Order
from orders.services import cancel_order, transition
from payments.models import Payment, PaymentEvent, ReconciliationMismatch, Refund
from promotions.services import release_coupon_redemption

_sqlite_db_lock = threading.Lock()


def _checkout_key(provider: PaymentProvider) -> str:
    if isinstance(provider, RazorpayPaymentProvider):
        return provider.key_id
    # The e2e stack's fake checkout (payments/e2e.py); never offered anywhere else.
    if isinstance(provider, FakePaymentProvider) and getattr(settings, "E2E", False):
        return "fake_e2e"
    return ""


def checkout_payment_payload(payment: Payment, provider: PaymentProvider) -> dict[str, Any]:
    return {
        "provider_order_id": payment.provider_order_id,
        "amount_paise": int(payment.amount_inr * 100),
        "currency": payment.currency,
        "status": payment.status,
        "checkout_key": _checkout_key(provider),
    }


def _get_pay_lock(key: str) -> threading.Lock:
    return _sqlite_db_lock


def initiate_payment(
    *,
    order: Order,
    provider: PaymentProvider | None = None,
) -> Payment:
    """Create or reuse a server-side Payment order for a pending_payment Order."""
    def create_or_reuse() -> Payment:
        with transaction.atomic():
            locked = Order.objects.select_for_update().get(pk=order.pk)
            payments = Payment.objects.filter(order_id=locked.pk)
            if locked.status == Order.STATUS_PAID:
                if captured := payments.filter(status=Payment.STATUS_CAPTURED).first():
                    return captured
            if locked.status != Order.STATUS_PENDING_PAYMENT:
                raise ValidationError("Order is not awaiting payment.")
            if pending := payments.filter(status=Payment.STATUS_CREATED).first():
                return pending

            prov = provider or get_payment_provider()
            amount_paise = int(locked.total_inr * 100)
            gateway_order = prov.create_order(amount_paise, "INR", locked.order_number)
            if gateway_order.amount_paise != amount_paise or gateway_order.currency != "INR":
                raise ValidationError("The gateway amount does not match the order.")
            return Payment.objects.create(
                order_id=locked.pk,
                provider=type(prov).__name__.lower(),
                provider_order_id=gateway_order.provider_order_id,
                amount_inr=locked.total_inr,
                currency="INR",
                status=Payment.STATUS_CREATED,
                raw_response_ref=locked.order_number,
            )

    if connection.vendor == "sqlite":
        with _get_pay_lock(order.order_number):
            return create_or_reuse()
    return create_or_reuse()


def mark_payment_captured(
    *,
    provider_order_id: str,
    provider_payment_id: str,
    actor: Any = None,
) -> Payment:
    """Idempotently mark payment captured and transition order to paid exactly once."""

    def _do_capture() -> Payment:
        with transaction.atomic():
            payment = (
                Payment.objects.select_for_update()
                .filter(provider_order_id=provider_order_id)
                .first()
            )
            if payment is None:
                raise ValidationError("Payment order not found.")
            if payment.status == Payment.STATUS_CAPTURED:
                return payment

            payment.provider_payment_id = provider_payment_id
            payment.status = Payment.STATUS_CAPTURED
            payment.save(update_fields=["provider_payment_id", "status", "updated_at"])

            order = Order.objects.select_for_update().get(pk=payment.order_id)
            if order.status == Order.STATUS_PENDING_PAYMENT:
                transition(
                    order.pk,
                    Order.STATUS_PAID,
                    actor=actor,
                    reason=f"Payment captured ({provider_payment_id})",
                )
                from invoices.tasks import issue_invoice_for_order_task
                from manufacturing.services import create_print_job_for_paid_order
                from quotations.services import mark_quote_paid_for_order

                issue_invoice_for_order_task.delay(order.pk)
                mark_quote_paid_for_order(order_id=order.pk, actor=actor)
                create_print_job_for_paid_order(order_id=order.pk, actor=actor)
            return payment

    if connection.vendor == "sqlite":
        with _get_pay_lock(provider_order_id):
            return _do_capture()
    return _do_capture()


def verify_and_capture_payment(
    *,
    provider_order_id: str,
    provider_payment_id: str,
    signature: str,
    actor: Any = None,
    provider: PaymentProvider | None = None,
) -> Payment:
    prov = provider or get_payment_provider()
    if not prov.verify_payment(provider_order_id, provider_payment_id, signature):
        raise ValidationError("Invalid payment signature.")
    if isinstance(prov, RazorpayPaymentProvider):
        payment = Payment.objects.filter(provider_order_id=provider_order_id).first()
        if payment is None:
            raise ValidationError("Payment order not found.")
        provider_payment = prov.fetch_payment(provider_payment_id)
        if (
            provider_payment.status != "captured"
            or provider_payment.provider_order_id != provider_order_id
            or provider_payment.amount_paise != int(payment.amount_inr * 100)
            or provider_payment.currency != payment.currency
        ):
            raise ValidationError("The payment has not been confirmed by the gateway.")
    return mark_payment_captured(
        provider_order_id=provider_order_id,
        provider_payment_id=provider_payment_id,
        actor=actor,
    )


def record_webhook_event(
    *,
    idempotency_key: str,
    event_type: str,
    provider_order_id: str,
    provider_payment_id: str = "",
) -> tuple[PaymentEvent | None, bool]:
    """Store webhook event idempotently. Returns (event, created)."""

    def _do_record() -> tuple[PaymentEvent | None, bool]:
        try:
            event = PaymentEvent.objects.create(
                idempotency_key=idempotency_key,
                event_type=event_type,
                provider_order_id=provider_order_id,
                provider_payment_id=provider_payment_id,
            )
            return event, True
        except IntegrityError:
            return None, False

    if connection.vendor == "sqlite":
        with _get_pay_lock(f"evt:{idempotency_key}"):
            return _do_record()
    return _do_record()


def process_payment_event(event_id: int) -> bool:
    """Process a recorded PaymentEvent idempotently."""
    event = PaymentEvent.objects.filter(pk=event_id).first()
    if event is None or event.processed:
        return False

    if event.event_type == "payment.captured":
        mark_payment_captured(
            provider_order_id=event.provider_order_id,
            provider_payment_id=event.provider_payment_id,
        )
    elif event.event_type == "payment.failed":
        Payment.objects.filter(
            provider_order_id=event.provider_order_id, status=Payment.STATUS_CREATED
        ).update(status=Payment.STATUS_FAILED)

    event.processed = True
    event.save(update_fields=["processed"])
    return True


def expire_unpaid_orders(*, expiry_minutes: int = 30) -> int:
    """Cancel expired pending_payment orders and release stock & coupon redemptions."""
    cutoff = timezone.now() - timedelta(minutes=expiry_minutes)
    stale_orders = list(
        Order.objects.filter(status=Order.STATUS_PENDING_PAYMENT, created_at__lte=cutoff)
    )
    count = 0
    for order in stale_orders:
        cancel_order(order.pk, reason="Unpaid order expired")
        release_coupon_redemption(order_id=order.pk)
        count += 1
    return count


def reconcile_payments(*, provider: PaymentProvider | None = None) -> int:
    """Compare captured local payments against provider records and flag mismatches."""
    prov = provider or get_payment_provider()
    captured = list(
        Payment.objects.filter(status=Payment.STATUS_CAPTURED).exclude(provider_payment_id="")
    )
    mismatches = 0
    for payment in captured:
        remote = prov.fetch_payment(payment.provider_payment_id)
        local_paise = int(Decimal(str(payment.amount_inr)) * 100)
        if remote.status != "captured" or (
            remote.amount_paise > 0 and remote.amount_paise != local_paise
        ):
            ReconciliationMismatch.objects.create(
                payment=payment,
                local_status=payment.status,
                provider_status=remote.status,
                local_amount_paise=local_paise,
                provider_amount_paise=remote.amount_paise,
            )
            mismatches += 1
    return mismatches


def issue_refund(
    *,
    order_id: int,
    amount_inr: Decimal,
    idempotency_key: str,
    reason: str = "",
    provider: PaymentProvider | None = None,
    return_request_id: int | None = None,
) -> Refund:
    """Idempotently issue a full or partial refund; never exceed captured payment amount.

    The idempotency key is checked again after the payment row is locked: two concurrent
    calls with the same key would otherwise both reach the provider before either insert
    hit the unique index (double refund at the gateway).
    """
    if amount_inr <= Decimal("0.00"):
        raise ValidationError("Refund amount must be greater than zero.")

    def _do_refund() -> Refund:
        with transaction.atomic():
            existing = Refund.objects.filter(idempotency_key=idempotency_key).first()
            if existing is not None:
                return existing

            payment = (
                Payment.objects.select_for_update()
                .filter(
                    order_id=order_id,
                    status__in=[Payment.STATUS_CAPTURED, Payment.STATUS_PARTIALLY_REFUNDED],
                )
                .first()
            )
            if payment is None:
                existing = Refund.objects.filter(idempotency_key=idempotency_key).first()
                if existing is not None:  # fully refunded by a concurrent same-key call
                    return existing
                raise ValidationError("No refundable captured payment found for order.")
            existing = Refund.objects.filter(idempotency_key=idempotency_key).first()
            if existing is not None:
                return existing

            already_refunded = sum((r.amount_inr for r in payment.refunds.all()), Decimal("0.00"))
            if already_refunded + amount_inr > payment.amount_inr:
                raise ValidationError("Total refunded amount cannot exceed paid amount.")

            prov = provider or get_payment_provider()
            prov_refund_id = prov.refund(payment.provider_payment_id, int(amount_inr * 100))

            refund = Refund.objects.create(
                payment=payment,
                provider_refund_id=prov_refund_id,
                idempotency_key=idempotency_key,
                return_request_id=return_request_id,
                amount_inr=amount_inr,
                reason=reason[:255],
                status="processed",
            )
            new_total_refunded = already_refunded + amount_inr
            payment.status = (
                Payment.STATUS_REFUNDED
                if new_total_refunded == payment.amount_inr
                else Payment.STATUS_PARTIALLY_REFUNDED
            )
            payment.save(update_fields=["status", "updated_at"])
            return refund

    if connection.vendor == "sqlite":
        with _get_pay_lock(f"refund:{order_id}"):
            return _do_refund()
    return _do_refund()

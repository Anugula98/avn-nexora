from __future__ import annotations

import http.client
import json
import logging
import threading
import urllib.error
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from audit.services import record_audit_event
from common.queueing import enqueue
from events.models import EventType
from events.services import emit
from integrations.payment import (
    FakePaymentProvider,
    PaymentProvider,
    ProviderPaymentStatus,
    RazorpayPaymentProvider,
    get_payment_provider,
)
from orders.models import Order
from orders.services import cancel_order, transition
from payments.models import Payment, PaymentEvent, ReconciliationMismatch, Refund
from promotions.services import release_coupon_redemption

logger = logging.getLogger(__name__)

_sqlite_db_lock = threading.Lock()

# Lost jobs are only looked for among recent payments; older ones show in /metrics for a person.
CATCH_UP_WINDOW = timedelta(days=7)

# Companies pay by bank transfer, which takes longer than the checkout.
COMPANY_PAYMENT_WINDOW = timedelta(days=7)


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
            # Refunded counts too: a late or repeated webhook must not undo a refund.
            if payment.status in (*REFUNDABLE_STATUSES, Payment.STATUS_REFUNDED):
                return payment

            payment.provider_payment_id = provider_payment_id
            payment.status = Payment.STATUS_CAPTURED
            payment.captured_at = timezone.now()
            payment.save(
                update_fields=["provider_payment_id", "status", "captured_at", "updated_at"]
            )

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

                enqueue(issue_invoice_for_order_task, order.pk)
                mark_quote_paid_for_order(order_id=order.pk, actor=actor)
                create_print_job_for_paid_order(order_id=order.pk, actor=actor)
            elif order.status == Order.STATUS_CANCELLED:
                # Paid after the order was cancelled (or expired): give the money back.
                transaction.on_commit(lambda: auto_refund_cancelled_order(order.pk))
            return payment

    if connection.vendor == "sqlite":
        with _get_pay_lock(provider_order_id):
            return _do_capture()
    return _do_capture()


@transaction.atomic
def record_bank_payment(
    *, order_id: int, reference: str, received_on: date, actor: Any = None
) -> Payment:
    """Finance saw the full amount of a company order in the bank account.

    An order that still waits becomes paid. One that was shipped on credit keeps its status.
    """
    from b2b.services import get_company_gstin_for_order, get_company_order_terms
    from invoices.tasks import issue_invoice_for_order_task

    reference = reference.strip()
    if not reference:
        raise ValidationError("The bank reference is required.")
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.pk not in get_company_order_terms([order.pk]):
        raise ValidationError("Only company orders can be paid by bank transfer.")
    if order.status in (Order.STATUS_CANCELLED, Order.STATUS_RETURNED, Order.STATUS_REFUNDED):
        raise ValidationError(f"The order is {order.get_status_display().lower()}.")
    if paid_order_ids().filter(order_id=order.pk).exists():
        raise ValidationError("The order is paid already.")
    today = timezone.localdate()
    if not timezone.localdate(order.created_at) <= received_on <= today:
        raise ValidationError("The payment date must be between the order date and today.")

    payment = Payment.objects.create(
        order_id=order.pk,
        provider=Payment.PROVIDER_BANK,
        provider_order_id=f"bank-{order.order_number}",
        amount_inr=order.total_inr,
        status=Payment.STATUS_CAPTURED,
        # provider_payment_id stays empty: the daily comparison would ask Razorpay for it.
        raw_response_ref=reference[:128],
        captured_at=timezone.now()
        if received_on == today
        else timezone.make_aware(datetime.combine(received_on, time(12))),
    )
    record_audit_event(
        action="create",
        model_name="payments.Payment",
        object_id=str(payment.pk),
        actor=actor,
        new_values={
            "order_number": order.order_number,
            "amount_inr": str(payment.amount_inr),
            "reference": payment.raw_response_ref,
        },
    )
    if order.status == Order.STATUS_PENDING_PAYMENT:
        transition(
            order.pk, Order.STATUS_PAID, actor=actor, reason=f"Bank transfer ({reference})"
        )
    enqueue(issue_invoice_for_order_task, order.pk, get_company_gstin_for_order(order.pk))
    return payment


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
    provider_refund_id: str = "",
) -> tuple[PaymentEvent | None, bool]:
    """Store webhook event idempotently. Returns (event, created)."""

    def _do_record() -> tuple[PaymentEvent | None, bool]:
        try:
            # Savepoint: without it a duplicate breaks the caller's whole transaction (PF1).
            with transaction.atomic():
                event = PaymentEvent.objects.create(
                    idempotency_key=idempotency_key,
                    event_type=event_type,
                    provider_order_id=provider_order_id,
                    provider_payment_id=provider_payment_id,
                    provider_refund_id=provider_refund_id,
                )
            return event, True
        except IntegrityError:
            return None, False

    if connection.vendor == "sqlite":
        with _get_pay_lock(f"evt:{idempotency_key}"):
            return _do_record()
    return _do_record()


def get_unprocessed_event(idempotency_key: str) -> PaymentEvent | None:
    """A stored event whose processing never finished, e.g. the broker was down."""
    return PaymentEvent.objects.filter(idempotency_key=idempotency_key, processed=False).first()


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
    elif event.event_type in ("refund.processed", "refund.failed"):
        status = event.event_type.split(".", 1)[1]
        if not apply_refund_status(provider_refund_id=event.provider_refund_id, status=status):
            # Webhook arrived before our refund row was committed: keep the event unprocessed
            # so the task retry (or the daily reconciliation) settles it later.
            return False

    event.processed = True
    event.save(update_fields=["processed"])
    return True


def process_waiting_events(*, older_than: timedelta = timedelta()) -> int:
    """Process webhooks that were stored but whose job was lost. Returns how many were finished."""
    now = timezone.now()
    waiting = PaymentEvent.objects.filter(
        processed=False, created_at__gte=now - CATCH_UP_WINDOW, created_at__lte=now - older_than
    )
    done = 0
    for pk in list(waiting.order_by("pk").values_list("pk", flat=True)):
        try:
            done += process_payment_event(pk)
        except Exception:  # noqa: BLE001 - one bad event must not hold up the others
            logger.exception("Payment event %s could not be processed", pk)
    return done


def payments_without_invoice(*, older_than: timedelta) -> QuerySet[Payment]:
    """Captured payments whose order still has no invoice."""
    from invoices.models import Invoice

    return Payment.objects.filter(
        status=Payment.STATUS_CAPTURED, captured_at__lte=timezone.now() - older_than
    ).exclude(order_id__in=Invoice.objects.values("order_id"))


def issue_missing_invoices(*, older_than: timedelta) -> int:
    """Issue invoices whose job was lost. Orders cancelled in the meantime get none.

    A company order on credit is due one when it is shipped, before any payment.
    """
    from b2b.services import company_order_ids
    from invoices.models import Invoice
    from invoices.services import issue_invoice_for_order

    since = timezone.now() - CATCH_UP_WINDOW
    done = 0
    missing = payments_without_invoice(older_than=older_than).filter(captured_at__gte=since)
    shipped_on_credit = Order.objects.filter(
        pk__in=company_order_ids(on_credit=True),
        status__in=(Order.STATUS_SHIPPED, Order.STATUS_DELIVERED),
        updated_at__gte=since,
        updated_at__lte=timezone.now() - older_than,
    ).exclude(pk__in=Invoice.objects.values("order_id"))
    order_ids = {
        *missing.values_list("order_id", flat=True),
        *shipped_on_credit.values_list("pk", flat=True),
    }
    for order_id in sorted(order_ids):
        if Order.objects.filter(pk=order_id, status=Order.STATUS_CANCELLED).exists():
            continue
        try:
            issue_invoice_for_order(order_id=order_id)
            done += 1
        except Exception:  # noqa: BLE001 - one bad order must not hold up the others
            logger.exception("Order %s still has no invoice", order_id)
    return done


def expire_unpaid_orders(*, expiry_minutes: int = 30) -> int:
    """Cancel expired pending_payment orders and release stock & coupon redemptions.

    A prepaid company order waits for COMPANY_PAYMENT_WINDOW; one on credit is never cancelled here.
    """
    from b2b.services import company_order_ids
    from notifications.events import UNPAID_EXPIRED

    cutoff = timezone.now() - timedelta(minutes=expiry_minutes)
    stale_orders = list(
        Order.objects.filter(
            ~Q(pk__in=company_order_ids(on_credit=True)),
            ~Q(
                pk__in=company_order_ids(on_credit=False),
                created_at__gt=timezone.now() - COMPANY_PAYMENT_WINDOW,
            ),
            status=Order.STATUS_PENDING_PAYMENT,
            created_at__lte=cutoff,
        )
    )
    count = 0
    for stale in stale_orders:
        with transaction.atomic():
            # Checked again under the lock: the customer may have paid since the list was read.
            order = Order.objects.select_for_update().get(pk=stale.pk)
            if order.status != Order.STATUS_PENDING_PAYMENT:
                continue
            cancel_order(order.pk, reason=UNPAID_EXPIRED)
            release_coupon_redemption(order_id=order.pk)
        count += 1
    return count


def reconcile_payments(*, provider: PaymentProvider | None = None) -> int:
    """Compare captured local payments against provider records and flag new mismatches.

    A payment that the provider does not know, such as one made with the test keys, is flagged
    too and does not stop the check of the others. Each difference is flagged once, not nightly.
    """
    prov = provider or get_payment_provider()
    captured = list(
        Payment.objects.filter(status=Payment.STATUS_CAPTURED).exclude(provider_payment_id="")
    )
    mismatches = 0
    for payment in captured:
        try:
            remote = prov.fetch_payment(payment.provider_payment_id)
        except urllib.error.HTTPError as exc:
            if exc.code not in (400, 404):
                raise  # keys refused or the provider is down: true for every payment
            remote = ProviderPaymentStatus(payment.provider_payment_id, "not_found", 0)
        local_paise = int(Decimal(str(payment.amount_inr)) * 100)
        if remote.status != "captured" or (
            remote.amount_paise > 0 and remote.amount_paise != local_paise
        ):
            difference = {
                "payment": payment,
                "local_status": payment.status,
                "provider_status": remote.status,
                "local_amount_paise": local_paise,
                "provider_amount_paise": remote.amount_paise,
            }
            if not ReconciliationMismatch.objects.filter(**difference).exists():
                ReconciliationMismatch.objects.create(**difference)
                mismatches += 1
    # Refunds still pending (a webhook was missed, or none can arrive): ask the provider.
    for pending in Refund.objects.filter(status=Refund.STATUS_PENDING).exclude(
        provider_refund_id=""
    ):
        try:
            remote_refund = prov.fetch_refund(pending.provider_refund_id)
        except urllib.error.HTTPError as exc:
            if exc.code not in (400, 404):
                raise
            logger.error("Razorpay does not know the pending refund %s", pending.pk)
            continue
        if remote_refund.status in (Refund.STATUS_PROCESSED, Refund.STATUS_FAILED):
            apply_refund_status(
                provider_refund_id=pending.provider_refund_id, status=remote_refund.status
            )
    return mismatches


def _refunded_total(payment: Payment) -> Decimal:
    """Money actually going back to the customer: every refund except failed ones."""
    return sum(
        (r.amount_inr for r in payment.refunds.exclude(status=Refund.STATUS_FAILED)),
        Decimal("0.00"),
    )


def _payment_status_after_refunds(payment: Payment) -> str:
    total = _refunded_total(payment)
    if total <= 0:
        return Payment.STATUS_CAPTURED
    if total >= payment.amount_inr:
        return Payment.STATUS_REFUNDED
    return Payment.STATUS_PARTIALLY_REFUNDED


@transaction.atomic
def apply_refund_status(*, provider_refund_id: str, status: str) -> bool:
    """Record the provider's final refund status. False if the refund is not known (yet).

    A failed refund stops counting as refunded: the payment status is recomputed and finance
    is flagged through a ReconciliationMismatch, since the customer has not been paid back.
    """
    refund = (
        Refund.objects.select_for_update().filter(provider_refund_id=provider_refund_id).first()
    )
    if refund is None:
        return False
    if refund.status == status or refund.status == Refund.STATUS_FAILED:
        return True  # duplicate, or already final
    refund.status = status
    refund.save(update_fields=["status"])
    if status == Refund.STATUS_FAILED:
        payment = Payment.objects.select_for_update().get(pk=refund.payment_id)
        payment.status = _payment_status_after_refunds(payment)
        payment.save(update_fields=["status", "updated_at"])
        ReconciliationMismatch.objects.create(
            payment=payment,
            local_status=payment.status,
            provider_status="refund_failed",
            local_amount_paise=int(refund.amount_inr * 100),
            provider_amount_paise=0,
        )
        record_audit_event(
            action="update",
            model_name="payments.Refund",
            object_id=str(refund.pk),
            new_values={"status": status, "provider_refund_id": provider_refund_id},
        )
    return True


def _provider_error_reason(exc: urllib.error.HTTPError) -> str:
    """Razorpay's error description from an HTTPError body, else the HTTP status."""
    try:
        body = json.loads(exc.read().decode("utf-8", errors="replace"))
        return str(body["error"]["description"])
    except Exception:  # noqa: BLE001 - any unreadable body falls back to the status line
        return f"HTTP {exc.code}"


def issue_refund(
    *,
    order_id: int,
    amount_inr: Decimal,
    idempotency_key: str,
    reason: str = "",
    provider: PaymentProvider | None = None,
    return_request_id: int | None = None,
    bank_reference: str = "",
) -> Refund:
    """Idempotently issue a full or partial refund; never exceed captured payment amount.

    A payment received by bank transfer is paid back by bank too: finance sends the money, then
    records it here with the bank reference (UTR). Nothing goes to a payment provider then.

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

            by_bank = payment.provider == Payment.PROVIDER_BANK
            reference = bank_reference.strip()
            if by_bank and not reference:
                raise ValidationError(BANK_REFUND_NEEDS_REFERENCE)
            if reference and not by_bank:
                raise ValidationError("A bank reference is only for orders paid by bank transfer.")

            already_refunded = _refunded_total(payment)
            if already_refunded + amount_inr > payment.amount_inr:
                raise ValidationError("Total refunded amount cannot exceed paid amount.")

            if by_bank:
                refund_id = f"bank-{payment.pk}-{reference}"[:128]
                if Refund.objects.filter(provider_refund_id=refund_id).exists():
                    raise ValidationError(f"Bank reference {reference} is recorded already.")
                return _save_refund(
                    payment=payment,
                    order_id=order_id,
                    provider_refund_id=refund_id,
                    status=Refund.STATUS_PROCESSED,  # the money has left the bank account
                    idempotency_key=idempotency_key,
                    return_request_id=return_request_id,
                    amount_inr=amount_inr,
                    reason=reason,
                    already_refunded=already_refunded,
                )

            prov = provider or get_payment_provider()
            try:
                prov_refund = prov.refund(
                    payment.provider_payment_id,
                    int(amount_inr * 100),
                    idempotency_key=idempotency_key,
                )
            except (OSError, http.client.HTTPException, ValueError, KeyError) as exc:
                # HTTPError, URLError, timeouts and resets are all OSErrors.
                if isinstance(exc, urllib.error.HTTPError) and exc.code < 500:
                    # Razorpay explains a refused refund in the body; surface it, not a 500.
                    reason_text = _provider_error_reason(exc)
                    logger.warning("Refund refused for order %s: %s", order_id, reason_text)
                    raise ValidationError(
                        f"Payment provider refused the refund: {reason_text}"
                    ) from exc
                # No usable answer: the refund may exist at the provider. A retry is safe because
                # it carries the same idempotency key.
                logger.error("Refund outcome unknown for order %s", order_id, exc_info=True)
                raise ValidationError(
                    "The payment provider did not confirm the refund, so it may have gone "
                    "through. Try again with the same decision and amount: the customer will "
                    "not be refunded twice."
                ) from exc

            return _save_refund(
                payment=payment,
                order_id=order_id,
                provider_refund_id=prov_refund.provider_refund_id,
                status=(
                    prov_refund.status
                    if prov_refund.status in dict(Refund.STATUS_CHOICES)
                    else Refund.STATUS_PENDING
                ),
                idempotency_key=idempotency_key,
                return_request_id=return_request_id,
                amount_inr=amount_inr,
                reason=reason,
                already_refunded=already_refunded,
            )

    if connection.vendor == "sqlite":
        with _get_pay_lock(f"refund:{order_id}"):
            return _do_refund()
    return _do_refund()


def _save_refund(
    *,
    payment: Payment,
    order_id: int,
    provider_refund_id: str,
    status: str,
    idempotency_key: str,
    return_request_id: int | None,
    amount_inr: Decimal,
    reason: str,
    already_refunded: Decimal,
) -> Refund:
    """Record a refund and its effects. Runs inside issue_refund's transaction, payment locked."""
    refund = Refund.objects.create(
        payment=payment,
        provider_refund_id=provider_refund_id,
        idempotency_key=idempotency_key,
        return_request_id=return_request_id,
        amount_inr=amount_inr,
        reason=reason[:255],
        status=status,
    )
    new_total_refunded = already_refunded + amount_inr
    payment.status = (
        Payment.STATUS_REFUNDED
        if new_total_refunded == payment.amount_inr
        else Payment.STATUS_PARTIALLY_REFUNDED
    )
    payment.save(update_fields=["status", "updated_at"])
    emit(
        EventType.REFUND_ISSUED,
        refund,
        {
            "order_id": order_id,
            "payment_id": payment.pk,
            "amount_inr": refund.amount_inr,
            "status": refund.status,  # the provider may still report a failure later
        },
    )
    from notifications.events import notify_order
    from notifications.models import EmailTemplate

    notify_order(
        EmailTemplate.EVENT_REFUND_ISSUED,
        payment.order,
        refund_amount_inr=refund.amount_inr,
    )
    return refund


BANK_REFUND_NEEDS_REFERENCE = (
    "This order was paid by bank transfer: pay the money back by bank transfer, then record it "
    "with the bank reference (UTR)."
)
REFUNDABLE_STATUSES = (Payment.STATUS_CAPTURED, Payment.STATUS_PARTIALLY_REFUNDED)


def paid_by_bank(order_id: int) -> bool:
    """True when the order's money came by bank transfer (so it goes back the same way)."""
    return Payment.objects.filter(order_id=order_id, provider=Payment.PROVIDER_BANK).exists()


def amount_left_to_refund(order_id: int) -> Decimal:
    """What is still paid and not yet given back on the order."""
    payment = Payment.objects.filter(order_id=order_id, status__in=REFUNDABLE_STATUSES).first()
    if payment is None:
        return Decimal("0.00")
    return payment.amount_inr - _refunded_total(payment)


def paid_order_ids() -> QuerySet[Any, Any]:
    """Ids of orders with a payment, as a subquery for lists."""
    paid = (*REFUNDABLE_STATUSES, Payment.STATUS_REFUNDED)
    return Payment.objects.filter(status__in=paid).values("order_id")


def credit_refund(refund: Refund, *, reason: str, items: Sequence[str] = ()) -> None:
    """Credit note for a refund. Never raises: without one, finance gets an open mismatch.

    The money has already moved, so a missing invoice or a failed credit note must not undo the
    refund record, and must not go unnoticed either.
    """
    from invoices.services import get_invoice_id_for_order, issue_credit_note

    payment = refund.payment
    invoice_id = get_invoice_id_for_order(payment.order_id)
    if invoice_id is not None:
        try:
            with transaction.atomic():
                issue_credit_note(
                    invoice_id=invoice_id,
                    amount_inr=refund.amount_inr,
                    reason=reason,
                    items=items,
                )
            return
        except Exception:  # noqa: BLE001 - reported below
            logger.exception("Credit note failed for refund %s", refund.pk)
    else:
        logger.warning("Refund %s has no credit note: the order has no invoice", refund.pk)
    ReconciliationMismatch.objects.get_or_create(
        payment=payment,
        provider_status="credit_note_missing",
        local_amount_paise=int(refund.amount_inr * 100),
        resolved=False,
        defaults={"local_status": payment.status, "provider_amount_paise": 0},
    )


def _credit_cancelled_order(order: Order, refund: Refund) -> None:
    """Credit a cancelled order once, also when its first refund failed and was repeated."""
    from invoices.models import CreditNote
    from invoices.services import get_invoice_id_for_order, send_refund_receipt

    if CreditNote.objects.filter(order_id=order.pk).exists():
        return
    if get_invoice_id_for_order(order.pk) is None and send_refund_receipt(
        order, amount_inr=refund.amount_inr, reference=refund.provider_refund_id
    ):
        return  # nothing to credit, and the customer has a document
    credit_refund(refund, reason="Order cancelled")


@transaction.atomic
def refund_cancelled_order(
    *, order_id: int, actor: Any = None, bank_reference: str = ""
) -> Refund | None:
    """Refund whatever is still captured on a cancelled order. None if nothing is left.

    For a bank-paid order, finance pays back first and gives the bank reference here.
    """
    order = Order.objects.get(pk=order_id)
    if order.status != Order.STATUS_CANCELLED:
        raise ValidationError("only cancelled orders can be refunded here; use Returns otherwise.")
    payment = (
        Payment.objects.select_for_update()
        .filter(order_id=order_id, status__in=REFUNDABLE_STATUSES)
        .first()
    )
    if payment is None:
        return None
    # A retry after a lost answer keeps its key (never pays twice). Once a refund is known to have
    # failed, the next attempt needs a new key, or it would only return the failed one.
    failed = payment.refunds.filter(status=Refund.STATUS_FAILED).count()
    refund = issue_refund(
        order_id=order_id,
        amount_inr=payment.amount_inr - _refunded_total(payment),
        idempotency_key=f"cancel:{payment.pk}:{failed}",
        reason="Order cancelled",
        bank_reference=bank_reference,
    )
    _credit_cancelled_order(order, refund)
    payment.mismatches.filter(
        resolved=False, provider_status__in=("refund_due", "refund_failed")
    ).update(resolved=True)
    record_audit_event(
        action="create",
        model_name="payments.Refund",
        object_id=str(refund.pk),
        actor=actor,
        new_values={
            "amount_inr": str(refund.amount_inr),
            "reason": refund.reason,
            "reference": refund.provider_refund_id,
        },
    )
    return refund


def auto_refund_cancelled_order(order_id: int) -> None:
    """Refund right after a cancellation. Never raises: a failure is flagged for finance."""
    try:
        refund_cancelled_order(order_id=order_id)
    except Exception:  # noqa: BLE001 - the order is already cancelled; report, do not break
        logger.exception("Cancelled order %s was not refunded", order_id)
        payment = Payment.objects.filter(order_id=order_id, status__in=REFUNDABLE_STATUSES).first()
        if payment is None:
            return
        ReconciliationMismatch.objects.get_or_create(
            payment=payment,
            provider_status="refund_due",
            resolved=False,
            defaults={
                "local_status": payment.status,
                "local_amount_paise": int((payment.amount_inr - _refunded_total(payment)) * 100),
                "provider_amount_paise": 0,
            },
        )


@transaction.atomic
def purge_processed_payment_events(*, older_than: timedelta) -> int:
    """Delete webhook records that were handled before ``older_than``; waiting ones stay.

    Their only later use is spotting a repeated webhook, which Razorpay stops sending after a day.
    """
    deleted, _ = PaymentEvent.objects.filter(
        processed=True, created_at__lt=timezone.now() - older_than
    ).delete()
    return deleted

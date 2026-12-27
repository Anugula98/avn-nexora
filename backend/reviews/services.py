"""Rules for customer reviews and questions. Staff publish or reject; they never edit the words."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Avg, Count
from django.utils import timezone

from audit.services import record_audit_event
from catalog.models import Product
from orders.models import Order, OrderLine
from reviews.models import ModerationStatus, ProductQuestion, ProductReview

#: Orders whose goods reached the customer, also when some came back later.
RECEIVED = (
    Order.STATUS_DELIVERED,
    Order.STATUS_RETURN_REQUESTED,
    Order.STATUS_RETURNED,
    Order.STATUS_REFUNDED,
)
MAX_OPEN_QUESTIONS = 10


def _display_name(user: Any) -> str:
    """Only the first name is shown in the shop."""
    words = (user.full_name or "").split()
    return words[0][:60] if words else "Customer"


def _received_order_id(user: Any, product: Product) -> int | None:
    """The customer's latest order of this product that was really delivered."""
    return (
        OrderLine.objects.filter(
            order__user_id=user.pk,
            order__status__in=RECEIVED,
            order__status_history__to_status=Order.STATUS_DELIVERED,
            variant__product=product,
        )
        .order_by("-order_id")
        .values_list("order_id", flat=True)
        .first()
    )


def can_review(user: Any, product: Product) -> bool:
    return _received_order_id(user, product) is not None


@transaction.atomic
def submit_review(
    *, user: Any, product: Product, rating: int, title: str = "", body: str = ""
) -> ProductReview:
    """Save the customer's review. Writing again replaces it, and staff read it again."""
    order_id = _received_order_id(user, product)
    if order_id is None:
        raise ValidationError("You can review a product after it was delivered to you.")
    review, _ = ProductReview.objects.update_or_create(
        product=product,
        customer=user,
        defaults={
            "order_id": order_id,
            "display_name": _display_name(user),
            "rating": rating,
            "title": title.strip(),
            "body": body.strip(),
            "status": ModerationStatus.PENDING,
            "staff_reply": "",
            "moderated_by": None,
            "moderated_at": None,
        },
    )
    return review


@transaction.atomic
def ask_question(*, user: Any, product: Product, question: str) -> ProductQuestion:
    waiting = ProductQuestion.objects.filter(customer=user, status=ModerationStatus.PENDING)
    if waiting.count() >= MAX_OPEN_QUESTIONS:
        raise ValidationError("You have several open questions. Please wait for our answers first.")
    return ProductQuestion.objects.create(
        product=product, customer=user, display_name=_display_name(user), question=question.strip()
    )


@transaction.atomic
def moderate(
    *, record: ProductReview | ProductQuestion, status: str, actor: Any, reply: str | None = None
) -> None:
    """Publish or reject, with the shop's reply (review) or answer (question)."""
    model = type(record)
    locked = model._default_manager.select_for_update().get(pk=record.pk)
    text = "staff_reply" if isinstance(locked, ProductReview) else "answer"
    old = {"status": locked.status, text: getattr(locked, text)}
    if reply is not None:
        setattr(locked, text, reply.strip())
    if (
        isinstance(locked, ProductQuestion)
        and status == ModerationStatus.PUBLISHED
        and not locked.answer
    ):
        raise ValidationError("Write an answer before you publish the question.")
    locked.status = status
    new = {"status": locked.status, text: getattr(locked, text)}
    if new == old:
        return
    locked.moderated_by = actor
    locked.moderated_at = timezone.now()
    locked.save(update_fields=["status", text, "moderated_by", "moderated_at", "updated_at"])
    record_audit_event(
        action="moderate",
        model_name=f"reviews.{model.__name__}",
        object_id=str(locked.pk),
        actor=actor,
        old_values=old,
        new_values=new,
    )


def rating_summary(product: Product) -> dict[str, Any]:
    """Average, number and spread of the published reviews. ``average`` is None without any."""
    shown = ProductReview.objects.filter(product=product, status=ModerationStatus.PUBLISHED)
    totals = shown.aggregate(average=Avg("rating"), count=Count("pk"))
    spread = {str(stars): 0 for stars in range(5, 0, -1)}
    for row in shown.order_by().values("rating").annotate(n=Count("pk")):
        spread[str(row["rating"])] = row["n"]
    average = totals["average"]
    return {
        "average": round(float(average), 1) if average is not None else None,
        "count": totals["count"],
        "spread": spread,
    }


def export_for_user(user: Any) -> dict[str, list[dict[str, Any]]]:
    """What the customer wrote, for the download of their own data."""
    return {
        "reviews": [
            {
                "product": r.product.name,
                "rating": r.rating,
                "title": r.title,
                "body": r.body,
                "created_at": r.created_at.isoformat(),
            }
            for r in ProductReview.objects.filter(customer=user).select_related("product")
        ],
        "questions": [
            {
                "product": q.product.name,
                "question": q.question,
                "created_at": q.created_at.isoformat(),
            }
            for q in ProductQuestion.objects.filter(customer=user).select_related("product")
        ],
    }


def delete_for_user(user: Any) -> None:
    """Closing an account removes the reviews and questions: they carry the customer's words."""
    ProductReview.objects.filter(customer=user).delete()
    ProductQuestion.objects.filter(customer=user).delete()

from __future__ import annotations

from typing import Any

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpRequest
from unfold.admin import ModelAdmin

from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin
from reviews.models import ModerationStatus, ProductQuestion, ProductReview
from reviews.services import moderate


class _ModeratedAdmin(LockedRecordsMixin, CSVAdminMixin, ModelAdmin):
    """Staff read, publish, reject and answer. What the customer wrote cannot be changed or added.

    Reviews that staff could type in themselves would not be reviews.
    """

    reply_field = ""
    list_select_related = ("product", "customer")
    list_filter: tuple[Any, ...] = ("status",)
    actions = [*CSVAdminMixin.actions, "publish_action", "reject_action"]

    def save_model(self, request: HttpRequest, obj: Any, form: Any, change: bool) -> None:
        moderate(
            record=obj,
            status=obj.status,
            actor=request.user,
            reply=getattr(obj, self.reply_field),
        )

    def _set_status(self, request: HttpRequest, queryset: QuerySet[Any], status: str) -> None:
        done = 0
        for record in queryset:
            try:
                moderate(record=record, status=status, actor=request.user)
            except ValidationError as exc:
                messages.error(request, f"{record}: {' '.join(exc.messages)}")
                continue
            done += 1
        if done:
            label = ModerationStatus(status).label.lower()
            messages.success(request, f"Marked {done} as {label}.")

    @admin.action(description="Publish selected", permissions=["change"])
    def publish_action(self, request: HttpRequest, queryset: QuerySet[Any]) -> None:
        self._set_status(request, queryset, ModerationStatus.PUBLISHED)

    @admin.action(description="Reject selected", permissions=["change"])
    def reject_action(self, request: HttpRequest, queryset: QuerySet[Any]) -> None:
        self._set_status(request, queryset, ModerationStatus.REJECTED)


class RepliedFilter(admin.SimpleListFilter):
    title = "shop reply"
    parameter_name = "replied"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [("no", "No reply yet"), ("yes", "Replied")]

    def queryset(self, request: HttpRequest, queryset: QuerySet[Any]) -> QuerySet[Any]:
        if self.value() == "no":
            return queryset.filter(staff_reply="")
        return queryset.exclude(staff_reply="") if self.value() == "yes" else queryset


@admin.register(ProductReview)
class ProductReviewAdmin(_ModeratedAdmin):
    reply_field = "staff_reply"
    editable_fields = ("status", "staff_reply")
    list_display = ("product", "stars", "title", "display_name", "status")
    list_filter = ("status", "rating", RepliedFilter)
    search_fields = (
        "product__name",
        "product__variants__sku",
        "customer__email",
        "display_name",
        "title",
        "body",
        "order__order_number",
    )

    @admin.display(description="Rating", ordering="rating")
    def stars(self, obj: ProductReview) -> str:
        return "★" * obj.rating + "☆" * (5 - obj.rating)


class QuestionForm(forms.ModelForm):
    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        published = data.get("status") == ModerationStatus.PUBLISHED
        if published and not (data.get("answer") or "").strip():
            self.add_error("answer", "Write an answer before you publish the question.")
        return data


@admin.register(ProductQuestion)
class ProductQuestionAdmin(_ModeratedAdmin):
    form = QuestionForm
    reply_field = "answer"
    editable_fields = ("status", "answer")
    list_display = ("product", "question", "display_name", "status")
    search_fields = (
        "product__name",
        "product__variants__sku",
        "customer__email",
        "question",
        "answer",
    )

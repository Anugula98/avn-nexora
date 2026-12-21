from decimal import Decimal

from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin, ReadOnlyInlineMixin, StaffRBACMixin
from quotations.models import QuotationSettings, QuoteRequest, QuoteStatusHistory


class SendQuoteForm(forms.Form):
    final_subtotal_inr = forms.DecimalField(
        label="Price without GST and delivery (INR)",
        min_value=Decimal("0.01"),
        max_digits=12,
        decimal_places=2,
    )
    shipping_inr = forms.DecimalField(
        label="Delivery (INR)", min_value=Decimal("0.00"), max_digits=12, decimal_places=2
    )
    staff_notes = forms.CharField(
        label="Note to the customer", required=False, widget=forms.Textarea(attrs={"rows": 4})
    )


class QuoteStatusHistoryInline(ReadOnlyInlineMixin, TabularInline):
    model = QuoteStatusHistory
    extra = 0
    fields = ("from_status", "to_status", "actor_email", "reason", "created_at")
    readonly_fields = fields


@admin.register(QuotationSettings)
class QuotationSettingsAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("default_expiry_hours", "review_sla_hours", "updated_at")


@admin.register(QuoteRequest)
class QuoteRequestAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_quotation",)
    list_display = (
        "quote_number",
        "customer_email",
        "status",
        "final_total_inr",
        "expires_at",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("quote_number", "customer_email")
    inlines = [QuoteStatusHistoryInline]
    actions = [
        *CSVAdminMixin.actions,
        "start_review_action",
        "send_quote_action",
        "reject_quotes_action",
    ]

    @admin.action(description="Start review of selected quotes", permissions=["manage_quotation"])
    def start_review_action(
        self, request: HttpRequest, queryset: QuerySet[QuoteRequest]
    ) -> None:
        from quotations.services import QuoteTransitionError, start_quote_review

        for quote in queryset:
            try:
                start_quote_review(quote=quote, actor=request.user)
                messages.success(request, f"{quote.quote_number}: review started.")
            except QuoteTransitionError as exc:
                messages.error(request, f"{quote.quote_number}: {exc}")

    @admin.action(description="Send a price for selected quote", permissions=["manage_quotation"])
    def send_quote_action(
        self, request: HttpRequest, queryset: QuerySet[QuoteRequest]
    ) -> HttpResponse | None:
        from quotations.services import QuoteTransitionError, send_manual_quote

        selected = request.POST.getlist(ACTION_CHECKBOX_NAME)
        quote = self.get_queryset(request).filter(pk__in=selected).first()
        if len(selected) != 1 or quote is None:
            messages.error(request, "Select a single quote to send a price for.")
            return None
        if request.POST.get("apply"):
            form = SendQuoteForm(request.POST)
            if form.is_valid():
                try:
                    quote = send_manual_quote(
                        quote=quote,
                        actor=request.user,
                        gst_rate_percent=quote.gst_rate_percent,
                        **form.cleaned_data,
                    )
                except QuoteTransitionError as exc:
                    messages.error(request, f"{quote.quote_number}: {exc}")
                    return None
                messages.success(
                    request, f"{quote.quote_number}: INR {quote.final_total_inr} sent."
                )
                return None
        else:
            form = SendQuoteForm(
                initial={
                    "final_subtotal_inr": quote.final_subtotal_inr,
                    "shipping_inr": quote.shipping_inr,
                    "staff_notes": quote.staff_notes,
                }
            )
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "quote": quote,
            "estimate": (quote.auto_estimate_snapshot or {}).get("total_inr", ""),
            "form": form,
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
            "title": f"Send a price for {quote.quote_number}",
        }
        return TemplateResponse(request, "admin/quotations/send_quote.html", context)

    @admin.action(description="Reject selected quotes", permissions=["manage_quotation"])
    def reject_quotes_action(
        self, request: HttpRequest, queryset: QuerySet[QuoteRequest]
    ) -> None:
        from quotations.services import QuoteTransitionError, reject_quote

        for quote in queryset:
            try:
                reject_quote(quote=quote, actor=request.user, reason="Rejected by staff")
                messages.success(request, f"{quote.quote_number}: rejected.")
            except QuoteTransitionError as exc:
                messages.error(request, f"{quote.quote_number}: {exc}")

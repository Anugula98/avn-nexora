from typing import Any

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html
from django.views.decorators.clickjacking import xframe_options_sameorigin
from unfold.admin import ModelAdmin

from checkout.models import Seller
from checkout.sellers import legal_name_warnings
from common.admin_mixins import CSVAdminMixin
from notifications.design import WITHOUT_ORDER, html_email, sample_order
from notifications.models import EmailOptOut, EmailTemplate, NotificationLog
from notifications.services import SAMPLE_CONTEXT, template_problem
from notifications.unsubscribe import OPTIONAL

NAMES = ", ".join("{" + name + "}" for name in SAMPLE_CONTEXT)


class EmailTemplateForm(forms.ModelForm):
    def clean_subject_template(self) -> str:
        return self._checked("subject_template")

    def clean_body_template(self) -> str:
        return self._checked("body_template")

    def _checked(self, name: str) -> str:
        text = str(self.cleaned_data[name])
        if problem := template_problem(text):
            raise forms.ValidationError(problem)
        return text


@admin.register(EmailTemplate)
class EmailTemplateAdmin(CSVAdminMixin, ModelAdmin):
    form = EmailTemplateForm
    list_display = ("event_key", "subject_template", "is_active", "preview_link", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("event_key", "subject_template")
    readonly_fields = ("preview",)

    def get_form(self, request: HttpRequest, obj: Any = None, **kwargs: Any) -> Any:
        kwargs["help_texts"] = {
            "body_template": (
                "The words above the order details. An empty line starts a new paragraph. A line "
                "like \"See your order: {order_link}\" becomes a button. The products, amounts, "
                "address and your contact details are added by themselves. Names you can use: "
                f"{NAMES}. Each email fills in only the names that belong to it; "
                "the others stay empty."
            ),
            "is_active": "Without the tick this email is not sent to anybody.",
        }
        return super().get_form(request, obj, **kwargs)

    def save_model(self, request: HttpRequest, obj: EmailTemplate, form: Any, change: bool) -> None:
        super().save_model(request, obj, form, change)
        texts = {Seller.PLACE_EMAILS: [obj.subject_template, obj.body_template]}
        for warning in legal_name_warnings(texts):
            messages.warning(request, warning)

    def get_urls(self) -> list[Any]:
        return [
            path(
                "<int:pk>/preview/",
                self.admin_site.admin_view(xframe_options_sameorigin(self.preview_view)),
                name="notifications_emailtemplate_preview",
            ),
            *super().get_urls(),
        ]

    def preview_view(self, request: HttpRequest, pk: int) -> HttpResponse:
        """The saved email as a customer sees it, with a made-up order. Sends nothing."""
        template = get_object_or_404(EmailTemplate, pk=pk)
        if not self.has_view_permission(request, template):
            return HttpResponse("You may not see this.", status=403)
        try:
            subject = template.subject_template.format_map(SAMPLE_CONTEXT)
            body = template.body_template.format_map(SAMPLE_CONTEXT)
        except (KeyError, ValueError, AttributeError, IndexError):
            return HttpResponse("These words have a mistake in a {name}.", status=200)
        return HttpResponse(
            html_email(
                event_key=template.event_key,
                subject=subject,
                body=body,
                order=None if template.event_key in WITHOUT_ORDER else sample_order(),
                name=SAMPLE_CONTEXT["customer_name"],
                unsubscribe=settings.FRONTEND_URL if template.event_key in OPTIONAL else "",
            )
        )

    @admin.display(description="Preview")
    def preview_link(self, obj: EmailTemplate) -> str:
        url = reverse("admin:notifications_emailtemplate_preview", args=[obj.pk])
        return format_html('<a href="{}" target="_blank" rel="noopener">Open</a>', url)

    @admin.display(description="Preview (as saved)")
    def preview(self, obj: EmailTemplate) -> str:
        if not obj.pk:
            return "Save first."
        url = reverse("admin:notifications_emailtemplate_preview", args=[obj.pk])
        return format_html(
            '<iframe src="{}" title="Preview of the email" '
            'style="width:100%;max-width:640px;height:760px;border:1px solid #c9d6dd"></iframe>',
            url,
        )


@admin.register(NotificationLog)
class NotificationLogAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("channel", "event_key", "recipient", "subject", "status", "attempts")
    list_filter = ("channel", "status", "event_key")
    search_fields = ("recipient", "subject", "event_key")


@admin.register(EmailOptOut)
class EmailOptOutAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("email", "created_at")
    search_fields = ("email",)

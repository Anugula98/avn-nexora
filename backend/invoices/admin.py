import io
import re
import zipfile

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.utils import timezone
from unfold.admin import ModelAdmin

from audit.services import record_audit_event
from common.admin_mixins import CSVAdminMixin
from invoices.models import CreditNote, Invoice, InvoiceCounter
from invoices.services import read_invoice_pdf

#: One ZIP holds at most this many invoices, so a request stays well within memory and time.
MAX_PDFS_PER_ZIP = 500


@admin.register(InvoiceCounter)
class InvoiceCounterAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("financial_year", "doc_type", "prefix", "last_number")
    list_filter = ("financial_year", "doc_type")


@admin.register(Invoice)
class InvoiceAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("invoice_number", "financial_year", "order_id", "customer_email", "buyer_gstin")
    list_filter = ("financial_year",)
    search_fields = ("invoice_number", "customer_email", "buyer_gstin")
    date_hierarchy = "issued_at"  # pick a year, month or day, then select all to download
    actions = [*CSVAdminMixin.actions, "download_pdfs"]

    @admin.action(
        permissions=["view"], description="Download the PDFs as one ZIP (to keep or print)"
    )
    def download_pdfs(
        self, request: HttpRequest, queryset: QuerySet[Invoice]
    ) -> HttpResponse | None:
        """The stored PDFs, unchanged. Print them all: unzip, select every file, Print."""
        count = queryset.count()
        if count > MAX_PDFS_PER_ZIP:
            self.message_user(
                request,
                f"{count} invoices selected: choose at most {MAX_PDFS_PER_ZIP}, for example one "
                "month with the dates above the list.",
                messages.ERROR,
            )
            return None
        buffer, missing = io.BytesIO(), []
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for invoice in queryset.select_related("order").order_by("invoice_number"):
                name = re.sub(r"[^A-Za-z0-9._-]+", "-", invoice.invoice_number)
                try:
                    archive.writestr(f"{name}.pdf", read_invoice_pdf(invoice))
                except FileNotFoundError:
                    missing.append(invoice.invoice_number)
            if missing:
                archive.writestr(
                    "MISSING.txt",
                    "These invoices have no file and not enough data to rebuild it:\n"
                    + "\n".join(missing)
                    + "\n",
                )
        record_audit_event(  # transaction-ok: a download changes nothing; it is only logged
            action="invoices_downloaded",
            model_name="invoices.Invoice",
            object_id="bulk",
            actor=request.user,
            new_values={"count": count, "missing": len(missing)},
        )
        stamp = timezone.localtime().strftime("%Y%m%d-%H%M")
        return HttpResponse(
            buffer.getvalue(),
            content_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="invoices-{stamp}.zip"'},
        )


@admin.register(CreditNote)
class CreditNoteAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("credit_note_number", "financial_year", "invoice", "order_id", "amount_inr")
    list_filter = ("financial_year",)
    search_fields = ("credit_note_number",)

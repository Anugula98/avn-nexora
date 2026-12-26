import io
import re
import zipfile

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.utils import timezone
from pypdf import PdfWriter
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
    search_fields = ("invoice_number", "customer_email", "buyer_gstin", "order__order_number")
    date_hierarchy = "issued_at"  # pick a year, month or day, then select all to download
    actions = [*CSVAdminMixin.actions, "download_pdfs", "download_one_pdf"]

    @admin.action(
        permissions=["view"], description="Download the PDFs as one ZIP (to keep or print)"
    )
    def download_pdfs(
        self, request: HttpRequest, queryset: QuerySet[Invoice]
    ) -> HttpResponse | None:
        """The stored PDFs, unchanged, one file each."""
        collected = self._collect_pdfs(request, queryset)
        if collected is None:
            return None
        pdfs, missing = collected
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for number, content in pdfs:
                archive.writestr(f"{re.sub(r'[^A-Za-z0-9._-]+', '-', number)}.pdf", content)
            if missing:
                archive.writestr(
                    "MISSING.txt",
                    "These invoices have no file and not enough data to rebuild it:\n"
                    + "\n".join(missing)
                    + "\n",
                )
        return self._file(request, buffer.getvalue(), "zip", len(pdfs), missing)

    @admin.action(
        permissions=["view"], description="Download the PDFs as one PDF (to print in one go)"
    )
    def download_one_pdf(
        self, request: HttpRequest, queryset: QuerySet[Invoice]
    ) -> HttpResponse | None:
        """The stored PDFs joined page after page, in invoice number order; none is redrawn."""
        collected = self._collect_pdfs(request, queryset)
        if collected is None:
            return None
        pdfs, missing = collected
        if not pdfs:
            self.message_user(request, "None of these invoices has a file.", messages.ERROR)
            return None
        writer = PdfWriter()
        for _, content in pdfs:
            writer.append(io.BytesIO(content))
        buffer = io.BytesIO()
        writer.write(buffer)
        return self._file(request, buffer.getvalue(), "pdf", len(pdfs), missing)

    def _collect_pdfs(
        self, request: HttpRequest, queryset: QuerySet[Invoice]
    ) -> tuple[list[tuple[str, bytes]], list[str]] | None:
        count = queryset.count()
        if count > MAX_PDFS_PER_ZIP:
            self.message_user(
                request,
                f"{count} invoices selected: choose at most {MAX_PDFS_PER_ZIP}, for example one "
                "month with the dates above the list.",
                messages.ERROR,
            )
            return None
        pdfs, missing = [], []
        for invoice in queryset.select_related("order").order_by("invoice_number"):
            try:
                pdfs.append((invoice.invoice_number, read_invoice_pdf(invoice)))
            except FileNotFoundError:
                missing.append(invoice.invoice_number)
        return pdfs, missing

    def _file(
        self, request: HttpRequest, content: bytes, kind: str, count: int, missing: list[str]
    ) -> HttpResponse:
        if missing:
            self.message_user(
                request,
                f"Left out, no file: {', '.join(missing)}.",
                messages.WARNING,
            )
        record_audit_event(  # transaction-ok: a download changes nothing; it is only logged
            action="invoices_downloaded",
            model_name="invoices.Invoice",
            object_id="bulk",
            actor=request.user,
            new_values={"count": count, "missing": len(missing), "as": kind},
        )
        stamp = timezone.localtime().strftime("%Y%m%d-%H%M")
        return HttpResponse(
            content,
            content_type="application/zip" if kind == "zip" else "application/pdf",
            headers={"Content-Disposition": f'attachment; filename="invoices-{stamp}.{kind}"'},
        )


@admin.register(CreditNote)
class CreditNoteAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("credit_note_number", "financial_year", "invoice", "order_id", "amount_inr")
    list_filter = ("financial_year",)
    search_fields = ("credit_note_number", "invoice__invoice_number", "order__order_number")

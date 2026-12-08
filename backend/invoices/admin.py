from django.contrib import admin
from unfold.admin import ModelAdmin

from common.admin_mixins import CSVAdminMixin
from invoices.models import CreditNote, Invoice, InvoiceCounter


@admin.register(InvoiceCounter)
class InvoiceCounterAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("financial_year", "doc_type", "prefix", "last_number")
    list_filter = ("financial_year", "doc_type")


@admin.register(Invoice)
class InvoiceAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("invoice_number", "financial_year", "order_id", "customer_email", "buyer_gstin")
    list_filter = ("financial_year",)
    search_fields = ("invoice_number", "customer_email", "buyer_gstin")


@admin.register(CreditNote)
class CreditNoteAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("credit_note_number", "financial_year", "invoice", "order_id", "amount_inr")
    list_filter = ("financial_year",)
    search_fields = ("credit_note_number",)

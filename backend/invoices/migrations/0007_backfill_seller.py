"""P1.1 Step 2 of 3: existing invoices and number series get the default seller."""

from django.db import migrations


def backfill(apps, schema_editor):
    Invoice = apps.get_model("invoices", "Invoice")
    InvoiceCounter = apps.get_model("invoices", "InvoiceCounter")
    Seller = apps.get_model("checkout", "Seller")
    if not (Invoice.objects.exists() or InvoiceCounter.objects.exists()):
        return
    seller = Seller.objects.filter(is_default=True).first()
    if seller is None:
        seller = Seller.objects.create(is_default=True)
    # Only the new column is written: numbers, amounts and snapshots stay as issued.
    Invoice.objects.filter(seller=None).update(seller=seller)
    InvoiceCounter.objects.filter(seller=None).update(seller=seller)
    # A prefix changed on the counter stays in use for the years to come.
    for doc_type, field in (("invoice", "invoice_prefix"), ("credit_note", "credit_note_prefix")):
        latest = InvoiceCounter.objects.filter(doc_type=doc_type).order_by("-financial_year").first()
        if latest is not None:
            setattr(seller, field, latest.prefix)
    seller.save()


class Migration(migrations.Migration):
    dependencies = [("invoices", "0006_seller")]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]

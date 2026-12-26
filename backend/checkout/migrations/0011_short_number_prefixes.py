"""PROD-047: GST allows 16 characters in an invoice number, which leaves 3 for the prefix.

Only future series change: a series that has started keeps the prefix in its counter.
"""

from django.db import migrations


def shorten(apps, schema_editor):
    Seller = apps.get_model("checkout", "Seller")
    for seller in Seller.objects.order_by("pk"):
        if len(seller.invoice_prefix) > 3:
            seller.invoice_prefix = "INV" if seller.is_default else f"I{seller.pk}"
        if len(seller.credit_note_prefix) > 3:
            seller.credit_note_prefix = "CN" if seller.is_default else f"C{seller.pk}"
        seller.save()


class Migration(migrations.Migration):
    dependencies = [
        ("checkout", "0010_alter_seller_address_alter_seller_bank_details_and_more"),
    ]

    operations = [migrations.RunPython(shorten, migrations.RunPython.noop)]

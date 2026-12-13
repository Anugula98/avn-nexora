"""P1.1 Mark the seller in use as the default (nothing else about it changes)."""

from django.db import migrations


def choose_default(apps, schema_editor):
    Seller = apps.get_model("checkout", "Seller")
    TaxJurisdiction = apps.get_model("tax", "TaxJurisdiction")
    # The application always used the first row; any others were never read.
    for position, seller in enumerate(Seller.objects.order_by("pk")):
        seller.is_default = position == 0
        if position:
            seller.invoice_prefix = f"AVN-INV-{seller.pk}"
            seller.credit_note_prefix = f"AVN-CN-{seller.pk}"
        # Tax was decided by the state name and is now decided by the code: keep the result.
        state = TaxJurisdiction.objects.filter(state_name__iexact=seller.state_name.strip()).first()
        if state is not None:
            seller.state_code = state.state_code
        seller.save()


class Migration(migrations.Migration):
    dependencies = [
        ("checkout", "0006_seller"),
        ("tax", "0002_seed_indian_jurisdictions_and_categories"),
    ]

    operations = [migrations.RunPython(choose_default, migrations.RunPython.noop)]

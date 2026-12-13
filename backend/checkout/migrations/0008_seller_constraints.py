"""P1.1 One default seller, and no shared number prefixes."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("checkout", "0007_choose_default_seller")]

    operations = [
        migrations.AlterField(
            "seller",
            "is_default",
            models.BooleanField(
                default=False, editable=False, help_text="The seller used for new orders."
            ),
        ),
        migrations.AlterField(
            "seller",
            "state_code",
            models.CharField(
                default="29",
                help_text="Two-digit GST state code. Decides CGST/SGST or IGST.",
                max_length=4,
            ),
        ),
        migrations.AlterField(
            "seller",
            "invoice_prefix",
            models.CharField(
                default="AVN-INV",
                help_text="Used from the next financial year: a year that has started keeps its "
                "series.",
                max_length=20,
                unique=True,
            ),
        ),
        migrations.AlterField(
            "seller",
            "credit_note_prefix",
            models.CharField(
                default="AVN-CN",
                help_text="As for the invoice prefix.",
                max_length=20,
                unique=True,
            ),
        ),
        migrations.AddConstraint(
            "seller",
            models.UniqueConstraint(
                condition=models.Q(("is_default", True)),
                fields=("is_default",),
                name="seller_one_default",
            ),
        ),
    ]

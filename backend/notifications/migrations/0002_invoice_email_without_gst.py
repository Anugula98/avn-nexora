from typing import Any

from django.db import migrations

OLD = ("GST Invoice Ready for Order {order_number}",
       "Your GST invoice {invoice_number} for order {order_number} is ready.")
NEW = ("Invoice Ready for Order {order_number}",
       "Your invoice {invoice_number} for order {order_number} is ready.")


def reword(apps: Any, schema_editor: Any) -> None:
    """A seller without a GSTIN sends no GST invoice (L-75). A text someone wrote stays."""
    apps.get_model("notifications", "EmailTemplate").objects.filter(
        event_key="invoice_ready", subject_template=OLD[0], body_template=OLD[1]
    ).update(subject_template=NEW[0], body_template=NEW[1])


class Migration(migrations.Migration):
    dependencies = [("notifications", "0001_initial")]

    operations = [migrations.RunPython(reword, migrations.RunPython.noop)]

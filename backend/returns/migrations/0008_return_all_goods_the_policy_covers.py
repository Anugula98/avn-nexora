"""The returns policy covers unopened filament and resin, and any defective item (owner,
2026-12-16), but the shop refused to take such a request. Staff still approve every return.

Only a list that nobody changed is extended.
"""

from django.db import migrations

OLD = {"printer", "scanner", "accessory", "spare_part"}
ADDED = ["filament", "resin", "printed_product"]


def extend(apps, schema_editor):
    for row in apps.get_model("returns", "ReturnPolicySettings").objects.all():
        types = row.eligible_product_types or []
        if set(types) == OLD:
            row.eligible_product_types = [*types, *ADDED]
            row.save(update_fields=["eligible_product_types"])


class Migration(migrations.Migration):
    dependencies = [("returns", "0007_warranty_shipping_charge")]
    operations = [migrations.RunPython(extend, migrations.RunPython.noop)]

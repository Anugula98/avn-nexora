"""Drop WarrantyClaim.support_ticket_id (PROD-110, approved 2026-12-21).

The column held a whole number, but support ticket ids are UUIDs, and no code ever wrote it.
A ticket already names its claim (SupportTicket.warranty_claim_id); the claim screen shows those.
A value typed in by hand would be lost, so the migration stops instead of dropping one.
"""

from django.db import migrations


def refuse_if_used(apps, schema_editor):
    claims = apps.get_model("returns", "WarrantyClaim").objects.exclude(support_ticket_id=None)
    used = list(claims.values_list("pk", "support_ticket_id")[:20])
    if used:
        raise RuntimeError(
            "WarrantyClaim.support_ticket_id holds values (claim, value): "
            f"{used}. Note them and clear the column before this migration."
        )


class Migration(migrations.Migration):
    dependencies = [("returns", "0008_return_all_goods_the_policy_covers")]

    operations = [
        migrations.RunPython(refuse_if_used, migrations.RunPython.noop),
        migrations.RemoveField(model_name="warrantyclaim", name="support_ticket_id"),
    ]

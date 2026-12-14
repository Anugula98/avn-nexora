from django.db import migrations
from django.db.models import Count


def keep_newest_default(apps, schema_editor):
    """Keep only the most recently changed default where a customer has several."""
    Address = apps.get_model("accounts", "Address")
    defaults = Address.objects.filter(is_default=True)
    repeated = defaults.order_by().values("user_id").annotate(n=Count("id")).filter(n__gt=1)
    for user_id in list(repeated.values_list("user_id", flat=True)):
        rows = defaults.filter(user_id=user_id).order_by("-updated_at", "-id")
        defaults.filter(user_id=user_id).exclude(pk=rows.first().pk).update(is_default=False)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_seed_admin_rbac_group")]

    operations = [migrations.RunPython(keep_newest_default, migrations.RunPython.noop)]

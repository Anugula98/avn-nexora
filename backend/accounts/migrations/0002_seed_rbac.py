from django.db import migrations


def seed_rbac(apps, schema_editor):
    from accounts.rbac import ensure_rbac_groups

    ensure_rbac_groups()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        migrations.RunPython(seed_rbac, reverse_code=migrations.RunPython.noop),
    ]

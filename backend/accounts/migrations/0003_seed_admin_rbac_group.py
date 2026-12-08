from django.db import migrations


def seed_admin_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    admin_group, _ = Group.objects.get_or_create(name="Admin")
    super_admin = Group.objects.filter(name="Super Admin").first()
    if super_admin is not None:
        admin_group.permissions.set(super_admin.permissions.all())
    else:
        custom_perms = Permission.objects.filter(
            content_type__app_label="accounts",
            content_type__model="user",
            codename__startswith="manage_",
        )
        admin_group.permissions.add(*custom_perms)


def unseed_admin_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name="Admin").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_seed_rbac"),
    ]

    operations = [
        migrations.RunPython(seed_admin_group, unseed_admin_group),
    ]

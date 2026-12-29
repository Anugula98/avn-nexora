"""Social media pages become rows: any number, in any order, each switched on or off.

The older fields stay as they are, so the version before this one keeps working.
"""

import django.db.models.deletion
from django.db import migrations, models

OLDER = ("instagram", "youtube", "facebook", "linkedin", "x")  # in the order the shop shows


def copy_links(apps, schema_editor):
    Link = apps.get_model("editorial", "SocialLink")
    for settings in apps.get_model("editorial", "SocialSettings").objects.all():
        if Link.objects.filter(settings=settings).exists():
            continue
        filled = [name for name in OLDER if getattr(settings, name)]
        Link.objects.bulk_create(
            Link(settings=settings, network=name, address=getattr(settings, name), position=number)
            for number, name in enumerate(filled, 1)
        )


class Migration(migrations.Migration):
    dependencies = [("editorial", "0011_service_active_and_more_photos")]

    operations = [
        migrations.AlterModelOptions(
            name="socialsettings",
            options={
                "verbose_name": "WhatsApp and social media",
                "verbose_name_plural": "WhatsApp and social media",
            },
        ),
        migrations.CreateModel(
            name="SocialLink",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "network",
                    models.CharField(
                        choices=[
                            ("instagram", "Instagram"),
                            ("youtube", "YouTube"),
                            ("facebook", "Facebook"),
                            ("linkedin", "LinkedIn"),
                            ("x", "X"),
                            ("pinterest", "Pinterest"),
                            ("telegram", "Telegram"),
                            ("threads", "Threads"),
                            ("other", "Other"),
                        ],
                        help_text="Decides the icon.",
                        max_length=20,
                    ),
                ),
                (
                    "name",
                    models.CharField(
                        blank=True,
                        help_text="Read out for the icon. Empty: the name of the network. Needed for Other.",
                        max_length=40,
                    ),
                ),
                (
                    "address",
                    models.CharField(
                        help_text="The name, such as @avnnexora, or the full https:// link. YouTube also asks the visitor to subscribe.",
                        max_length=200,
                        verbose_name="page",
                    ),
                ),
                (
                    "is_active",
                    models.BooleanField(
                        default=True,
                        help_text="Not ticked: it stays here, hidden from customers.",
                        verbose_name="active",
                    ),
                ),
                (
                    "position",
                    models.PositiveIntegerField(
                        default=0,
                        help_text="Lower numbers come first. 0 on a new link: last.",
                        verbose_name="order",
                    ),
                ),
                (
                    "settings",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="links",
                        to="editorial.socialsettings",
                    ),
                ),
            ],
            options={
                "verbose_name": "social media page",
                "ordering": ["position", "pk"],
            },
        ),
        migrations.RunPython(copy_links, migrations.RunPython.noop),
    ]

from typing import Any

import django.db.models.deletion
import django.utils.timezone
from decimal import Decimal
from django.db import migrations, models


def first_prices(apps: Any, schema_editor: Any) -> None:
    """Earlier changes were not kept: the present price counts from the day the SKU was made."""
    variant = apps.get_model("catalog", "ProductVariant")
    price = apps.get_model("catalog", "VariantPrice")
    price.objects.bulk_create(
        price(variant_id=pk, price_inr=amount, since=since)
        for pk, amount, since in variant.objects.values_list("pk", "price_inr", "created_at")
    )


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0022_variant_weight_and_package"),
    ]

    operations = [
        migrations.CreateModel(
            name="VariantPrice",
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
                    "price_inr",
                    models.DecimalField(
                        decimal_places=2, max_digits=12, verbose_name="price"
                    ),
                ),
                ("since", models.DateTimeField(default=django.utils.timezone.now)),
                (
                    "variant",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="selling_prices",
                        to="catalog.productvariant",
                    ),
                ),
            ],
            options={
                "verbose_name": "earlier price",
                "verbose_name_plural": "earlier prices",
                "ordering": ["-since", "-id"],
                "indexes": [
                    models.Index(
                        fields=["variant", "-since"], name="variant_price_since_idx"
                    )
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("price_inr__gte", Decimal("0"))),
                        name="variantprice_price_inr_gte0",
                    )
                ],
            },
        ),
        migrations.RunPython(first_prices, migrations.RunPython.noop),
    ]

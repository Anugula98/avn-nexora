from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0014_product_model_3d_url"),
        # Copies the pictures (0005) and stops if any is missing (0006).
        ("media_master", "0006_remove_old_media_tables"),
    ]

    operations = [migrations.DeleteModel("ProductMedia")]

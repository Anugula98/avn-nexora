from __future__ import annotations

from typing import Any

from django.db import migrations


def seed_media_defaults(apps: Any, schema_editor: Any) -> None:
    MediaFolder = apps.get_model("media_master", "MediaFolder")
    MediaTransformation = apps.get_model("media_master", "MediaTransformation")

    root, _ = MediaFolder.objects.get_or_create(
        code="avn-nexora",
        defaults={
            "name": "AVN Nexora Root",
            "folder_path": "avn-nexora/",
            "description": "Root Cloudinary folder for AVN Nexora",
            "is_active": True,
        },
    )

    folder_tree = [
        ("products", "Products", "avn-nexora/products/", "avn-nexora"),
        ("products-3d-printers", "3D Printers", "avn-nexora/products/3d-printers/", "products"),
        ("products-3d-scanners", "3D Scanners", "avn-nexora/products/3d-scanners/", "products"),
        ("products-filaments", "Filaments", "avn-nexora/products/filaments/", "products"),
        ("products-resins", "Resins", "avn-nexora/products/resins/", "products"),
        ("products-accessories", "Accessories", "avn-nexora/products/accessories/", "products"),
        ("products-spare-parts", "Spare Parts", "avn-nexora/products/spare-parts/", "products"),
        (
            "products-3d-printed",
            "3D Printed Products",
            "avn-nexora/products/3d-printed-products/",
            "products",
        ),
        ("products-services", "Services", "avn-nexora/products/services/", "products"),
        ("categories", "Categories", "avn-nexora/categories/", "avn-nexora"),
        ("categories-icons", "Category Icons", "avn-nexora/categories/icons/", "categories"),
        ("categories-banners", "Category Banners", "avn-nexora/categories/banners/", "categories"),
        ("brands", "Brands", "avn-nexora/brands/", "avn-nexora"),
        ("brands-logos", "Brand Logos", "avn-nexora/brands/logos/", "brands"),
        ("marketing", "Marketing", "avn-nexora/marketing/", "avn-nexora"),
        ("marketing-homepage", "Homepage Banners", "avn-nexora/marketing/homepage/", "marketing"),
        ("marketing-campaigns", "Campaigns", "avn-nexora/marketing/campaigns/", "marketing"),
        ("marketing-social", "Social Media", "avn-nexora/marketing/social-media/", "marketing"),
        ("videos", "Videos", "avn-nexora/videos/", "avn-nexora"),
        ("videos-product-demos", "Product Demos", "avn-nexora/videos/product-demos/", "videos"),
        (
            "videos-printing-process",
            "Printing Process",
            "avn-nexora/videos/printing-process/",
            "videos",
        ),
        ("videos-360-previews", "360 Previews", "avn-nexora/videos/360-previews/", "videos"),
        ("website", "Website", "avn-nexora/website/", "avn-nexora"),
        ("website-branding", "Website Branding", "avn-nexora/website/branding/", "website"),
        (
            "website-placeholders",
            "Website Placeholders",
            "avn-nexora/website/placeholders/",
            "website",
        ),
        (
            "customer-uploads-private",
            "Customer Private Uploads",
            "avn-nexora/customer-uploads/private/",
            "avn-nexora",
        ),
    ]

    by_code: dict[str, Any] = {"avn-nexora": root}
    for code, name, path, parent_code in folder_tree:
        obj, _ = MediaFolder.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "folder_path": path,
                "parent_folder": by_code.get(parent_code),
                "is_active": True,
            },
        )
        by_code[code] = obj

    presets = [
        ("product-card", "Product Card", "image", 400, 400, "fill"),
        ("product-thumbnail", "Product Thumbnail", "image", 200, 200, "fill"),
        ("product-detail", "Product Detail", "image", 1200, 1200, "limit"),
        ("product-zoom", "Product Zoom", "image", 1600, 1600, "limit"),
        ("category-card", "Category Card", "image", 800, 800, "fill"),
        ("category-banner", "Category Banner", "image", 1920, 600, "fill"),
        ("homepage-banner", "Homepage Banner", "image", 1920, 800, "fill"),
        ("mobile-banner", "Mobile Banner", "image", 1080, 1350, "fill"),
        ("brand-logo", "Brand Logo", "image", 256, 256, "fit"),
        ("colour-swatch", "Colour Swatch", "image", 80, 80, "fill"),
        ("video-thumbnail", "Video Thumbnail", "video", 1280, 720, "fill"),
    ]
    for code, name, rtype, w, h, crop in presets:
        MediaTransformation.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "resource_type": rtype,
                "width": w,
                "height": h,
                "crop_mode": crop,
                "gravity": "auto",
                "quality": "auto",
                "output_format": "auto",
                "device_pixel_ratio": "auto",
                "transformation_parameters": {},
                "is_active": True,
            },
        )


def reverse_seed(apps: Any, schema_editor: Any) -> None:
    MediaFolder = apps.get_model("media_master", "MediaFolder")
    MediaTransformation = apps.get_model("media_master", "MediaTransformation")
    MediaTransformation.objects.all().delete()
    MediaFolder.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ("media_master", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_media_defaults, reverse_seed),
    ]

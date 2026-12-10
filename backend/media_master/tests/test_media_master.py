from __future__ import annotations

import csv
import tempfile
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_CUSTOMER, ROLE_PRODUCT_MANAGER, ensure_rbac_groups
from catalog.models import Brand, Category, Product, ProductVariant
from media_master import services
from media_master.models import (
    CategoryMedia,
    MediaAsset,
    MediaFolder,
    MediaTransformation,
    MediaUploadHistory,
    ProductMedia,
    VariantMedia,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _media_master_api_enabled() -> None:
    """These tests cover the media_master feature itself, so they run with its API on.

    Since F1 the API is hidden behind the ``media_master_api`` flag (default off);
    common/tests/test_f1_scope_flags.py covers the hidden state.
    """
    from django.core.cache import cache

    from common.flags import set_flag

    cache.clear()
    set_flag("media_master_api", True)


def _make_catalog_entities(suffix: str = "1") -> tuple[Brand, Category, Product, ProductVariant]:
    brand, _ = Brand.objects.get_or_create(
        slug=f"mm-brand-{suffix}", defaults={"name": f"MM Brand {suffix}"}
    )
    cat, _ = Category.objects.get_or_create(
        slug=f"mm-cat-{suffix}", defaults={"name": f"MM Cat {suffix}"}
    )
    prod, _ = Product.objects.get_or_create(
        slug=f"mm-prod-{suffix}",
        defaults={
            "name": f"MM Product {suffix}",
            "product_type": "filament",
            "brand": brand,
            "category": cat,
        },
    )
    var, _ = ProductVariant.objects.get_or_create(
        sku=f"MM-SKU-{suffix}",
        defaults={"product": prod, "title": "1kg Black", "price_inr": Decimal("599.00")},
    )
    return brand, cat, prod, var


def test_seeded_folders_and_transformations() -> None:
    assert MediaFolder.objects.filter(code="products-filaments").exists()
    assert MediaTransformation.objects.count() >= 11
    for code in ["product-card", "product-detail", "brand-logo", "colour-swatch"]:
        assert MediaTransformation.objects.filter(code=code).exists()


def test_transformation_allowlist_validation() -> None:
    with pytest.raises(ValidationError):
        MediaTransformation.objects.create(
            code="bad-crop",
            name="Bad Crop",
            crop_mode="arbitrary_exec",
        )
    with pytest.raises(ValidationError):
        MediaTransformation.objects.create(
            code="bad-param",
            name="Bad Param",
            transformation_parameters={"raw_script": "bad"},
        )


def test_signed_upload_and_ssrf_and_file_validation(
    settings: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.CLOUDINARY_CLOUD_NAME = "demo-cloud"
    settings.CLOUDINARY_API_KEY = "demo-key"
    settings.CLOUDINARY_API_SECRET = "super-secret"

    monkeypatch.setattr("cloudinary.utils.api_sign_request", lambda params, secret: "mock-sig")
    signed = services.generate_signed_upload_params(
        folder_path="avn-nexora/products/filaments/"
    )
    assert signed["signature"] == "mock-sig"
    assert "api_secret" not in signed

    with pytest.raises(ValidationError):
        services.validate_upload_file("malware.exe", 1024)
    with pytest.raises(ValidationError):
        services.validate_remote_url("http://res.cloudinary.com/demo/image/upload/a.png")
    with pytest.raises(ValidationError):
        services.validate_remote_url("https://127.0.0.1/secret")
    with pytest.raises(ValidationError):
        services.validate_remote_url(
            "https://evil.example.com/a.png", require_allowed_cloudinary_domain=True
        )


def test_register_duplicate_detection_and_compensating_upload(
    settings: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.CLOUDINARY_CLOUD_NAME = "demo-cloud"
    settings.CLOUDINARY_API_KEY = "demo-key"
    settings.CLOUDINARY_API_SECRET = "super-secret"

    folder = MediaFolder.objects.get(code="products-filaments")
    asset = services.register_existing_asset(
        asset_code="ASSET-FIL-01",
        name="PLA+ Black",
        public_id="avn-nexora/products/filaments/pla-black",
        secure_url="https://res.cloudinary.com/demo-cloud/image/upload/v1/pla-black.webp",
        cloudinary_asset_id="cld-id-001",
        folder=folder,
        checksum="abc123checksum",
    )
    assert MediaUploadHistory.objects.filter(
        media_asset=asset, operation=MediaUploadHistory.OP_REGISTER
    ).exists()

    with pytest.raises(ValidationError):
        services.register_existing_asset(
            asset_code="ASSET-FIL-DUP",
            name="Dup",
            public_id="avn-nexora/products/filaments/dup",
            secure_url="https://res.cloudinary.com/demo-cloud/image/upload/v1/dup.webp",
            cloudinary_asset_id="cld-id-001",
        )

    destroyed: list[str] = []
    monkeypatch.setattr(
        "cloudinary.uploader.upload",
        lambda *args, **kwargs: {
            "asset_id": "cld-new-1",
            "public_id": "avn-nexora/products/filaments/fail-pid",
            "secure_url": "https://res.cloudinary.com/demo-cloud/image/upload/v1/fail-pid.png",
        },
    )
    monkeypatch.setattr(
        "cloudinary.uploader.destroy",
        lambda pid, **kwargs: destroyed.append(pid),
    )

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("DB failure")

    monkeypatch.setattr(MediaAsset.objects, "create", boom)
    fake_file = SimpleUploadedFile("spool.png", b"png-bytes", content_type="image/png")
    with pytest.raises(RuntimeError):
        services.upload_asset_to_cloudinary(
            file_obj=fake_file, asset_code="FAIL-1", name="Fail", folder=folder
        )
    assert destroyed == ["avn-nexora/products/filaments/fail-pid"]


def test_resolution_priority_primary_uniqueness_and_safe_delete() -> None:
    _, cat, prod, var = _make_catalog_entities("RES1")
    cat_asset = services.register_existing_asset(
        asset_code="CAT-PH-1",
        name="Category Placeholder",
        public_id="avn-nexora/categories/cat-ph",
        secure_url="https://res.cloudinary.com/demo/image/upload/v1/cat-ph.webp",
    )
    prod_asset = services.register_existing_asset(
        asset_code="PROD-1",
        name="Product Primary",
        public_id="avn-nexora/products/prod-1",
        secure_url="https://res.cloudinary.com/demo/image/upload/v1/prod-1.webp",
    )
    var_asset = services.register_existing_asset(
        asset_code="VAR-1",
        name="Variant Primary",
        public_id="avn-nexora/products/var-1",
        secure_url="https://res.cloudinary.com/demo/image/upload/v1/var-1.webp",
    )

    CategoryMedia.objects.create(
        category=cat, media_asset=cat_asset, media_role="primary", is_primary=True
    )
    res1 = services.resolve_variant_image(var.pk)
    assert res1["source"] == "category_placeholder"
    assert res1["is_generic_illustration"] is True

    ProductMedia.objects.create(
        product=prod, media_asset=prod_asset, media_role="primary", is_primary=True
    )
    res2 = services.resolve_variant_image(var.pk)
    assert res2["source"] == "product_fallback"
    assert res2["is_generic_illustration"] is True

    vm = VariantMedia.objects.create(
        variant=var, media_asset=var_asset, media_role="primary", is_primary=True
    )
    res3 = services.resolve_variant_image(var.pk, transformation_code="product-card")
    assert res3["source"] == "variant"
    assert res3["is_generic_illustration"] is False
    assert "w_400,h_400,c_fill" in res3["url"]

    with pytest.raises(IntegrityError), transaction.atomic():
        VariantMedia.objects.create(
            variant=var, media_asset=prod_asset, media_role="gallery", is_primary=True
        )

    with pytest.raises(ValidationError):
        services.safe_delete_asset(var_asset)

    vm.is_active = False
    vm.save(update_fields=["is_active"])
    services.safe_delete_asset(var_asset)
    var_asset.refresh_from_db()
    assert var_asset.is_active is False


def test_customer_private_upload_and_rbac_apis() -> None:
    ensure_rbac_groups()
    cust = User.objects.create_user(
        email="mediacust@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    cust.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    pm = User.objects.create_user(
        email="mediapm@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    pm.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))

    _, _, _, var = _make_catalog_entities("API1")
    anon = APIClient()
    assert anon.get(f"/api/v1/media/resolve/variant/{var.pk}/").status_code == 200
    assert anon.get("/api/v1/media/transformations/").status_code == 200
    assert anon.post("/api/v1/media/customer-upload/").status_code in (401, 403)

    c_client = APIClient()
    c_client.force_authenticate(user=cust)
    assert c_client.get("/api/v1/admin/media/assets/").status_code == 403
    assert c_client.get("/api/v1/admin/media/reports/").status_code == 403

    bad_file = SimpleUploadedFile("bad.exe", b"mz", content_type="application/octet-stream")
    assert (
        c_client.post("/api/v1/media/customer-upload/", {"file": bad_file}).status_code == 400
    )

    stl_file = SimpleUploadedFile("bracket.stl", b"solid bracket\nendsolid bracket\n")
    up_resp = c_client.post("/api/v1/media/customer-upload/", {"file": stl_file})
    assert up_resp.status_code == 201
    assert up_resp.json()["delivery_type"] == "private"

    pm_client = APIClient()
    pm_client.force_authenticate(user=pm)
    assert pm_client.get("/api/v1/admin/media/assets/").status_code == 200
    assert pm_client.get("/api/v1/admin/media/reports/").status_code == 200


def test_import_export_media_csv_all_9_types() -> None:
    brand, cat, prod, var = _make_catalog_entities("CSV1")
    datasets: dict[str, tuple[list[str], list[list[str]]]] = {
        "media_folders": (
            ["code", "name", "parent_folder_code", "folder_path", "description", "is_active"],
            [["csv-folder", "CSV Folder", "products", "avn-nexora/products/csv/", "Test", "true"]],
        ),
        "media_transformations": (
            [
                "code",
                "name",
                "description",
                "resource_type",
                "width",
                "height",
                "crop_mode",
                "gravity",
                "quality",
                "output_format",
                "device_pixel_ratio",
                "transformation_parameters",
                "is_active",
            ],
            [
                [
                    "csv-preset",
                    "CSV Preset",
                    "Test",
                    "image",
                    "300",
                    "300",
                    "fill",
                    "auto",
                    "auto",
                    "auto",
                    "auto",
                    "{}",
                    "true",
                ]
            ],
        ),
        "media_tags": (
            ["code", "name", "description", "is_active"],
            [["csv-tag", "CSV Tag", "Tag desc", "true"]],
        ),
        "media_assets": (
            [
                "asset_code",
                "name",
                "folder_code",
                "provider",
                "cloudinary_asset_id",
                "public_id",
                "secure_url",
                "resource_type",
                "delivery_type",
                "format",
                "width",
                "height",
                "checksum",
                "alt_text",
                "title",
                "copyright_owner",
                "license_type",
                "usage_rights_status",
                "upload_status",
                "verification_status",
                "is_active",
            ],
            [
                [
                    "CSV-ASSET-1",
                    "CSV Asset",
                    "csv-folder",
                    "cloudinary",
                    "cld-csv-1",
                    "avn-nexora/products/csv/asset-1",
                    "https://res.cloudinary.com/demo/image/upload/v1/asset-1.webp",
                    "image",
                    "upload",
                    "webp",
                    "800",
                    "800",
                    "chk-csv-1",
                    "Alt",
                    "Title",
                    "AVN",
                    "owned",
                    "approved",
                    "uploaded",
                    "approved",
                    "true",
                ]
            ],
        ),
        "media_asset_tags": (
            ["asset_code", "tag_code"],
            [["CSV-ASSET-1", "csv-tag"]],
        ),
        "product_media": (
            ["product_slug", "asset_code", "media_role", "position", "is_primary", "is_active"],
            [[prod.slug, "CSV-ASSET-1", "primary", "1", "true", "true"]],
        ),
        "variant_media": (
            ["variant_sku", "asset_code", "media_role", "position", "is_primary", "is_active"],
            [[var.sku, "CSV-ASSET-1", "primary", "1", "true", "true"]],
        ),
        "category_media": (
            ["category_slug", "asset_code", "media_role", "position", "is_primary", "is_active"],
            [[cat.slug, "CSV-ASSET-1", "primary", "1", "true", "true"]],
        ),
        "brand_media": (
            ["brand_slug", "asset_code", "media_role", "position", "is_primary", "is_active"],
            [[brand.slug, "CSV-ASSET-1", "logo", "1", "true", "true"]],
        ),
    }

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for dtype, (headers, rows) in datasets.items():
            fpath = tmp_dir / f"{dtype}.csv"
            with fpath.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(headers)
                writer.writerows(rows)

            call_command("import_media_csv", type=dtype, file=str(fpath), dry_run=True)
            call_command("import_media_csv", type=dtype, file=str(fpath))

            exp_path = tmp_dir / f"export_{dtype}.csv"
            call_command("import_media_csv", type=dtype, export=True, file=str(exp_path))
            assert exp_path.exists() and exp_path.stat().st_size > 0

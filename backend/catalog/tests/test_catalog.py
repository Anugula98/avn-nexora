import ast
import io
from decimal import Decimal
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_CUSTOMER, ROLE_PRODUCT_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from catalog.models import Brand, Category, Product, ProductVariant
from media_master.models import MediaLink

pytestmark = pytest.mark.django_db


def _make_user(email: str, role: str) -> User:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email=email, password="StrongPassword!2026", is_email_verified=True
    )
    user.groups.add(Group.objects.get(name=role))
    return user


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(0, 229, 255)).save(buf, format="PNG")
    return buf.getvalue()


def test_modular_monolith_no_cross_app_model_imports() -> None:
    backend_dir = Path(settings.BASE_DIR)
    apps = ("accounts", "audit", "common", "catalog", "inventory", "cart")
    for app in apps:
        for py_file in (backend_dir / app).rglob("*.py"):
            if (
                "migrations" in py_file.parts
                or "tests" in py_file.parts
                or "management" in py_file.parts
            ):
                continue
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    parts = node.module.split(".")
                    if (
                        len(parts) >= 2
                        and parts[0] in apps
                        and parts[0] != app
                        and parts[1] == "models"
                    ):
                        pytest.fail(f"{py_file} directly imports {node.module}")


def test_product_manager_creates_printer_with_media_and_customer_denied(
    tmp_path, settings, django_capture_on_commit_callbacks
) -> None:
    from checkout.sellers import get_default_seller

    seller = get_default_seller()
    seller.gstin = "29AABCA0000A1Z5"
    seller.save(update_fields=["gstin"])
    settings.MEDIA_ROOT = tmp_path
    pm = _make_user("pm@avnnexora.in", ROLE_PRODUCT_MANAGER)
    customer = _make_user("cust@avnnexora.in", ROLE_CUSTOMER)

    cust_client = APIClient()
    cust_client.force_authenticate(user=customer)
    assert (
        cust_client.post("/api/v1/admin/catalog/brands/", {"name": "X", "slug": "x"}).status_code
        == 403
    )
    assert cust_client.get("/api/v1/admin/catalog/products/").status_code == 403

    pm_client = APIClient()
    pm_client.force_authenticate(user=pm)

    b_res = pm_client.post(
        "/api/v1/admin/catalog/brands/", {"name": "Prusa", "slug": "prusa"}, format="json"
    )
    assert b_res.status_code == 201
    c_res = pm_client.post(
        "/api/v1/admin/catalog/categories/",
        {"name": "FDM Printers", "slug": "fdm-printers", "meta_title": "FDM"},
        format="json",
    )
    assert c_res.status_code == 201

    p_res = pm_client.post(
        "/api/v1/admin/catalog/products/",
        {
            "name": "Prusa MK4S",
            "slug": "prusa-mk4s",
            "product_type": "printer",
            "brand": b_res.json()["id"],
            "category": c_res.json()["id"],
            "short_description": "Reliable open-source 3D printer",
            "attributes": [
                {
                    "code": "build_volume",
                    "name": "Build Volume",
                    "value": "250x210x220",
                    "unit": "mm",
                }
            ],
        },
        format="json",
    )
    assert p_res.status_code == 201
    pid = p_res.json()["id"]

    v_res = pm_client.post(
        f"/api/v1/admin/catalog/products/{pid}/variants/",
        {
            "sku": "PRU-MK4S-01",
            "title": "Assembled",
            "price_inr": "95000.00",
            "gst_rate": "18.00",
            "hsn_code": "8477",
        },
        format="json",
    )
    assert v_res.status_code == 201

    img_file = SimpleUploadedFile("mk4s.png", _make_png_bytes(), content_type="image/png")
    # The smaller pictures are made by a background job, queued once the upload is committed.
    with django_capture_on_commit_callbacks(execute=True):
        m_res = pm_client.post(
            f"/api/v1/admin/catalog/products/{pid}/media/",
            {"file": img_file, "is_primary": "true"},
        )
    assert m_res.status_code == 201
    assert MediaLink.objects.get(pk=m_res.json()["id"]).media_asset.thumb_url != ""

    pub = APIClient()
    detail = pub.get("/api/v1/catalog/products/prusa-mk4s/")
    assert detail.status_code == 200
    assert detail.json()["variants"][0]["sku"] == "PRU-MK4S-01"
    assert detail.json()["variants"][0]["gst_rate"] == "18.00"
    assert AuditLog.objects.filter(model_name="catalog.Product", object_id=str(pid)).exists()


def test_search_filters_and_bounded_queries(django_assert_max_num_queries, settings) -> None:
    settings.DEBUG = True
    call_command("seed_demo_catalog")
    client = APIClient()

    # Partial term search + filters
    res = client.get("/api/v1/catalog/products/?q=PLA&material=PLA%2B&colour=Cyan&in_stock=true")
    assert res.status_code == 200
    assert res.json()["count"] >= 1

    # Suggestions
    sug = client.get("/api/v1/catalog/search/suggestions/?q=Nexora")
    assert sug.status_code == 200
    assert any("Nexora" in item["name"] for item in sug.json())

    # Bounded query count (no N+1). Two of them find what can be bought, which comes first.
    with django_assert_max_num_queries(13):
        list_res = client.get("/api/v1/catalog/products/")
        assert list_res.status_code == 200


def test_product_comparison_and_csv_import_export() -> None:
    brand = Brand.objects.create(name="CompareBrand", slug="compare-brand")
    cat = Category.objects.create(name="Printers", slug="compare-printers")
    p1 = Product.objects.create(
        name="Printer A", slug="printer-a", product_type="printer", brand=brand, category=cat
    )
    p2 = Product.objects.create(
        name="Printer B", slug="printer-b", product_type="printer", brand=brand, category=cat
    )
    p3 = Product.objects.create(
        name="Filament C", slug="filament-c", product_type="filament", brand=brand, category=cat
    )
    ProductVariant.objects.create(
        product=p1, sku="CMP-1", title="Std", price_inr=Decimal("10000.00")
    )
    ProductVariant.objects.create(
        product=p2, sku="CMP-2", title="Std", price_inr=Decimal("12000.00")
    )

    client = APIClient()
    ok = client.get(f"/api/v1/catalog/compare/?ids={p1.pk},{p2.pk}")
    assert ok.status_code == 200
    assert len(ok.json()["products"]) == 2

    mixed = client.get(f"/api/v1/catalog/compare/?ids={p1.pk},{p3.pk}")
    assert mixed.status_code == 400

    pm = _make_user("csvpm@avnnexora.in", ROLE_PRODUCT_MANAGER)
    pm_client = APIClient()
    pm_client.force_authenticate(user=pm)

    csv_payload = (
        "product_name,product_type,brand,category,sku,variant_title,price_inr,gst_rate,hsn_code,colour,material\n"
        "Good Filament,filament,eSUN,Filaments,CSV-GOOD-1,1kg,1199.00,18.00,3916,Red,PLA\n"
        "Bad Row,invalid_type,eSUN,Filaments,CSV-BAD-1,1kg,-50,18.00,3916,Red,PLA\n"
    )
    imp = pm_client.post(
        "/api/v1/admin/catalog/products/import-csv/", {"csv": csv_payload}, format="json"
    )
    assert imp.status_code == 200
    assert imp.json()["imported"] == 1
    assert len(imp.json()["errors"]) == 1
    assert imp.json()["errors"][0]["row"] == 3

    exp = pm_client.get("/api/v1/admin/catalog/products/export-csv/")
    assert exp.status_code == 200
    assert b"CSV-GOOD-1" in exp.content


def test_seed_demo_refuses_in_production(settings) -> None:
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("seed_demo_catalog")


def test_openapi_schema_and_docs() -> None:
    client = APIClient()
    assert client.get("/api/schema/").status_code == 200
    assert client.get("/api/docs/").status_code == 200


@pytest.mark.django_db
def test_variant_mrp_guardrail_flash_sale_and_facets() -> None:
    from datetime import timedelta
    from decimal import Decimal

    from django.core.exceptions import ValidationError
    from django.utils import timezone

    from catalog.models import AttributeDefinition, Brand, Category, Product, ProductVariant
    from catalog.services import set_product_attribute

    brand = Brand.objects.create(name="Prusa", slug="prusa")
    cat = Category.objects.create(name="3D Printers", slug="3d-printers-test")
    product = Product.objects.create(
        name="Prusa MK4S",
        slug="prusa-mk4s",
        product_type=Product.TYPE_PRINTER,
        brand=brand,
        category=cat,
    )
    set_product_attribute(product, "build_volume", "Build Volume", "250 x 210 x 220", "mm")
    now = timezone.now()
    variant = ProductVariant.objects.create(
        product=product,
        sku="MK4S-STD",
        title="Assembled",
        price_inr=Decimal("89999.00"),
        mrp_inr=Decimal("99999.00"),
        sale_price_inr=Decimal("84999.00"),
        sale_starts_at=now - timedelta(hours=1),
        sale_ends_at=now + timedelta(hours=1),
    )
    variant.full_clean()
    assert variant.effective_price_inr == Decimal("84999.00")

    variant.mrp_inr = Decimal("50000.00")
    with pytest.raises(ValidationError):
        variant.full_clean()

    client = APIClient()
    facets_res = client.get("/api/v1/catalog/facets/?product_type=printer")
    assert facets_res.status_code == 200
    payload = facets_res.json()
    assert any(item["value"] == "printer" for item in payload["product_types"])
    assert any(item["code"] == "build_volume" for item in payload["attribute_filters"])
    assert AttributeDefinition.objects.filter(code="build_volume").exists()


@pytest.mark.django_db
def test_admin_brand_import_runs_in_batches(client, settings):
    settings.CSV_IMPORT_BATCH_SIZE = 2
    admin_user = User.objects.create_superuser(
        email="batch-admin@example.com", password="pw12345!", full_name="Batch Admin"
    )
    client.force_login(admin_user)
    rows = "\n".join(f"Brand {i},brand-{i}" for i in range(5))
    upload = SimpleUploadedFile("brands.csv", f"name,slug\n{rows}\n".encode())
    url = "/admin/catalog/brand/import-csv/"

    resp = client.post(url, {"csv_file": upload})
    assert resp.status_code == 200
    assert resp.context["progress"]["done"] == 2
    assert Brand.objects.count() == 2

    resp = client.post(url, {"continue": "1"})
    assert resp.context["progress"]["done"] == 4

    resp = client.post(url, {"continue": "1"})
    assert resp.status_code == 302
    assert Brand.objects.count() == 5


@pytest.mark.django_db
def test_csv_import_allows_avn_draft_without_price() -> None:
    from decimal import Decimal

    from catalog.models import ProductVariant
    from catalog.services import import_products_csv

    csv_text = (
        "product_slug,product_name,product_type,brand,category,sku,variant_title,price_inr\n"
        "draft-asa,AVN Nexora ASA Filament,filament,AVN Nexora,"
        "engineering-filaments,AVN-DRAFT-0001,1 kg,\n"
    )
    res = import_products_csv(csv_text=csv_text, actor=None)
    assert res["imported"] == 1
    assert res["errors"] == []
    var = ProductVariant.objects.get(sku="AVN-DRAFT-0001")
    assert var.price_inr == Decimal("0.00")
    assert var.is_active is False
    assert var.product.is_active is False


def test_product_key_features_html_and_text() -> None:
    from catalog.serializers import AdminProductWriteSerializer, ProductDetailSerializer

    brand, _ = Brand.objects.get_or_create(slug="kf-brand", defaults={"name": "KF Brand"})
    cat, _ = Category.objects.get_or_create(slug="kf-cat", defaults={"name": "KF Cat"})

    html_features = "<ul><li>CoreXY 500mm/s motion</li><li>Auto bed leveling</li></ul>"
    ser = AdminProductWriteSerializer(
        data={
            "name": "KF Printer",
            "slug": "kf-printer",
            "product_type": Product.TYPE_PRINTER,
            "brand": brand.pk,
            "category": cat.pk,
            "key_features": html_features,
        }
    )
    assert ser.is_valid(), ser.errors
    prod = ser.save()
    assert prod.key_features == html_features
    detail = ProductDetailSerializer(prod).data
    assert detail["key_features"] == html_features

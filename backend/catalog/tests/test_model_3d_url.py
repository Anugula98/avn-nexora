import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_PRODUCT_MANAGER, ensure_rbac_groups
from catalog.admin import ProductAdminForm
from catalog.models import Brand, Category, Product
from catalog.validators import validate_model_3d_url

GOOD = "https://res.cloudinary.com/demo/raw/upload/avn-nexora/models/printer.glb"


@pytest.fixture
def product(db) -> Product:
    return Product.objects.create(
        name="Model printer",
        slug="model-printer",
        product_type=Product.TYPE_PRINTER,
        brand=Brand.objects.create(name="Model brand", slug="model-brand"),
        category=Category.objects.create(name="Model category", slug="model-category"),
    )


@pytest.mark.parametrize(
    "url",
    [
        "http://res.cloudinary.com/demo/raw/upload/printer.glb",
        "https://example.com/printer.glb",
        "https://res.cloudinary.com.example.com/printer.glb",
        "https://res.cloudinary.com@example.com/printer.glb",
        "https://res.cloudinary.com/demo/raw/upload/printer.gltf",
        "https://res.cloudinary.com/demo/raw/upload/printer.zip?file=.glb",
    ],
)
def test_rejects_other_hosts_and_formats(url: str) -> None:
    with pytest.raises(ValidationError):
        validate_model_3d_url(url)


def test_accepts_cloudinary_and_configured_hosts() -> None:
    validate_model_3d_url(GOOD)
    validate_model_3d_url(f"{GOOD}?v=2")
    with override_settings(CLOUDINARY_ALLOWED_DOMAINS=["media.example.com"]):
        validate_model_3d_url("https://media.example.com/printer.glb")
        with pytest.raises(ValidationError):
            validate_model_3d_url(GOOD)


def test_public_detail_exposes_the_url_and_defaults_to_empty(product: Product) -> None:
    url = reverse("catalog-product-detail", args=[product.slug])
    assert APIClient().get(url).json()["model_3d_url"] == ""
    Product.objects.filter(pk=product.pk).update(model_3d_url=GOOD)
    assert APIClient().get(url).json()["model_3d_url"] == GOOD


def test_staff_api_validates_the_url(product: Product) -> None:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email="model3d@example.com", password="StrongPassword!2026", is_email_verified=True
    )
    user.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
    client = APIClient()
    client.force_authenticate(user)
    url = f"/api/v1/admin/catalog/products/{product.pk}/"
    bad = client.patch(url, {"model_3d_url": "https://example.com/x.glb"}, format="json")
    assert bad.status_code == 400
    assert "model_3d_url" in bad.json()
    good = client.patch(url, {"model_3d_url": GOOD}, format="json")
    assert good.status_code == 200
    assert good.json()["model_3d_url"] == GOOD


def test_admin_form_offers_and_validates_the_field(product: Product) -> None:
    form = ProductAdminForm(instance=product, data={"model_3d_url": "https://example.com/x.glb"})
    assert "model_3d_url" in form.errors

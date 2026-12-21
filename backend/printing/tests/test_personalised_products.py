from __future__ import annotations

import io

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from PIL import Image
from rest_framework.test import APIClient

from accounts.rbac import ROLE_CUSTOMER, ROLE_QUOTATION_MANAGER, ensure_rbac_groups
from common.flags import is_enabled
from printing.models import PersonalisedOrder, PersonalisedProductType

User = get_user_model()

@pytest.fixture(autouse=True)
def _personalised_offered(settings):
    """The page is off by default (PROD-099); these tests use it."""
    settings.PERSONALISED_PRODUCTS_ENABLED = True



def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(6, 182, 212)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def tmp_private_storage(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private_storage"
    settings.CLOUDINARY_URL = ""
    settings.CLOUDINARY_CLOUD_NAME = ""
    settings.CLOUDINARY_API_KEY = ""
    settings.CLOUDINARY_API_SECRET = ""
    return settings.PRIVATE_STORAGE_ROOT


@pytest.mark.django_db
def test_personalised_order_approval_gate_visibility_and_uploads(tmp_private_storage):
    ensure_rbac_groups()
    call_command("seed_printing_options")

    # image_to_3d remains disabled behind feature flag
    assert is_enabled("image_to_3d") is False
    assert PersonalisedProductType.objects.count() >= 7

    customer = User.objects.create_user(
        email="pers_cust@example.com", password="StrongPassword123!"
    )
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    other = User.objects.create_user(email="pers_other@example.com", password="StrongPassword123!")
    other.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    staff = User.objects.create_user(email="pers_staff@example.com", password="StrongPassword123!")
    staff.groups.add(Group.objects.get(name=ROLE_QUOTATION_MANAGER))

    cust_client = APIClient()
    cust_client.force_authenticate(user=customer)
    other_client = APIClient()
    other_client.force_authenticate(user=other)
    staff_client = APIClient()
    staff_client.force_authenticate(user=staff)

    # 1. Create personalised order
    order_res = cust_client.post(
        "/api/v1/printing/personalised/orders/",
        {
            "product_type_code": "statues",
            "custom_text": "Anniversary statue",
            "option_values": {"height_mm": "150"},
        },
        format="json",
    )
    assert order_res.status_code == 201
    order_id = order_res.json()["id"]

    # 2. Cannot enter production before customer approval
    blocked_prod = staff_client.post(
        f"/api/v1/printing/admin/personalised/orders/{order_id}/start-production/"
    )
    assert blocked_prod.status_code == 400
    assert "before customer design approval" in blocked_prod.json()["detail"].lower()

    # 3. Reject inappropriate (.exe renamed as .png) & oversized uploads
    bad_exe = SimpleUploadedFile("bad.png", b"MZ\x90\x00" + b"\x00" * 64, content_type="image/png")
    bad_res = cust_client.post(
        f"/api/v1/printing/personalised/orders/{order_id}/assets/",
        {"file": bad_exe, "role": "customer_photo"},
        format="multipart",
    )
    assert bad_res.status_code == 400

    oversized = SimpleUploadedFile("huge.png", b"\x89PNG\r\n\x1a\n" + b"0" * (11 * 1024 * 1024))
    over_res = cust_client.post(
        f"/api/v1/printing/personalised/orders/{order_id}/assets/",
        {"file": oversized, "role": "customer_photo"},
        format="multipart",
    )
    assert over_res.status_code == 400

    # 4. Valid photo upload
    png_bytes = _make_png_bytes()
    good_photo = SimpleUploadedFile("ref.png", png_bytes, content_type="image/png")
    photo_res = cust_client.post(
        f"/api/v1/printing/personalised/orders/{order_id}/assets/",
        {"file": good_photo, "role": "customer_photo"},
        format="multipart",
    )
    assert photo_res.status_code == 201
    photo_id = photo_res.json()["id"]

    # 5. Other customer cannot view order or download asset (403)
    assert other_client.get(f"/api/v1/printing/personalised/orders/{order_id}/").status_code == 403
    assert (
        other_client.get(
            f"/api/v1/printing/personalised/assets/{photo_id}/download-url/"
        ).status_code
        == 403
    )
    assert (
        cust_client.get(
            f"/api/v1/printing/personalised/assets/{photo_id}/download-url/"
        ).status_code
        == 200
    )
    asset_url = cust_client.get(
        f"/api/v1/printing/personalised/assets/{photo_id}/download-url/"
    ).json()["download_url"]
    assert other_client.get(asset_url).status_code == 403
    downloaded = cust_client.get(asset_url)
    assert downloaded.status_code == 200
    assert b"".join(downloaded.streaming_content) == png_bytes
    assert (
        staff_client.get(
            f"/api/v1/printing/personalised/assets/{photo_id}/download-url/"
        ).status_code
        == 200
    )

    # 6. Staff preview -> customer revision -> staff v2 -> customer approve -> production starts
    prev1 = SimpleUploadedFile("preview1.png", png_bytes, content_type="image/png")
    assert (
        staff_client.post(
            f"/api/v1/printing/admin/personalised/orders/{order_id}/preview/",
            {"file": prev1, "notes": "Draft 1"},
            format="multipart",
        ).status_code
        == 200
    )
    assert (
        cust_client.post(
            f"/api/v1/printing/personalised/orders/{order_id}/request-revision/",
            {"notes": "Make base wider"},
            format="json",
        ).status_code
        == 200
    )
    # Still cannot enter production while revision_requested
    assert (
        staff_client.post(
            f"/api/v1/printing/admin/personalised/orders/{order_id}/start-production/"
        ).status_code
        == 400
    )

    prev2 = SimpleUploadedFile("preview2.png", png_bytes, content_type="image/png")
    assert (
        staff_client.post(
            f"/api/v1/printing/admin/personalised/orders/{order_id}/preview/",
            {"file": prev2, "notes": "Draft 2 with wider base"},
            format="multipart",
        ).status_code
        == 200
    )
    assert (
        cust_client.post(
            f"/api/v1/printing/personalised/orders/{order_id}/approve/",
            {"notes": "Looks great!"},
            format="json",
        ).status_code
        == 200
    )

    prod_res = staff_client.post(
        f"/api/v1/printing/admin/personalised/orders/{order_id}/start-production/"
    )
    assert prod_res.status_code == 200
    assert prod_res.json()["status"] == PersonalisedOrder.STATUS_IN_PRODUCTION
    assert len(prod_res.json()["revisions"]) == 6


@pytest.mark.django_db
def test_new_personalised_requests_wait_while_the_page_is_off(settings):
    """PROD-099: without a price or payment, no new requests are taken."""
    settings.PERSONALISED_PRODUCTS_ENABLED = False
    client = APIClient()
    assert client.get("/api/v1/printing/personalised/types/").status_code == 404
    client.force_authenticate(get_user_model().objects.create_user(email="c@demo.invalid"))
    created = client.post("/api/v1/printing/personalised/orders/", {}, format="json")
    assert created.status_code == 404
    assert client.get("/api/v1/printing/personalised/orders/").status_code == 200

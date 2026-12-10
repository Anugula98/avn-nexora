from __future__ import annotations

import struct
import time
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.rbac import ROLE_CUSTOMER, ROLE_QUOTATION_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from printing.models import ModelFile, PrintingStorageSettings
from printing.tasks import cleanup_abandoned_model_files

User = get_user_model()


def _make_binary_stl(triangle_count: int = 1) -> bytes:
    header = b"AVN Nexora Binary STL".ljust(80, b"\x00")
    count = struct.pack("<I", triangle_count)
    # 50 bytes per triangle: normal (12) + 3 vertices (36) + attribute byte count (2)
    triangles = (b"\x00" * 50) * triangle_count
    return header + count + triangles


def _make_valid_3mf() -> bytes:
    # Minimal ZIP local file header magic bytes + payload
    return b"PK\x03\x04\x14\x00\x00\x00\x08\x00" + b"\x00" * 40


def _make_valid_obj() -> bytes:
    return b"# Cube\nv 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n"


def _make_valid_step() -> bytes:
    return b"ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n"


@pytest.fixture
def tmp_private_storage(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private_storage"
    settings.CLOUDINARY_URL = ""
    settings.CLOUDINARY_CLOUD_NAME = ""
    settings.CLOUDINARY_API_KEY = ""
    settings.CLOUDINARY_API_SECRET = ""
    return settings.PRIVATE_STORAGE_ROOT


@pytest.mark.django_db
def test_valid_stl_3mf_obj_and_step_uploads(tmp_private_storage):
    ensure_rbac_groups()
    user = User.objects.create_user(email="buyer@example.com", password="StrongPassword123!")
    user.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    client = APIClient()
    client.force_authenticate(user=user)

    cases = [
        ("cube.stl", "model/stl", _make_binary_stl(2), "stl", "uploaded", False),
        ("ascii.stl", "text/plain", b"solid cube\nendsolid cube\n", "stl", "uploaded", False),
        ("part.3mf", "model/3mf", _make_valid_3mf(), "3mf", "uploaded", False),
        ("mesh.obj", "model/obj", _make_valid_obj(), "obj", "uploaded", False),
        (
            "bracket.step",
            "application/step",
            _make_valid_step(),
            "step",
            "manual_review_only",
            True,
        ),
    ]

    for filename, mime, payload, expected_fmt, expected_status, expected_manual in cases:
        init_res = client.post(
            "/api/v1/printing/uploads/init/",
            {
                "original_name": filename,
                "size_bytes": len(payload),
                "declared_mime_type": mime,
            },
            format="json",
        )
        assert init_res.status_code == 201, init_res.json()
        data = init_res.json()
        file_id = data["file"]["id"]
        assert data["file"]["format"] == expected_fmt
        assert data["file"]["manual_review_required"] is expected_manual

        put_res = client.put(data["upload_url"], data=payload, content_type=mime)
        assert put_res.status_code == 200

        complete_res = client.post(f"/api/v1/printing/files/{file_id}/complete/")
        assert complete_res.status_code == 200, complete_res.json()
        completed = complete_res.json()
        assert completed["status"] == expected_status
        assert len(completed["checksum_sha256"]) == 64

        dl_url_res = client.get(f"/api/v1/printing/files/{file_id}/download-url/")
        assert dl_url_res.status_code == 200
        dl_res = client.get(dl_url_res.json()["download_url"])
        assert dl_res.status_code == 200
        assert dl_res.content == payload


@pytest.mark.django_db
def test_rejects_renamed_exe_wrong_magic_bytes_and_oversized_file(tmp_private_storage):
    user = User.objects.create_user(email="uploader@example.com", password="StrongPassword123!")
    client = APIClient()
    client.force_authenticate(user=user)

    # 1. Renamed .exe uploaded as .stl
    exe_payload = b"MZ\x90\x00" + b"\x00" * 120
    init_exe = client.post(
        "/api/v1/printing/uploads/init/",
        {
            "original_name": "malware.stl",
            "size_bytes": len(exe_payload),
            "declared_mime_type": "model/stl",
        },
        format="json",
    )
    assert init_exe.status_code == 201
    exe_id = init_exe.json()["file"]["id"]
    assert (
        client.put(
            init_exe.json()["upload_url"], data=exe_payload, content_type="model/stl"
        ).status_code
        == 200
    )
    comp_exe = client.post(f"/api/v1/printing/files/{exe_id}/complete/")
    assert comp_exe.status_code == 400
    assert "Executable" in comp_exe.json()["detail"]
    assert ModelFile.objects.get(id=exe_id).status == ModelFile.STATUS_REJECTED

    # 2. Wrong magic bytes for 3MF
    bad_3mf = b"NOT_A_ZIP_ARCHIVE_AT_ALL"
    init_3mf = client.post(
        "/api/v1/printing/uploads/init/",
        {
            "original_name": "broken.3mf",
            "size_bytes": len(bad_3mf),
            "declared_mime_type": "model/3mf",
        },
        format="json",
    )
    assert init_3mf.status_code == 201
    bad_3mf_id = init_3mf.json()["file"]["id"]
    client.put(init_3mf.json()["upload_url"], data=bad_3mf, content_type="model/3mf")
    comp_3mf = client.post(f"/api/v1/printing/files/{bad_3mf_id}/complete/")
    assert comp_3mf.status_code == 400
    assert "ZIP" in comp_3mf.json()["detail"]

    # 3. Oversized file rejected at init
    settings_obj = PrintingStorageSettings.get_solo()
    settings_obj.max_file_size_mb = 1
    settings_obj.save()

    oversized_res = client.post(
        "/api/v1/printing/uploads/init/",
        {
            "original_name": "huge.stl",
            "size_bytes": 2 * 1024 * 1024,
            "declared_mime_type": "model/stl",
        },
        format="json",
    )
    assert oversized_res.status_code == 400
    assert "maximum allowed size" in oversized_res.json()["detail"]


@pytest.mark.django_db
def test_cross_user_access_returns_403_and_expired_signed_url_fails(tmp_private_storage):
    owner = User.objects.create_user(email="owner@example.com", password="StrongPassword123!")
    other = User.objects.create_user(email="other@example.com", password="StrongPassword123!")

    owner_client = APIClient()
    owner_client.force_authenticate(user=owner)
    payload = _make_valid_obj()
    init_res = owner_client.post(
        "/api/v1/printing/uploads/init/",
        {
            "original_name": "secret.obj",
            "size_bytes": len(payload),
            "declared_mime_type": "model/obj",
        },
        format="json",
    )
    file_id = init_res.json()["file"]["id"]
    owner_client.put(init_res.json()["upload_url"], data=payload, content_type="model/obj")
    assert owner_client.post(f"/api/v1/printing/files/{file_id}/complete/").status_code == 200

    # Another user gets 403 on detail and download-url
    other_client = APIClient()
    other_client.force_authenticate(user=other)
    assert other_client.get(f"/api/v1/printing/files/{file_id}/").status_code == 403
    assert other_client.get(f"/api/v1/printing/files/{file_id}/download-url/").status_code == 403

    # Expired signed URL fails
    settings_obj = PrintingStorageSettings.get_solo()
    settings_obj.signed_url_expiry_seconds = 1
    settings_obj.save()
    dl_url = owner_client.get(f"/api/v1/printing/files/{file_id}/download-url/").json()[
        "download_url"
    ]
    time.sleep(2.1)
    expired_res = owner_client.get(dl_url)
    assert expired_res.status_code == 403
    assert "expired" in expired_res.json()["detail"].lower()


@pytest.mark.django_db
def test_guest_upload_claimed_on_login(tmp_private_storage):
    user = User.objects.create_user(
        email="guestclaim@example.com",
        password="StrongPassword123!",
        is_email_verified=True,
    )
    guest_client = APIClient()
    payload = _make_valid_obj()
    init_res = guest_client.post(
        "/api/v1/printing/uploads/init/",
        {
            "original_name": "guest_part.obj",
            "size_bytes": len(payload),
            "declared_mime_type": "model/obj",
        },
        format="json",
    )
    assert init_res.status_code == 201
    file_id = init_res.json()["file"]["id"]
    guest_client.put(init_res.json()["upload_url"], data=payload, content_type="model/obj")
    assert guest_client.post(f"/api/v1/printing/files/{file_id}/complete/").status_code == 200

    # Log in via API so login_user claims guest uploads
    login_res = guest_client.post(
        "/api/v1/auth/login/",
        {"email": "guestclaim@example.com", "password": "StrongPassword123!"},
        format="json",
    )
    assert login_res.status_code == 200
    mf = ModelFile.objects.get(id=file_id)
    assert mf.owner_id == user.pk
    assert mf.session_key == ""


@pytest.mark.django_db
def test_abandoned_uploads_cleanup_task(tmp_private_storage):
    user = User.objects.create_user(email="cleanup@example.com", password="StrongPassword123!")
    client = APIClient()
    client.force_authenticate(user=user)
    payload = _make_valid_obj()
    init_res = client.post(
        "/api/v1/printing/uploads/init/",
        {
            "original_name": "abandoned.obj",
            "size_bytes": len(payload),
            "declared_mime_type": "model/obj",
        },
        format="json",
    )
    file_id = init_res.json()["file"]["id"]
    client.put(init_res.json()["upload_url"], data=payload, content_type="model/obj")

    mf = ModelFile.objects.get(id=file_id)
    storage_path = tmp_private_storage / mf.storage_key
    assert storage_path.exists()

    ModelFile.objects.filter(id=file_id).update(expires_at=timezone.now() - timedelta(hours=1))
    cleaned = cleanup_abandoned_model_files()
    assert cleaned == 1
    mf.refresh_from_db()
    assert mf.status == ModelFile.STATUS_EXPIRED
    assert not storage_path.exists()


@pytest.mark.django_db
def test_admin_storage_settings_rbac_and_audit(tmp_private_storage):
    ensure_rbac_groups()
    customer = User.objects.create_user(email="cust3a@example.com", password="StrongPassword123!")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    qm = User.objects.create_user(email="qm3a@example.com", password="StrongPassword123!")
    qm.groups.add(Group.objects.get(name=ROLE_QUOTATION_MANAGER))

    cust_client = APIClient()
    cust_client.force_authenticate(user=customer)
    assert cust_client.get("/api/v1/printing/admin/settings/").status_code == 403
    assert (
        cust_client.patch(
            "/api/v1/printing/admin/settings/", {"max_file_size_mb": 50}, format="json"
        ).status_code
        == 403
    )

    qm_client = APIClient()
    qm_client.force_authenticate(user=qm)
    patch_res = qm_client.patch(
        "/api/v1/printing/admin/settings/",
        {"max_file_size_mb": 50, "abandoned_upload_retention_hours": 12},
        format="json",
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["max_file_size_mb"] == 50
    assert AuditLog.objects.filter(
        model_name="printing.PrintingStorageSettings", action="update"
    ).exists()


@pytest.mark.django_db
@override_settings(
    CLOUDINARY_CLOUD_NAME="demo-cloud",
    CLOUDINARY_API_KEY="123456",
    CLOUDINARY_API_SECRET="secret-key",
    CLOUDINARY_FOLDER_PREFIX="avn-nexora",
)
def test_cloudinary_upload_and_signed_download_url():
    user = User.objects.create_user(email="cloud@example.com", password="StrongPassword123!")
    client = APIClient()
    client.force_authenticate(user=user)

    stl_payload = _make_binary_stl(1)
    with patch("printing.storage.cloudinary.uploader.upload") as mock_upload:
        init_res = client.post(
            "/api/v1/printing/uploads/init/",
            {
                "original_name": "model.stl",
                "size_bytes": len(stl_payload),
                "declared_mime_type": "model/stl",
            },
            format="json",
        )
        assert init_res.status_code == 201
        upload_url = init_res.json()["upload_url"]
        file_id = init_res.json()["file"]["id"]
        assert "/direct-upload/?token=" in upload_url

        put_res = client.put(upload_url, data=stl_payload, content_type="model/stl")
        assert put_res.status_code == 200
        mock_upload.assert_called_once()

    with patch(
        "printing.storage.cloudinary.utils.private_download_url",
        return_value="https://api.cloudinary.com/v1_1/demo-cloud/raw/download?signature=abc",
    ) as mock_dl:
        from printing.storage import generate_download_url

        url = generate_download_url(
            model_file_id=file_id,
            storage_key="models/test.stl",
            original_name="model.stl",
            expires_in=300,
        )
        assert url == "https://api.cloudinary.com/v1_1/demo-cloud/raw/download?signature=abc"
        mock_dl.assert_called_once()


@pytest.mark.django_db
def test_signed_in_browser_session_can_put_to_the_signed_upload_url(tmp_private_storage):
    """The browser sends its session cookie with the PUT but no CSRF token: the signed token is
    the authorisation, so the session must not turn this into a CSRF failure (found in F3 e2e)."""
    ensure_rbac_groups()
    user = User.objects.create_user(email="session@example.com", password="StrongPassword123!")
    user.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(user)
    csrf = client.get("/api/v1/auth/csrf/").cookies["csrftoken"].value

    payload = _make_binary_stl(2)
    init_res = client.post(
        "/api/v1/printing/uploads/init/",
        {
            "original_name": "cube.stl",
            "size_bytes": len(payload),
            "declared_mime_type": "model/stl",
        },
        format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert init_res.status_code == 201, init_res.json()
    put_res = client.put(init_res.json()["upload_url"], data=payload, content_type="model/stl")
    assert put_res.status_code == 200, put_res.content

    bad = client.put(
        init_res.json()["upload_url"].split("?")[0] + "?token=forged", data=payload,
        content_type="model/stl",
    )
    assert bad.status_code == 403

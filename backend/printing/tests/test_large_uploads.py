"""3D files larger than 2.5 MB (launch gate L-62). Each test marked "failed before" did.

Before: Django refused a 3D file above 2.5 MB (its limit for a body read into memory), and the shop
cut everything above 10 MB that it passed on. We accepted 100 MB on paper, then 50 MB (L-63), and
10 MB since L-51. The limit can be raised in Django admin, so larger files are still tested here.
"""

from __future__ import annotations

import io
import struct
from importlib import import_module
from urllib.parse import urlsplit

import pytest
from django.apps import apps
from django.core import signing
from rest_framework.test import APIClient

from printing.models import ModelFile, PrintingStorageSettings
from printing.services import store_direct_upload
from printing.storage import SignedUrlError, sign_action_token

MB = 1024 * 1024


def _stl(size: int) -> bytes:
    triangles = (size - 84) // 50
    return b"large".ljust(80, b"\x00") + struct.pack("<I", triangles) + bytes(50 * triangles)


@pytest.fixture(autouse=True)
def private_storage(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private_storage"
    return settings.PRIVATE_STORAGE_ROOT


def _set_limit(max_mb: int) -> None:
    storage = PrintingStorageSettings.get_solo()
    storage.max_file_size_mb = max_mb
    storage.save()


def _init(client: APIClient, size: int) -> dict:
    res = client.post(
        "/api/v1/printing/uploads/init/",
        {"original_name": "large.stl", "size_bytes": size, "declared_mime_type": "model/stl"},
        format="json",
    )
    assert res.status_code == 201, res.json()
    return res.json()


# Failed before: 400 from Django itself (RequestDataTooBig).
@pytest.mark.django_db
def test_a_file_above_djangos_body_limit_arrives_complete(private_storage):
    _set_limit(50)
    client = APIClient()
    payload = _stl(12 * MB)
    started = _init(client, len(payload))

    put = client.put(started["upload_url"], data=payload, content_type="model/stl")

    assert put.status_code == 200, put.content
    stored = ModelFile.objects.get(id=started["file"]["id"])
    assert (private_storage / stored.storage_key).read_bytes() == payload


# Failed before: the address was always relative, so the file went through the shop.
@pytest.mark.django_db
def test_the_browser_is_sent_straight_to_the_api(settings):
    settings.PUBLIC_API_ORIGIN = "https://api.example.com"
    client = APIClient()
    url = _init(client, 1000)["upload_url"]
    assert url.startswith("https://api.example.com/api/v1/printing/files/")

    parts = urlsplit(url)
    put = client.put(f"{parts.path}?{parts.query}", data=_stl(1000), content_type="model/stl")
    assert put.status_code == 200


@pytest.mark.django_db
def test_without_a_known_api_address_the_link_stays_relative(settings):
    settings.PUBLIC_API_ORIGIN = ""
    assert _init(APIClient(), 1000)["upload_url"].startswith("/api/v1/printing/files/")


def test_api_address_comes_from_the_setting_or_from_render():
    from config.settings.base import public_api_origin

    render = {"RENDER_EXTERNAL_HOSTNAME": "avn.onrender.com"}
    assert public_api_origin({}) == ""
    assert public_api_origin(render) == "https://avn.onrender.com"
    own = {**render, "PUBLIC_API_ORIGIN": "https://api.example.com/"}
    assert public_api_origin(own) == "https://api.example.com"


# The shop's page may send the file to the API's own address: the browser asks first (CORS).
@pytest.mark.django_db
def test_the_browser_may_send_the_file_from_the_shops_page(settings):
    settings.CORS_ALLOWED_ORIGINS = ["https://shop.example.com"]
    client = APIClient()
    url = _init(client, 1000)["upload_url"]
    ask = {
        "HTTP_ACCESS_CONTROL_REQUEST_METHOD": "PUT",
        "HTTP_ACCESS_CONTROL_REQUEST_HEADERS": "content-type",
    }
    answer = client.options(url, HTTP_ORIGIN="https://shop.example.com", **ask)
    assert answer.headers["Access-Control-Allow-Origin"] == "https://shop.example.com"
    assert "PUT" in answer.headers["Access-Control-Allow-Methods"]
    assert "content-type" in answer.headers["Access-Control-Allow-Headers"]

    stranger = client.options(url, HTTP_ORIGIN="https://other.example.com", **ask)
    assert "Access-Control-Allow-Origin" not in stranger.headers


class _Body(io.BytesIO):
    """A request body that counts what was read, and can let time pass while it arrives."""

    taken = 0
    on_read = staticmethod(lambda: None)

    def read(self, size: int | None = -1) -> bytes:
        self.on_read()
        chunk = super().read(size)
        self.taken += len(chunk)
        return chunk


def _pending(max_mb: int = 100) -> ModelFile:
    _set_limit(max_mb)
    return ModelFile.objects.get(id=_init(APIClient(), 1000)["file"]["id"])


@pytest.mark.django_db
def test_a_file_above_our_own_limit_is_refused_without_taking_it_all(private_storage):
    from printing.validators import ModelFileValidationError

    model_file = _pending(max_mb=1)
    token = sign_action_token(model_file_id=str(model_file.id), action="upload")
    body = _Body(bytes(20 * MB))
    with pytest.raises(ModelFileValidationError, match="maximum allowed size of 1 MB"):
        store_direct_upload(model_file=model_file, token=token, body=body)
    assert body.taken < 3 * MB
    assert not (private_storage / model_file.storage_key).exists()


# Failed before: the link was checked after the file had arrived, so whoever needed more than the
# five minutes of its life (100 MB at 2.5 Mbit/s) was refused at the very end.
@pytest.mark.django_db
def test_a_slow_upload_may_outlast_its_link(private_storage, monkeypatch):
    model_file = _pending()
    token = sign_action_token(model_file_id=str(model_file.id), action="upload")
    body = _Body(_stl(1000))
    now = signing.time.time()
    body.on_read = lambda: monkeypatch.setattr(signing.time, "time", lambda: now + 3600)
    store_direct_upload(model_file=model_file, token=token, body=body)
    assert (private_storage / model_file.storage_key).exists()


@pytest.mark.django_db
def test_nothing_is_read_for_a_forged_link():
    model_file = _pending()
    body = _Body(bytes(MB))
    with pytest.raises(SignedUrlError):
        store_direct_upload(model_file=model_file, token="forged", body=body)
    assert body.taken == 0


# Owner, 2026-12-16 (L-51): our Cloudinary account takes at most 10 MB, and a 49 MB file stopped the
# API on staging (512 MB of memory).
@pytest.mark.django_db
def test_the_limit_is_10_mb():
    details = {"original_name": "part.stl", "declared_mime_type": "model/stl"}
    client = APIClient()
    url = "/api/v1/printing/uploads/init/"
    assert client.post(url, {**details, "size_bytes": 10 * MB}, format="json").status_code == 201
    refused = client.post(url, {**details, "size_bytes": 10 * MB + 1}, format="json")
    assert refused.status_code == 400
    assert "maximum allowed size of 10 MB" in refused.json()["detail"]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("name", "stored", "expected"),
    [
        ("0006_lower_3d_file_limit", 100, 50),
        ("0006_lower_3d_file_limit", 30, 30),
        ("0006_lower_3d_file_limit", 200, 200),
        ("0007_3d_file_limit_10_mb", 50, 10),
        ("0007_3d_file_limit_10_mb", 5, 5),
        ("0007_3d_file_limit_10_mb", 30, 30),
    ],
)
def test_the_migrations_lower_the_old_default_and_keep_a_chosen_limit(name, stored, expected):
    PrintingStorageSettings.objects.update_or_create(pk=1, defaults={"max_file_size_mb": stored})
    migration = import_module(f"printing.migrations.{name}")
    migration.lower_old_default(apps, None)
    assert PrintingStorageSettings.get_solo().max_file_size_mb == expected


@pytest.mark.django_db
def test_uploaded_files_are_kept_30_days_by_default():
    assert PrintingStorageSettings().completed_upload_retention_days == 30


@pytest.mark.django_db
@pytest.mark.parametrize(("stored", "expected"), [(90, 30), (60, 60)])
def test_the_migration_lowers_the_old_retention_and_keeps_a_chosen_one(stored, expected):
    PrintingStorageSettings.objects.update_or_create(
        pk=1, defaults={"completed_upload_retention_days": stored}
    )
    import_module("printing.migrations.0008_keep_uploads_30_days").lower_old_default(apps, None)
    assert PrintingStorageSettings.get_solo().completed_upload_retention_days == expected

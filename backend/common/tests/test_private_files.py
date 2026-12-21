"""Customer files stay private; only shop pictures get a public Cloudinary address (A3).

Cloudinary is a recording stand-in here: no request leaves the machine.
"""

from __future__ import annotations

import ast
import io
import re
import struct
import time
import urllib.error
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest import mock
from urllib.parse import parse_qs, urlparse

import pytest
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from PIL import Image
from rest_framework.test import APIClient

from accounts.rbac import (
    ROLE_CUSTOMER,
    ROLE_ORDER_MANAGER,
    ROLE_QUOTATION_MANAGER,
    ROLE_SUPPORT_AGENT,
    ensure_rbac_groups,
)
from checkout.tests.test_checkout import _setup_checkout_cart
from common.checks import check_cloudinary
from common.media_service import MediaService
from common.testing import make_variant
from invoices.models import Invoice
from invoices.services import issue_credit_note, issue_invoice_for_order, read_invoice_pdf
from orders.tests.test_staff_admin import _paid_order
from printing.models import ModelFile
from printing.services import save_failure_photo_asset
from printing.tasks import analyze_model_file
from returns.models import ReturnPhoto, ReturnRequest
from returns.tests.test_returns import _setup_delivered_order
from support.models import SupportTicket, TicketAttachment
from support.services import create_ticket

pytestmark = pytest.mark.django_db
User = get_user_model()
PUBLIC_ADDRESS = re.compile(r"res\.cloudinary\.com|/(image|raw|video|auto)/upload/")

@pytest.fixture(autouse=True)
def _personalised_offered(settings):
    """The page is off by default (PROD-099); these tests use it."""
    settings.PERSONALISED_PRODUCTS_ENABLED = True



def _png(size: int = 32) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (size, size), color=(6, 182, 212)).save(buf, format="PNG")
    return buf.getvalue()


STL = b"AVN".ljust(80, b"\x00") + struct.pack("<I", 1) + b"\x00" * 50


def _file(name: str = "photo.png", body: bytes | None = None, kind: str = "image/png") -> Any:
    return SimpleUploadedFile(name, _png() if body is None else body, content_type=kind)


def _user(email: str, role: str = ROLE_CUSTOMER) -> Any:
    ensure_rbac_groups()
    user = User.objects.create_user(email=email, password="StrongPassword!2026")
    user.groups.add(Group.objects.get(name=role))
    return user


def _client(user: Any) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


class FakeCloudinary:
    """Keeps uploads in memory, answers like the real service and can be switched off."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.files: dict[str, bytes] = {}
        self.down = False

    def upload(self, file: Any, **options: Any) -> dict[str, Any]:
        if self.down:
            raise ConnectionError("cloudinary is down")
        self.calls.append(options)
        public_id = options["public_id"]
        self.files[public_id] = file.read() if hasattr(file, "read") else file
        kind, access = options.get("resource_type", "image"), options.get("type", "upload")
        address = f"https://res.cloudinary.com/demo-cloud/{kind}/{access}/v1/{public_id}"
        return {"secure_url": address, "public_id": public_id, "width": 32, "height": 32,
                "format": "png"}

    def urlopen(self, request: Any, timeout: float = 0) -> Any:
        if self.down:
            raise urllib.error.URLError("cloudinary is down")
        public_id = parse_qs(urlparse(request.full_url).query)["public_id"][0]
        if public_id not in self.files:
            raise urllib.error.HTTPError(request.full_url, 404, "Not found", None, None)  # type: ignore[arg-type]
        return io.BytesIO(self.files[public_id])


@pytest.fixture(autouse=True)
def _disk(tmp_path: Path, settings: Any) -> None:
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private_storage"
    for name in ("URL", "CLOUD_NAME", "API_KEY", "API_SECRET"):
        setattr(settings, f"CLOUDINARY_{name}", "")


@pytest.fixture
def cloud(settings: Any, monkeypatch: pytest.MonkeyPatch) -> FakeCloudinary:
    settings.CLOUDINARY_CLOUD_NAME = "demo-cloud"
    settings.CLOUDINARY_API_KEY = "123456"
    settings.CLOUDINARY_API_SECRET = "not-a-real-secret"
    fake = FakeCloudinary()
    monkeypatch.setattr("cloudinary.uploader.upload", fake.upload)
    monkeypatch.setattr("urllib.request.urlopen", fake.urlopen)
    return fake


def _later(seconds: int) -> Any:
    real = time.time
    return mock.patch("django.core.signing.time.time", lambda: real() + seconds)


# --- one function per private file type: upload it, return every answer the customer gets ---


def _model(client: APIClient) -> list[str]:
    init = client.post(
        "/api/v1/printing/uploads/init/",
        {"original_name": "part.stl", "size_bytes": len(STL), "declared_mime_type": "model/stl"},
        format="json",
    )
    file_id = init.json()["file"]["id"]
    sent = client.put(init.json()["upload_url"], data=STL, content_type="model/stl")
    assert sent.status_code == 200, sent.content
    done = client.post(f"/api/v1/printing/files/{file_id}/complete/")
    assert done.status_code == 200, done.content
    link = client.get(f"/api/v1/printing/files/{file_id}/download-url/")
    return [r.content.decode() for r in (init, sent, done, link)]


def _personalised_order(client: APIClient) -> str:
    call_command("seed_printing_options")
    res = client.post(
        "/api/v1/printing/personalised/orders/",
        {"product_type_code": "statues", "custom_text": "x", "option_values": {}},
        format="json",
    )
    return str(res.json()["id"])


def _personalised_photo(client: APIClient) -> list[str]:
    order_id = _personalised_order(client)
    sent = client.post(
        f"/api/v1/printing/personalised/orders/{order_id}/assets/", {"file": _file()}
    )
    assert sent.status_code == 201, sent.content
    preview = _client(_user("preview@example.com", ROLE_QUOTATION_MANAGER)).post(
        f"/api/v1/printing/admin/personalised/orders/{order_id}/preview/", {"file": _file()}
    )
    assert preview.status_code == 200, preview.content
    link = client.get(f"/api/v1/printing/personalised/assets/{sent.json()['id']}/download-url/")
    return [r.content.decode() for r in (sent, preview, link)]


def _owner() -> Any:
    return User.objects.get(email="owner@example.com")


def _body(response: Any) -> bytes:
    return b"".join(response.streaming_content)


def _ticket(user: Any) -> SupportTicket:
    return create_ticket(
        customer=user, customer_email=user.email, subject="Help",
        category=SupportTicket.CAT_PRODUCT, body="Hi",
    )


def _support_attachment(client: APIClient) -> list[str]:
    ticket = _ticket(_owner())
    sent = client.post(f"/api/v1/support/tickets/{ticket.id}/attachments/", {"file": _file()})
    assert sent.status_code == 201, sent.content
    link = client.get(f"/api/v1/support/attachments/{sent.json()['id']}/download-link/")
    assert link.status_code == 200, link.content
    seen = client.get(f"/api/v1/support/tickets/{ticket.id}/")
    return [r.content.decode() for r in (sent, link, seen)]


def _return(user: Any) -> ReturnRequest:
    order, _, _ = _setup_delivered_order()
    return ReturnRequest.objects.create(
        order=order, user=user, customer_email=user.email, reason="defective"
    )


def _return_photo(client: APIClient) -> list[str]:
    ret = _return(_owner())
    sent = client.post(f"/api/v1/returns/{ret.pk}/photos/", {"file": _file()})
    assert sent.status_code == 201, sent.content
    link = client.get(f"/api/v1/returns/photos/{sent.json()['id']}/download-link/")
    assert link.status_code == 200, link.content
    return [r.content.decode() for r in (sent, link, client.get("/api/v1/returns/"))]


def _workshop_photo(client: APIClient) -> list[str]:
    return [save_failure_photo_asset(job_id="job", original_name="f.png", payload=_png())]


PRIVATE_UPLOADS = {
    "customer 3D model": _model,
    "personalised photo and design preview": _personalised_photo,
    "support attachment": _support_attachment,
    "return photo": _return_photo,
    "workshop photo": _workshop_photo,
}


@pytest.mark.parametrize("kind", PRIVATE_UPLOADS)
def test_private_file_never_gets_a_public_cloudinary_address(
    kind: str, cloud: FakeCloudinary
) -> None:
    answers = PRIVATE_UPLOADS[kind](_client(_user("owner@example.com")))
    assert cloud.calls, "the file did not go through private storage"
    for call in cloud.calls:
        assert call.get("type") == "private", call
        assert call["public_id"].startswith("avn-nexora/private/"), call
        assert call.get("timeout"), "an upload without a time limit can hang a worker"
    for answer in answers:
        assert not PUBLIC_ADDRESS.search(answer), answer


def test_invoices_and_credit_notes_never_leave_the_server(
    cloud: FakeCloudinary, settings: Any
) -> None:
    invoice = issue_invoice_for_order(order_id=_paid_order().pk)
    note = issue_credit_note(invoice_id=invoice.pk, amount_inr=Decimal("10.00"), reason="test")
    assert cloud.calls == []
    for saved in (Path(invoice.pdf_path), Path(note.pdf_path)):
        assert saved.is_relative_to(settings.PRIVATE_STORAGE_ROOT)
        assert not saved.is_relative_to(settings.MEDIA_ROOT)  # the folder /media/ serves


def test_only_the_known_modules_upload_to_cloudinary() -> None:
    """A new upload path has to be reviewed here: is the file public or private?"""
    found = set()
    for path in Path(django_settings.BASE_DIR).rglob("*.py"):
        if {"tests", "migrations", ".venv", "venv"} & set(path.parts):
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and re.search(
                r"uploader\.(upload|upload_large|unsigned_upload|explicit|rename)$",
                ast.unparse(node.func),
            ):
                found.add(path.relative_to(django_settings.BASE_DIR).as_posix())
    assert found == {
        "common/media_service.py",  # public pictures and product PDFs
        "media_master/services.py",  # the same, behind the media_master flag
        "printing/storage.py",  # every private file
    }


def test_public_uploader_refuses_a_private_folder(cloud: FakeCloudinary) -> None:
    with pytest.raises(Exception, match="private"):
        MediaService.upload_image(_file(), folder="avn-nexora/customer-uploads/private")
    assert cloud.calls == []


# --- authorised, expiring links ---


@pytest.mark.parametrize("where", ["disk", "cloudinary"])
@pytest.mark.parametrize("kind", ["support", "return"])
def test_link_works_for_the_owner_and_staff_only_and_expires(
    kind: str, where: str, request: pytest.FixtureRequest
) -> None:
    if where == "cloudinary":
        request.getfixturevalue("cloud")
    owner = _user("owner@example.com")
    if kind == "support":
        _support_attachment(_client(owner))
        base = f"/api/v1/support/attachments/{TicketAttachment.objects.get().pk}"
        staff = _user("staff@example.com", ROLE_SUPPORT_AGENT)
    else:
        _return_photo(_client(owner))
        base = f"/api/v1/returns/photos/{ReturnPhoto.objects.get().pk}"
        staff = _user("staff@example.com", ROLE_ORDER_MANAGER)
    stranger = _client(_user("stranger@example.com"))

    link = _client(owner).get(f"{base}/download-link/").json()
    assert 0 < link["expires_in"] <= 900
    for user in (owner, staff):
        res = _client(user).get(link["download_url"])
        assert res.status_code == 200
        assert _body(res) == _png()
        assert res["Cache-Control"] == "private, no-store"
        assert res["Content-Disposition"].startswith("attachment")
    assert stranger.get(f"{base}/download-link/").status_code == 403
    assert stranger.get(link["download_url"]).status_code == 403
    assert APIClient().get(link["download_url"]).status_code in (401, 403)
    assert _client(owner).get(f"{base}/download/?token=wrong").status_code == 403
    with _later(link["expires_in"] + 5):
        assert _client(owner).get(link["download_url"]).status_code == 403


def test_attachment_saved_before_a3_can_still_be_opened(settings: Any) -> None:
    owner = _user("owner@example.com")
    ticket = _ticket(owner)
    key = f"{ticket.id}/old_photo.png"
    old = Path(settings.MEDIA_ROOT) / "private_support" / key
    old.parent.mkdir(parents=True)
    old.write_bytes(_png())
    att = TicketAttachment.objects.create(
        ticket=ticket, uploaded_by=owner, file_name="photo.png", content_type="image/png",
        size_bytes=1, storage_key=key, sha256="0" * 64,
    )
    link = _client(owner).get(f"/api/v1/support/attachments/{att.pk}/download-link/").json()
    assert _body(_client(owner).get(link["download_url"])) == _png()


def test_return_photos_are_uploaded_not_linked() -> None:
    owner = _user("owner@example.com")
    order, variant, _ = _setup_delivered_order()
    type(order).objects.filter(pk=order.pk).update(user=owner)
    body = {"order_id": order.pk, "items": [{"variant_id": variant.pk, "quantity": 1}],
            "reason": "defective"}
    public = "https://res.cloudinary.com/x/image/upload/v1/a.jpg"
    linked = _client(owner).post("/api/v1/returns/", {**body, "photo_urls": [public]}, "json")
    assert linked.status_code == 400
    assert ReturnRequest.objects.count() == 0
    res = _client(owner).post("/api/v1/returns/", body, format="json")
    assert res.status_code == 201, res.content
    photos = f"/api/v1/returns/{res.json()['id']}/photos/"
    stranger = _client(_user("stranger@example.com"))
    assert stranger.post(photos, {"file": _file()}).status_code == 404
    assert _client(owner).post(photos, {"file": _file(body=b"MZ text")}).status_code == 400
    for _ in range(5):
        assert _client(owner).post(photos, {"file": _file()}).status_code == 201
    assert _client(owner).post(photos, {"file": _file()}).status_code == 400
    assert ReturnPhoto.objects.count() == 5


def test_staff_open_the_files_from_django_admin(client: Any) -> None:
    owner = _client(_user("owner@example.com"))
    _support_attachment(owner)
    _return_photo(owner)
    client.force_login(
        User.objects.create_superuser(email="root@example.com", password="x-Y-1-long")
    )
    ret = ReturnRequest.objects.get()
    for page in ("support/ticketattachment/", f"returns/returnrequest/{ret.pk}/change/"):
        html = client.get(f"/admin/{page}").content.decode()
        link = re.search(r'href="(/api/v1/[^"]+/download/\?token=[^"]+)"', html)
        assert link, page
        assert _body(client.get(link.group(1))) == _png()


# --- type and size checks before anything is sent ---


@pytest.mark.parametrize(
    ("name", "body", "kind"),
    [
        ("shell.png", b"<?php echo 1;", "image/png"),
        ("page.jpg", b"<html><script>1</script></html>", "image/jpeg"),
        ("fake.webp", b"MZ\x90\x00", "image/webp"),
        ("empty.png", b"", "image/png"),
    ],
)
def test_a_renamed_file_is_never_published(
    name: str, body: bytes, kind: str, cloud: FakeCloudinary
) -> None:
    product = make_variant().product
    staff = _client(User.objects.create_superuser(email="root@example.com", password="x-Y-1-long"))
    res = staff.post(
        f"/api/v1/admin/catalog/products/{product.pk}/media/", {"file": _file(name, body, kind)}
    )
    assert res.status_code == 400, res.content
    with pytest.raises(Exception, match="picture"):
        MediaService.upload_image(_file(name, body, kind))
    assert cloud.calls == []


def test_public_uploads_have_a_size_limit_and_pdfs_must_be_pdfs(cloud: FakeCloudinary) -> None:
    big = _file(body=_png() + b"\x00" * (11 * 1024 * 1024))
    with pytest.raises(Exception, match="10 MB"):
        MediaService.upload_image(big)
    with pytest.raises(Exception, match="PDF"):
        MediaService.upload_image(_file("manual.pdf", b"MZ\x90", "application/pdf"),
                                  resource_type="raw")
    assert cloud.calls == []
    MediaService.upload_image(_file("m.pdf", b"%PDF-1.4 x", "application/pdf"),
                              resource_type="raw")
    assert len(cloud.calls) == 1


def test_support_attachment_must_match_its_extension() -> None:
    owner = _user("owner@example.com")
    url = f"/api/v1/support/tickets/{_ticket(owner).id}/attachments/"
    html = b"<html><script>alert(1)</script></html>"
    for name in ("a.png", "a.pdf", "a.webp"):
        assert _client(owner).post(url, {"file": _file(name, html)}).status_code == 400, name
    # What is stored is our own type, not the one the browser claimed.
    assert _client(owner).post(url, {"file": _file("n.txt", b"hi", "text/html")}).status_code == 201
    assert TicketAttachment.objects.get().content_type == "text/plain"


def test_uploads_use_the_configured_folder(cloud: FakeCloudinary, settings: Any) -> None:
    """Staging and production may share one Cloudinary account, kept apart by this prefix."""
    settings.CLOUDINARY_FOLDER_PREFIX = "avn-staging"
    from catalog.admin import _upload_to_cloudinary
    from media_master.library import upload_picture

    _upload_to_cloudinary(_file(), folder="brands")
    upload_picture(_file(), folder="website")
    assert [c["public_id"].rsplit("/", 1)[0] for c in cloud.calls] == [
        "avn-staging/brands", "avn-staging/website",
    ]


# --- Cloudinary is down ---


def test_outage_gives_a_clear_503_and_the_customer_can_try_again(cloud: FakeCloudinary) -> None:
    owner = _user("owner@example.com")
    client = _client(owner)
    init = client.post(
        "/api/v1/printing/uploads/init/",
        {"original_name": "part.stl", "size_bytes": len(STL), "declared_mime_type": "model/stl"},
        format="json",
    ).json()
    complete = f"/api/v1/printing/files/{init['file']['id']}/complete/"
    personalised = f"/api/v1/printing/personalised/orders/{_personalised_order(client)}/assets/"
    ticket = f"/api/v1/support/tickets/{_ticket(owner).id}/attachments/"
    photos = f"/api/v1/returns/{_return(owner).pk}/photos/"

    cloud.down = True
    answers = [
        client.put(init["upload_url"], data=STL, content_type="model/stl"),
        client.post(complete),
        client.post(personalised, {"file": _file()}),
        client.post(ticket, {"file": _file()}),
        client.post(photos, {"file": _file()}),
    ]
    for res in answers:
        assert res.status_code == 503, res.content
        assert "try again" in res.json()["detail"].lower()
    assert TicketAttachment.objects.count() == ReturnPhoto.objects.count() == 0
    assert ModelFile.objects.get().status == ModelFile.STATUS_PENDING_UPLOAD

    cloud.down = False
    sent = client.put(init["upload_url"], data=STL, content_type="model/stl")
    assert sent.status_code == 200
    assert client.post(complete).status_code == 200


def test_model_check_is_tried_again_after_an_outage(cloud: FakeCloudinary) -> None:
    """Before A3 an outage marked the customer's file as missing for good."""
    _model(_client(_user("owner@example.com")))
    model = ModelFile.objects.get()
    ModelFile.objects.update(analysis_status=ModelFile.ANALYSIS_PENDING, analysis_error="")
    attempts = []

    def flaky(request: Any, timeout: float = 0) -> Any:
        attempts.append(1)
        cloud.down = len(attempts) < 3
        return cloud.urlopen(request, timeout)

    with mock.patch("urllib.request.urlopen", flaky):
        analyze_model_file.apply(args=[str(model.pk)])
    model.refresh_from_db()
    assert len(attempts) == 3
    assert "storage" not in model.analysis_error.lower()


def test_outage_does_not_stop_staff_screens_with_an_error_page(cloud: FakeCloudinary) -> None:
    cloud.down = True
    product = make_variant().product
    staff = _client(User.objects.create_superuser(email="root@example.com", password="x-Y-1-long"))
    res = staff.post(f"/api/v1/admin/catalog/products/{product.pk}/media/", {"file": _file()})
    assert res.status_code == 400
    assert "upload" in res.json()["detail"].lower()


def test_checkout_and_invoice_work_while_cloudinary_is_down(cloud: FakeCloudinary) -> None:
    cloud.down = True
    client = APIClient()
    _setup_checkout_cart(client)
    session = client.post(
        "/api/v1/checkout/sessions/",
        {
            "customer_email": "buyer@example.com",
            "address": {
                "recipient_name": "Asha", "phone": "9999999999", "line1": "MG Road",
                "city": "Bengaluru", "state": "Karnataka", "pin_code": "560001",
            },
        },
        format="json",
    )
    assert session.status_code == 201, session.content
    confirm = f"/api/v1/checkout/sessions/{session.json()['session_token']}/confirm/"
    assert client.post(confirm, {}, format="json").status_code == 200
    assert issue_invoice_for_order(order_id=_paid_order().pk).pdf_path


# --- invoices survive a wiped disk ---


def _download(user: Any, invoice: Invoice) -> Any:
    link = _client(user).get(f"/api/v1/invoices/{invoice.pk}/download-link/")
    return _client(user).get(link.json()["download_url"])


def test_invoice_is_rebuilt_the_same_when_its_file_is_gone() -> None:
    """Render empties the disk at every deploy."""
    staff = User.objects.create_superuser(email="root@example.com", password="x-Y-1-long")
    invoice = issue_invoice_for_order(order_id=_paid_order().pk)
    original = Path(invoice.pdf_path).read_bytes()
    Path(invoice.pdf_path).unlink()
    res = _download(staff, invoice)
    assert res.status_code == 200
    assert _body(res) == original
    assert res["Cache-Control"] == "private, no-store"


@pytest.mark.parametrize("old", ["/app/private_storage/invoices/", "C:\\old\\invoices\\"])
def test_restored_invoice_file_is_found_on_a_new_server(old: str) -> None:
    """The record holds the old server's path; the backup put the file in this server's folder."""
    invoice = issue_invoice_for_order(order_id=_paid_order().pk)
    original = Path(invoice.pdf_path).read_bytes()
    # Not saved (issued invoices cannot be changed): an old record without the data to rebuild it.
    invoice.pdf_path = old + Path(invoice.pdf_path).name
    invoice.seller_snapshot = {}
    assert read_invoice_pdf(invoice) == original


# --- settings ---


def test_startup_check_reports_missing_and_half_set_cloudinary_settings(settings: Any) -> None:
    settings.REQUIRE_MALWARE_SCAN = False
    settings.WARN_LOCAL_FILE_STORAGE = False
    assert check_cloudinary(None) == []
    settings.WARN_LOCAL_FILE_STORAGE = True  # production
    assert [c.id for c in check_cloudinary(None)] == ["avn.W002"]
    settings.CLOUDINARY_CLOUD_NAME = "demo-cloud"
    problems = check_cloudinary(None)
    assert [c.id for c in problems] == ["avn.E002"]
    assert "CLOUDINARY_API_SECRET" in str(problems[0].msg)
    settings.CLOUDINARY_API_KEY, settings.CLOUDINARY_API_SECRET = "k", "not-a-real-secret"
    assert check_cloudinary(None) == []


@pytest.mark.parametrize(
    "url",
    [
        "CLOUDINARY_URL=cloudinary://123:hidden-value@demo-cloud",  # the name pasted with the value
        '"cloudinary://123:hidden-value@demo-cloud"',
        "cloudinary://<123>:<hidden-value>@demo-cloud",  # Cloudinary's own example has the brackets
        "cloudinary://demo-cloud",
        "cloudinary://123@demo-cloud",
        "cloudinary://123:hidden-value@",
        "cloudinary://123:hidden-value@demo-cloud ",
        "https://123:hidden-value@demo-cloud",
        "cloudinary://123:hidden-value@[demo-cloud",
        " ",
    ],
)
def test_startup_check_refuses_an_unusable_cloudinary_url(settings: Any, url: str) -> None:
    """Staging, 2026-12-16: no customer file could be saved, and nothing said so at the start."""
    settings.CLOUDINARY_URL = url
    # Private files use CLOUDINARY_URL alone when it is set, so these do not help.
    settings.CLOUDINARY_CLOUD_NAME = "demo-cloud"
    settings.CLOUDINARY_API_KEY, settings.CLOUDINARY_API_SECRET = "123", "hidden-value"
    problems = check_cloudinary(None)
    assert [c.id for c in problems] == ["avn.E002"]
    assert "CLOUDINARY_URL" in str(problems[0].msg)
    assert "hidden-value" not in f"{problems[0].msg} {problems[0].hint}"


@pytest.mark.parametrize(
    "url",
    ["cloudinary://123:hidden-value@demo-cloud", "cloudinary://123:a_B-9@Demo_cloud2?secure=true"],
)
def test_startup_check_accepts_a_usable_cloudinary_url(settings: Any, url: str) -> None:
    settings.CLOUDINARY_URL = url
    assert check_cloudinary(None) == []


def test_frontend_source_never_mentions_the_cloudinary_credentials() -> None:
    frontend = Path(django_settings.BASE_DIR).parent / "frontend"
    if not (frontend / "src").exists():
        pytest.skip("the frontend is not next to the backend here")
    sources = [*(frontend / "src").rglob("*.ts*"), *frontend.glob("*.ts"), *frontend.glob(".env*"),
               frontend / "Dockerfile"]
    bad = re.compile(r"CLOUDINARY_(URL|API_KEY|API_SECRET)|cloudinary://|api_secret", re.I)
    assert [p.name for p in sources if bad.search(p.read_text(encoding="utf-8"))] == []


def test_validation_error_is_the_type_admin_forms_show(cloud: FakeCloudinary) -> None:
    from catalog.admin import _upload_to_cloudinary

    with pytest.raises(ValidationError):
        _upload_to_cloudinary(_file("x.png", b"not a picture"), folder="brands")

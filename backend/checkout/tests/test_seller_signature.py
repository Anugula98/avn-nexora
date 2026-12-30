"""The seller's signature: uploaded or read from a link, then shown on new invoices."""

from __future__ import annotations

import io
from typing import Any

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image, ImageDraw

from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ensure_rbac_groups
from audit.models import AuditLog
from checkout import signature
from checkout.models import Seller, SellerSignature
from checkout.sellers import get_default_seller, seller_snapshot, signature_image
from common import public_web

pytestmark = pytest.mark.django_db


def picture(kind: str = "PNG", ink: bool = True) -> bytes:
    image = Image.new("RGB", (1200, 800), "#f4f2ee")  # paper in a photo is not quite white
    if ink:
        ImageDraw.Draw(image).line([(300, 500), (600, 300), (900, 450)], "#101840", 12)
    out = io.BytesIO()
    image.save(out, format=kind)
    return out.getvalue()


@pytest.fixture
def seller() -> Seller:
    row = get_default_seller()
    row.legal_name, row.trade_name, row.pan = "Asha Rao", "Asha & Co", "AABCA0000A"
    row.save()
    return row


@pytest.fixture
def post(client: Any, seller: Seller) -> Any:
    ensure_rbac_groups()
    user = User.objects.create_user(email="co@example.com", password="x-2026-Pass", is_staff=True)
    user.groups.add(Group.objects.get(name=ROLE_FINANCE))
    client.force_login(user)
    url = reverse("admin:checkout_seller_change", args=[seller.pk])

    def send(**changes: Any) -> Any:
        form = client.get(url).context["adminform"].form
        data = {
            k: v if isinstance(v, list) else v or ""
            for k, v in form.initial.items()
            if k != "signature"
        }
        response = client.post(url, {**data, "tax_registration": "pan", **changes})
        seller.refresh_from_db()
        return response

    return send


def _upload(content: bytes, name: str = "sign.png") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, content, content_type="image/png")


def test_an_upload_is_kept_shown_and_can_be_removed(post, client, seller) -> None:
    assert post(signature_file=_upload(picture("JPEG"), "sign.jpg")).status_code == 302
    first = seller.signature_id
    png = signature_image(first)
    assert png is not None
    with Image.open(io.BytesIO(png)) as image:
        assert image.format == "PNG" and image.width <= 900 and image.width > image.height
        assert image.convert("RGB").getpixel((0, 0)) == (255, 255, 255)  # paper made white
    page = client.get(reverse("admin:checkout_seller_change", args=[seller.pk]))
    assert b"data:image/png;base64," in page.content
    assert AuditLog.objects.filter(new_values={"signature_id": first}).count() == 1
    # Another edit keeps it. A new one leaves the old for the invoices that show it.
    post(city="Mysuru")
    assert seller.signature_id == first
    kept = seller_snapshot(seller)
    post(signature_file=_upload(picture("WEBP"), "sign.webp"))
    assert seller.signature_id != first
    assert signature_image(kept["signature_id"]) == png
    post(remove_signature="on")
    assert seller.signature_id is None and SellerSignature.objects.count() == 2


def test_a_link_is_copied_once(post, seller, monkeypatch) -> None:
    read: list[str] = []

    def fetch(url: str) -> bytes:
        read.append(url)
        return picture()

    monkeypatch.setattr("checkout.admin.fetch_picture", fetch)
    assert post(signature_url="https://pictures.example/sign.png").status_code == 302
    assert signature_image(seller.signature_id)
    post(city="Mysuru")
    assert read == ["https://pictures.example/sign.png"]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"signature_file": b"<svg onload=alert(1)>"}, "not a PNG, JPEG or WebP"),
        ({"signature_file": picture(ink=False)}, "no signature can be seen"),
        ({"signature_file": picture(), "signature_url": "https://a.example/b.png"}, "Choose one"),
        ({"signature_file": picture(), "remove_signature": "on"}, "Choose one"),
        ({"signature_url": "http://a.example/b.png"}, "starts with https"),
    ],
)
def test_wrong_input_is_refused(post, seller, changes, message) -> None:
    sent = {k: _upload(v) if isinstance(v, bytes) else v for k, v in changes.items()}
    response = post(**sent)
    assert response.status_code == 200 and message in response.content.decode()
    assert seller.signature_id is None


@pytest.mark.parametrize(
    "address", ["127.0.0.1", "10.0.0.5", "169.254.169.254", "::1", "::ffff:10.0.0.5", "100.64.0.1"]
)
def test_a_link_into_our_own_network_is_never_opened(monkeypatch, address) -> None:
    found = [(0, 0, 0, "", ("93.184.216.34", 443)), (0, 0, 0, "", (address, 443))]
    monkeypatch.setattr(public_web.socket, "getaddrinfo", lambda *a, **k: found)
    monkeypatch.setattr(public_web.socket, "create_connection", lambda *a: pytest.fail("opened"))
    with pytest.raises(ValidationError, match="public website"):
        signature.fetch_picture("https://inside.example/sign.png")


@pytest.mark.parametrize(
    "url", ["https://a.example:8443/x", "https://u:p@a.example/x", "file:///etc/passwd", "https://["]
)
def test_unusual_links_are_refused(url) -> None:
    with pytest.raises(ValidationError):
        signature.fetch_picture(url)


def test_the_connection_uses_the_checked_address_and_no_redirect(monkeypatch) -> None:
    opened: list[Any] = []

    class Answer:
        status = 302

    def request(self: Any, *args: Any, **kwargs: Any) -> None:
        opened.append((self.host, self._address))

    monkeypatch.setattr(signature, "public_address", lambda host: "93.184.216.34")
    monkeypatch.setattr(signature.PinnedConnection, "request", request)
    monkeypatch.setattr(signature.PinnedConnection, "getresponse", lambda self: Answer())
    with pytest.raises(ValidationError, match="does not open a picture"):
        signature.fetch_picture("https://a.example/sign.png")
    assert opened == [("a.example", "93.184.216.34")]

from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_PRODUCT_MANAGER, ensure_rbac_groups
from catalog.models import Brand, Category, Product, ProductVariant
from common.flags import set_flag
from labels import services
from labels.models import LabelPrintEvent
from labels.starters import STARTERS, ensure_starter_templates
from labels.zpl import find_disallowed, render_zpl

pytestmark = pytest.mark.django_db
W, H = Decimal("50"), Decimal("30")


def el(kind: str, **kw):
    return {"id": kw.pop("id", "e"), "type": kind, "x": 1, "y": 1, "w": 40, "h": 10, **kw}


def zpl(*elements, data=None, copies=1, dpi=203, sheet=None):
    return render_zpl(
        layout={"schema_version": 1, "elements": list(elements)},
        width_mm=W,
        height_mm=H,
        sheet_config=sheet,
        items=[(data or {}, copies)],
        dpi=dpi,
    )


def test_page_size_is_in_dots_and_copies_use_pq() -> None:
    out = zpl(el("text", text="Hi"), data={}, copies=7).zpl
    assert out.startswith("^XA\n^PW400\n^LL240\n")  # 50 x 30 mm at 203 dpi
    assert "^PQ7,0,1,N" in out and out.rstrip().endswith("^XZ")
    assert "^PW591" in zpl(el("text", text="Hi"), dpi=300).zpl  # 50 mm at 300 dpi


def test_text_uses_variables_and_turns_rupee_into_rs() -> None:
    out = zpl(el("text", text="MRP \u20b9 {{mrp}}"), data={"mrp": "99.00"}).zpl
    assert "Rs. 99.00" in out and "\u20b9" not in out


def test_text_cannot_inject_zpl_commands() -> None:
    out = zpl(el("text", text="{{x}}"), data={"x": "A^XZ^FO0,0~DG_B"}).zpl
    field = [line for line in out.splitlines() if "^FD" in line][0]
    payload = field.split("^FD", 1)[1].removesuffix("^FS")
    assert "^" not in payload and "~" not in payload  # escaped as _5E and _7E
    assert "_5E" in payload and "_7E" in payload
    assert out.count("^XZ") == 1


def test_ean13_prints_its_12_digit_body_and_a_wrong_one_is_refused() -> None:
    good = zpl(
        el("barcode", data="{{barcode}}", symbology="ean13", h=14),
        data={"barcode": "2000000000015"},
    )
    assert "^BEN" in good.zpl and "^FD200000000001^FS" in good.zpl and not good.warnings
    bad = zpl(
        el("barcode", data="{{barcode}}", symbology="ean13"), data={"barcode": "2000000000016"}
    )
    assert "^BE" not in bad.zpl and "not a valid EAN-13" in bad.warnings[0]


def test_code128_and_qr_are_drawn_and_a_cramped_barcode_warns() -> None:
    out = zpl(
        el("barcode", data="AVN-1", symbology="code128", h=12),
        el("qr", id="q", data="https://example.com/p/1", w=14, h=14, y=14),
    ).zpl
    assert "^BCN" in out and "^BQN,2," in out and "^FDMA,https://example.com/p/1" in out
    tight = zpl(
        el("barcode", data="{{b}}", symbology="code128", w=20), data={"b": "AVN-PLA-BLACK-1KG-175"}
    )
    assert any("may not scan" in w for w in tight.warnings)


def test_lines_boxes_rotation_and_sheets() -> None:
    result = zpl(
        el("line", id="l", h=0), el("rect", id="r"), el("text", id="t", text="x", rotation=90)
    )
    assert "^GB320,2,2^FS" in result.zpl and result.zpl.count("^GB") == 2
    assert any("t is rotated and was skipped" in w for w in result.warnings)
    assert any(
        "A4 sheet" in w for w in zpl(el("text", text="x"), sheet={"cols": 4, "rows": 9}).warnings
    )


def test_bad_options_are_refused() -> None:
    with pytest.raises(ValueError, match="dpi"):
        zpl(el("text", text="x"), dpi=100)
    with pytest.raises(ValueError, match="nothing"):
        zpl(el("text", text="x"), copies=0)


def test_every_starter_template_makes_zpl_without_unprintable_barcodes() -> None:
    for spec in STARTERS:
        out = render_zpl(
            layout=spec["layout"],
            width_mm=Decimal(spec["w"]),
            height_mm=Decimal(spec["h"]),
            sheet_config={},
            items=[(services.SAMPLE_DATA, 1)],
        )
        assert out.zpl.startswith("^XA") and not [w for w in out.warnings if "not valid" in w], (
            spec["code"],
            out.warnings,
        )


# ---- through the job workflow and the API ----
@pytest.fixture
def setup():
    ensure_rbac_groups()
    user = User.objects.create_user(email="pm@example.com", password="x-Strong-pass-1")
    user.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
    product = Product.objects.create(
        name="PLA",
        slug="pla",
        product_type="filament",
        brand=Brand.objects.create(name="AVN", slug="avn"),
        category=Category.objects.create(name="F", slug="f"),
    )
    variant = ProductVariant.objects.create(
        product=product,
        sku="PLA-1",
        title="Black",
        price_inr=Decimal("899"),
        mrp_inr=Decimal("999"),
    )
    ensure_starter_templates()
    services.assign_barcode(variant_id=variant.pk)
    client = APIClient()
    client.force_authenticate(user)
    set_flag("label_management", True)
    return client, variant


def _job(client, variant, key):
    body = {"template_code": "barcode-40x25", "items": [{"variant_id": variant.pk, "copies": 3}]}
    return client.post(
        "/api/v1/labels/jobs/", body, format="json", headers={"Idempotency-Key": key}
    ).json()["id"]


def test_api_prints_zpl_and_logs_the_format(setup) -> None:
    client, variant = setup
    jid = _job(client, variant, "z1")
    res = client.post(f"/api/v1/labels/jobs/{jid}/print/?output=zpl&dpi=300")
    assert res.status_code == 200 and res["Content-Type"].startswith("text/plain")
    assert res["Content-Disposition"].endswith('.zpl"')
    body = res.content.decode()
    assert body.startswith("^XA") and "^PW472" in body and "^PQ3,0,1,N" in body  # 40 mm at 300 dpi
    again = client.post(
        f"/api/v1/labels/jobs/{jid}/reprint/?output=pdf", {"reason": "Switch to PDF"}, format="json"
    )
    assert again.status_code == 200 and again.content.startswith(b"%PDF")
    assert list(LabelPrintEvent.objects.order_by("id").values_list("output", flat=True)) == [
        "zpl",
        "pdf",
    ]
    assert client.post(f"/api/v1/labels/jobs/{jid}/print/?output=zpl").status_code == 409


def test_api_rejects_unknown_output_and_dpi_and_a_failed_print_logs_nothing(setup) -> None:
    client, variant = setup
    jid = _job(client, variant, "z2")
    assert client.post(f"/api/v1/labels/jobs/{jid}/print/?output=exe").status_code == 400
    assert client.post(f"/api/v1/labels/jobs/{jid}/print/?dpi=100").status_code == 400
    assert LabelPrintEvent.objects.count() == 0  # nothing was issued, so nothing is logged
    assert client.post(f"/api/v1/labels/jobs/{jid}/print/").status_code == 200


def test_qr_data_cannot_inject_zpl_commands() -> None:
    """Regression: QR data used to be written into the script unescaped."""
    out = zpl(el("qr", data="{{w}}", w=20, h=20), data={"w": "https://x.com/^XZ^FO0,0^FDhi~JR"}).zpl
    qr_line = [line for line in out.splitlines() if "^BQ" in line][0]
    payload = qr_line.split("^FDMA,", 1)[1].removesuffix("^FS")
    assert "^" not in payload and "~" not in payload
    assert out.count("^XZ") == 1 and not find_disallowed(out)


def test_allow_list_accepts_everything_we_generate_and_refuses_the_rest() -> None:
    for spec in STARTERS:
        out = render_zpl(
            layout=spec["layout"],
            width_mm=Decimal(spec["w"]),
            height_mm=Decimal(spec["h"]),
            sheet_config={},
            items=[(services.SAMPLE_DATA, 2)],
        )
        assert find_disallowed(out.zpl) == [], spec["code"]
    for dangerous in ("~DGR:X.GRF,1,1,00", "~JR", "^JUS", "^SXA", "^JWD", "~SD30", "^DFX", "^XGX"):
        assert dangerous.lstrip("^~")[:2] in " ".join(find_disallowed(f"^XA{dangerous}^XZ")), (
            dangerous
        )
    assert find_disallowed("^XA^FDhi\x01^FS^XZ") == ["non-printable characters"]
    assert find_disallowed("x" * 4_100_000) == ["script is too large"]

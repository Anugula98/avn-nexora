from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import (
    ROLE_CUSTOMER,
    ROLE_INVENTORY_MANAGER,
    ROLE_PRODUCT_MANAGER,
    ensure_rbac_groups,
)
from catalog.models import Brand, Category, Product, ProductVariant
from common.flags import set_flag
from labels import barcodes, services
from labels.models import (
    BarcodeIdentifier,
    LabelJob,
    LabelJobItem,
    LabelPrintEvent,
    LabelTemplateVersion,
)
from labels.renderer import fill, render_labels
from labels.schema import LayoutError, validate_layout, validate_sheet_config
from labels.starters import STARTERS, ensure_starter_templates

pytestmark = pytest.mark.django_db
W, H = Decimal("50"), Decimal("30")


def text(i="t", **kw):
    return {"id": i, "type": "text", "x": 1, "y": 1, "w": 20, "h": 5, "text": "{{sku}}", **kw}


def layout(*els):
    return {"schema_version": 1, "elements": list(els)}


@pytest.fixture
def variant() -> ProductVariant:
    product = Product.objects.create(
        name="PLA Filament",
        slug="pla",
        product_type="filament",
        brand=Brand.objects.create(name="AVN", slug="avn"),
        category=Category.objects.create(name="Filaments", slug="filaments"),
    )
    return ProductVariant.objects.create(
        product=product,
        sku="PLA-BLK-1KG",
        title="Black 1kg",
        price_inr=Decimal("899"),
        mrp_inr=Decimal("999"),
    )


@pytest.fixture
def staff() -> User:
    ensure_rbac_groups()
    user = User.objects.create_user(email="pm@example.com", password="x-Strong-pass-1")
    user.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
    return user


# ------------------------------------------------------------------ barcode numbers
def test_ean13_check_digit_known_values() -> None:
    assert barcodes.ean13_check_digit("400638133393") == 1  # a published EAN-13: 4006381333931
    assert barcodes.is_valid_ean13("4006381333931")
    assert not barcodes.is_valid_ean13("4006381333932")
    assert not barcodes.is_valid_ean13("400638133393")


def test_instore_numbers_are_valid_and_in_the_internal_range() -> None:
    code = barcodes.instore_ean13(1)
    assert code.startswith("200") and barcodes.is_valid_ean13(code)
    with pytest.raises(ValueError):
        barcodes.instore_ean13(0)


# ------------------------------------------------------------------ layout rules
def test_layout_accepts_a_good_layout_and_lists_every_problem_in_a_bad_one() -> None:
    validate_layout(layout(text()), width_mm=W, height_mm=H)
    bad = layout(
        text("a", text="{{nope}}"),
        {"id": "a", "type": "script", "x": 0, "y": 0, "w": 1, "h": 1},
        text("c", x=45, w=20),
        text("d", font_size=1),
    )
    with pytest.raises(LayoutError) as err:
        validate_layout(bad, width_mm=W, height_mm=H)
    joined = " ".join(err.value.errors)
    for needle in (
        "unknown variable",
        "type must be one of",
        "used twice",
        "right edge",
        "font_size",
    ):
        assert needle in joined


def test_sheet_must_fit_the_page() -> None:
    ok = {"cols": 4, "rows": 9, "margin_left_mm": 5, "margin_top_mm": 10}
    assert validate_sheet_config(ok, width_mm=Decimal("50"), height_mm=Decimal("30"))
    with pytest.raises(LayoutError):
        validate_sheet_config(
            {"cols": 5, "rows": 1}, width_mm=Decimal("50"), height_mm=Decimal("30")
        )
    with pytest.raises(LayoutError):
        validate_sheet_config({"cols": 1, "rows": 1, "evil": 1}, width_mm=W, height_mm=H)


# ------------------------------------------------------------------ renderer
def test_fill_only_replaces_known_names_and_evaluates_nothing() -> None:
    assert fill("{{sku}} {{ mrp }} {{x}}", {"sku": "A", "mrp": "9"}) == "A 9 "
    assert fill("{{ __import__('os') }}", {}) == "{{ __import__('os') }}"


def test_render_makes_a_pdf_one_page_per_label_and_a4_sheets_pack_labels() -> None:
    lay = layout(text(text="MRP \u20b9 {{mrp}}"))
    roll = render_labels(
        layout=lay, width_mm=W, height_mm=H, sheet_config={}, items=[({"mrp": "99.00"}, 3)]
    )
    assert roll.pdf.startswith(b"%PDF") and roll.pdf.count(b"/Type /Page\n") == 3
    sheet = {"cols": 4, "rows": 9}
    packed = render_labels(
        layout=lay, width_mm=W, height_mm=H, sheet_config=sheet, items=[({"mrp": "1"}, 37)]
    )
    assert packed.pdf.count(b"/Type /Page\n") == 2  # 36 per A4 page, so 37 labels need 2


def test_rendering_is_repeatable() -> None:
    lay = layout(text())
    a = render_labels(
        layout=lay, width_mm=W, height_mm=H, sheet_config={}, items=[({"sku": "A"}, 1)]
    )
    b = render_labels(
        layout=lay, width_mm=W, height_mm=H, sheet_config={}, items=[({"sku": "A"}, 1)]
    )
    assert a.pdf == b.pdf


def test_a_wrong_ean13_is_not_drawn_and_warns() -> None:
    lay = layout(
        {
            "id": "b",
            "type": "barcode",
            "x": 1,
            "y": 1,
            "w": 40,
            "h": 15,
            "data": "{{barcode}}",
            "symbology": "ean13",
        }
    )
    bad = render_labels(
        layout=lay,
        width_mm=W,
        height_mm=H,
        sheet_config={},
        items=[({"barcode": "2000000000016"}, 1)],
    )
    assert "not a valid EAN-13" in bad.warnings[0]
    good = render_labels(
        layout=lay,
        width_mm=W,
        height_mm=H,
        sheet_config={},
        items=[({"barcode": "2000000000015"}, 1)],
    )
    assert not good.warnings and len(good.pdf) > len(bad.pdf)


def test_a_cramped_barcode_warns_it_may_not_scan() -> None:
    lay = layout(
        {
            "id": "b",
            "type": "barcode",
            "x": 1,
            "y": 1,
            "w": 20,
            "h": 15,
            "data": "{{barcode}}",
            "symbology": "code128",
        }
    )
    result = render_labels(
        layout=lay,
        width_mm=W,
        height_mm=H,
        sheet_config={},
        items=[({"barcode": "AVN-PLA-BLACK-1KG-175"}, 1)],
    )
    assert any("may not scan" in w for w in result.warnings)


# ------------------------------------------------------------------ barcodes service
def test_assign_generates_valid_unique_codes_and_keeps_one_primary(variant, staff) -> None:
    first = services.assign_barcode(variant_id=variant.pk, actor=staff)
    assert barcodes.is_valid_ean13(first.value) and first.is_primary
    mine = services.assign_barcode(variant_id=variant.pk, value="4006381333931", actor=staff)
    first.refresh_from_db()
    assert mine.is_primary and not first.is_primary
    assert services.lookup_barcode("4006381333931")["sku"] == "PLA-BLK-1KG"


def test_assign_refuses_bad_and_duplicate_values(variant, staff) -> None:
    other = ProductVariant.objects.create(
        product=variant.product, sku="PLA-RED", title="Red", price_inr=Decimal("1")
    )
    services.assign_barcode(variant_id=variant.pk, value="4006381333931")
    with pytest.raises(services.LabelError, match="already used"):
        services.assign_barcode(variant_id=other.pk, value="4006381333931")
    with pytest.raises(services.LabelError, match="check digit"):
        services.assign_barcode(variant_id=other.pk, value="4006381333932")
    with pytest.raises(services.LabelError, match="does not exist"):
        services.assign_barcode(variant_id=999999)
    again = services.assign_barcode(variant_id=variant.pk, value="4006381333931")
    assert BarcodeIdentifier.objects.filter(value="4006381333931").count() == 1 and again


def test_database_allows_only_one_primary_per_variant(variant) -> None:
    BarcodeIdentifier.objects.create(
        variant_id=variant.pk, barcode_type="code128", value="A1", is_primary=True
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        BarcodeIdentifier.objects.create(
            variant_id=variant.pk, barcode_type="code128", value="A2", is_primary=True
        )


# ------------------------------------------------------------------ versions
def test_published_layouts_are_immutable_and_a_new_draft_becomes_v2(staff) -> None:
    t = services.create_template(
        code="t1",
        name="T",
        category="barcode",
        width_mm=W,
        height_mm=H,
        layout=layout(text()),
        actor=staff,
    )
    v1 = services.publish_template(template=t, actor=staff)
    v1.schema_json = layout(text("zz"))
    with pytest.raises(PermissionError):
        v1.save()
    with pytest.raises(PermissionError):
        v1.delete()
    v2 = services.save_draft(template=t, layout=layout(text(), text("b", y=8)), actor=staff)
    assert v2.version == 2
    services.publish_template(template=t, actor=staff)
    v1.refresh_from_db()
    assert v1.status == LabelTemplateVersion.STATUS_ARCHIVED
    assert t.versions.filter(status="published").count() == 1


def test_nothing_to_publish_and_empty_layouts_are_refused(staff) -> None:
    t = services.create_template(
        code="t2", name="T", category="barcode", width_mm=W, height_mm=H, actor=staff
    )
    with pytest.raises(services.LabelError, match="empty"):
        services.publish_template(template=t, actor=staff)
    services.save_draft(template=t, layout=layout(text()), actor=staff)
    services.publish_template(template=t, actor=staff)
    with pytest.raises(services.LabelError, match="no draft"):
        services.publish_template(template=t, actor=staff)


def test_starter_templates_are_the_seven_presets_and_all_render() -> None:
    assert len(ensure_starter_templates()) == 7 and ensure_starter_templates() == []
    assert {s["category"] for s in STARTERS} == {
        "barcode",
        "mrp",
        "product",
        "shipping",
        "warranty",
    }
    for spec in STARTERS:
        result = render_labels(
            layout=spec["layout"],
            width_mm=Decimal(spec["w"]),
            height_mm=Decimal(spec["h"]),
            sheet_config={},
            items=[(services.SAMPLE_DATA, 1)],
        )
        assert result.pdf.startswith(b"%PDF"), spec["code"]
        assert not [w for w in result.warnings if "not valid" in w or "does not fit" in w], (
            spec["code"],
            result.warnings,
        )


# ------------------------------------------------------------------ jobs
def _published(staff, code="mrp-test", category="mrp"):
    t = services.create_template(
        code=code,
        name="MRP",
        category=category,
        width_mm=W,
        height_mm=H,
        actor=staff,
        layout=layout(
            text(text="{{product_name}} MRP {{mrp}}"),
            {
                "id": "b",
                "type": "barcode",
                "x": 1,
                "y": 8,
                "w": 40,
                "h": 15,
                "data": "{{barcode}}",
                "symbology": "ean13",
            },
        ),
    )
    services.publish_template(template=t, actor=staff)
    return t


def test_job_snapshots_data_and_survives_later_catalogue_changes(variant, staff) -> None:
    _published(staff)
    services.assign_barcode(variant_id=variant.pk, actor=staff)
    job, created = services.create_job(
        template_code="mrp-test",
        items=[{"variant_id": variant.pk, "copies": 2}],
        declarations={"country_of_origin": "India"},
        actor=staff,
    )
    assert created
    snap = job.items.get().data_snapshot
    assert snap["mrp"] == "999.00" and snap["country_of_origin"] == "India"
    variant.mrp_inr = Decimal("1500")
    variant.save()
    first = services.print_job(job=job, actor=staff)
    assert first.label_count == 2 and job.items.get().data_snapshot["mrp"] == "999.00"
    # MRP labels note what a reviewer should check; they do not block the job.
    assert any("Legal Metrology" in w for w in job.warnings)


def test_job_is_refused_without_barcode_or_mrp(variant, staff) -> None:
    _published(staff)
    with pytest.raises(services.LabelError, match="no barcode"):
        services.create_job(template_code="mrp-test", items=[{"variant_id": variant.pk}])
    services.assign_barcode(variant_id=variant.pk)
    ProductVariant.objects.filter(pk=variant.pk).update(mrp_inr=None)
    with pytest.raises(services.LabelError, match="no MRP"):
        services.create_job(template_code="mrp-test", items=[{"variant_id": variant.pk}])


def test_job_is_refused_when_mrp_is_below_price(variant, staff, monkeypatch) -> None:
    # The catalogue's own constraint stops this today; the check is a second line of defence.
    _published(staff)
    services.assign_barcode(variant_id=variant.pk)
    real = services.catalog_services.get_variant_label_data
    monkeypatch.setattr(
        services.catalog_services,
        "get_variant_label_data",
        lambda vid: {**(real(vid) or {}), "mrp_inr": Decimal("100")},
    )
    with pytest.raises(services.LabelError, match="below the selling price"):
        services.create_job(template_code="mrp-test", items=[{"variant_id": variant.pk}])


def test_job_rejects_unknown_declaration_keys_and_unpublished_templates(variant, staff) -> None:
    services.create_template(
        code="draft-only", name="D", category="barcode", width_mm=W, height_mm=H, actor=staff
    )
    with pytest.raises(services.LabelError, match="no published"):
        services.create_job(template_code="draft-only", items=[{"variant_id": variant.pk}])
    _published(staff)
    services.assign_barcode(variant_id=variant.pk)
    with pytest.raises(services.LabelError, match="cannot be set here"):
        services.create_job(
            template_code="mrp-test", items=[{"variant_id": variant.pk}], declarations={"mrp": "1"}
        )


def test_same_idempotency_key_returns_the_same_job(variant, staff) -> None:
    _published(staff)
    services.assign_barcode(variant_id=variant.pk)
    args: dict[str, Any] = {
        "template_code": "mrp-test",
        "items": [{"variant_id": variant.pk}],
        "idempotency_key": "k-1",
    }
    one, c1 = services.create_job(**args)
    two, c2 = services.create_job(**args)
    assert (c1, c2, one.pk) == (True, False, two.pk) and LabelJob.objects.count() == 1


def test_every_print_is_logged_and_reprints_need_a_reason(variant, staff) -> None:
    _published(staff)
    services.assign_barcode(variant_id=variant.pk)
    job, _ = services.create_job(template_code="mrp-test", items=[{"variant_id": variant.pk}])
    with pytest.raises(services.LabelError, match="not been printed"):
        services.reprint_job(job=job, reason="because", actor=staff)
    services.print_job(job=job, actor=staff)
    with pytest.raises(services.LabelError, match="already printed"):
        services.print_job(job=job, actor=staff)
    with pytest.raises(services.LabelError, match="reason"):
        services.reprint_job(job=job, reason=" ", actor=staff)
    again = services.reprint_job(job=job, reason="Roll jammed", actor=staff)
    assert again.content.startswith(b"%PDF")
    assert list(job.events.values_list("action", flat=True)) == ["reprinted", "rendered"]


def test_history_and_items_are_append_only(variant, staff) -> None:
    _published(staff)
    services.assign_barcode(variant_id=variant.pk)
    job, _ = services.create_job(template_code="mrp-test", items=[{"variant_id": variant.pk}])
    services.print_job(job=job, actor=staff)
    item, event = LabelJobItem.objects.get(), LabelPrintEvent.objects.get()
    for obj in (item, event):
        with pytest.raises(PermissionError):
            obj.save()
        with pytest.raises(PermissionError):
            obj.delete()


# ------------------------------------------------------------------ API
@pytest.fixture
def api(staff) -> APIClient:
    client = APIClient()
    client.force_authenticate(staff)
    return client


def test_api_is_hidden_until_the_flag_is_on(api) -> None:
    set_flag("label_management", False)
    assert api.get("/api/v1/labels/templates/").status_code == 404


def test_api_full_flow_design_publish_barcode_job_print_reprint(api, variant) -> None:
    set_flag("label_management", True)
    made = api.post(
        "/api/v1/labels/templates/",
        {
            "code": "api-mrp",
            "name": "API MRP",
            "category": "mrp",
            "width_mm": "50",
            "height_mm": "30",
        },
        format="json",
    )
    assert made.status_code == 201, made.content
    tid = made.json()["id"]
    bad = api.put(
        f"/api/v1/labels/templates/{tid}/draft/",
        {"layout": layout(text(text="{{evil}}"))},
        format="json",
    )
    assert bad.status_code == 400 and "unknown variable" in bad.json()["detail"]
    ok = api.put(
        f"/api/v1/labels/templates/{tid}/draft/",
        {
            "layout": layout(
                text(text="{{product_name}} {{mrp}}"),
                {
                    "id": "b",
                    "type": "barcode",
                    "x": 1,
                    "y": 8,
                    "w": 40,
                    "h": 15,
                    "data": "{{barcode}}",
                    "symbology": "ean13",
                },
            )
        },
        format="json",
    )
    assert ok.status_code == 200
    prev = api.post(f"/api/v1/labels/templates/{tid}/preview/", {}, format="json")
    assert prev.status_code == 200 and prev["Content-Type"] == "application/pdf"
    assert prev["Content-Disposition"].startswith("inline")
    assert api.post(f"/api/v1/labels/templates/{tid}/publish/").status_code == 200
    code = api.post("/api/v1/labels/barcodes/assign/", {"variant_id": variant.pk}, format="json")
    assert code.status_code == 201
    found = api.get("/api/v1/labels/barcodes/lookup/", {"value": code.json()["value"]})
    assert found.json()["sku"] == "PLA-BLK-1KG"
    body = {"template_code": "api-mrp", "items": [{"variant_id": variant.pk, "copies": 3}]}
    job = api.post("/api/v1/labels/jobs/", body, format="json", headers={"Idempotency-Key": "abc"})
    assert job.status_code == 201
    again = api.post(
        "/api/v1/labels/jobs/", body, format="json", headers={"Idempotency-Key": "abc"}
    )
    assert again.status_code == 200 and again.json()["id"] == job.json()["id"]
    jid = job.json()["id"]
    printed = api.post(f"/api/v1/labels/jobs/{jid}/print/")
    assert printed.status_code == 200 and printed.content.startswith(b"%PDF")
    assert api.post(f"/api/v1/labels/jobs/{jid}/print/").status_code == 409
    assert api.post(f"/api/v1/labels/jobs/{jid}/reprint/", {}, format="json").status_code == 400
    reprint = api.post(
        f"/api/v1/labels/jobs/{jid}/reprint/", {"reason": "Label torn"}, format="json"
    )
    assert reprint.status_code == 200
    assert [e["action"] for e in api.get(f"/api/v1/labels/jobs/{jid}/").json()["events"]] == [
        "reprinted",
        "rendered",
    ]


def test_permissions_designing_is_separate_from_printing(variant) -> None:
    set_flag("label_management", True)
    ensure_rbac_groups()
    inventory = User.objects.create_user(email="inv@example.com", password="x-Strong-pass-1")
    inventory.groups.add(Group.objects.get(name=ROLE_INVENTORY_MANAGER))
    customer = User.objects.create_user(email="c@example.com", password="x-Strong-pass-1")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    inv_client, cust_client = APIClient(), APIClient()
    inv_client.force_authenticate(inventory)
    cust_client.force_authenticate(customer)
    # The inventory manager may print but may not design, publish or assign barcodes.
    assert inv_client.get("/api/v1/labels/templates/").status_code == 200  # may see, not change
    assert inv_client.post("/api/v1/labels/templates/", {}, format="json").status_code == 403
    assert inv_client.get("/api/v1/labels/jobs/").status_code == 200
    assert inv_client.post("/api/v1/labels/templates/1/publish/").status_code == 403
    assert (
        inv_client.post(
            "/api/v1/labels/barcodes/assign/", {"variant_id": variant.pk}, format="json"
        ).status_code
        == 403
    )
    assert inv_client.get("/api/v1/labels/barcodes/lookup/", {"value": "x"}).status_code == 404
    for path in (
        "/api/v1/labels/templates/",
        "/api/v1/labels/jobs/",
        "/api/v1/labels/barcodes/lookup/",
    ):
        assert cust_client.get(path).status_code == 403
        assert APIClient().get(path).status_code in (401, 403)


def test_template_list_says_which_are_published_and_job_list_shows_label_counts(
    api, variant, staff
) -> None:
    set_flag("label_management", True)
    ensure_starter_templates()
    services.create_template(
        code="unpublished", name="U", category="barcode", width_mm=W, height_mm=H, actor=staff
    )
    rows = {r["code"]: r for r in api.get("/api/v1/labels/templates/").json()}
    assert (
        rows["mrp-50x30"]["is_published"] is True and rows["unpublished"]["is_published"] is False
    )
    services.assign_barcode(variant_id=variant.pk)
    services.create_job(
        template_code="barcode-40x25", items=[{"variant_id": variant.pk, "copies": 4}], actor=staff
    )
    jobs = api.get("/api/v1/labels/jobs/").json()
    assert jobs[0]["labels"] == 4 and jobs[0]["template"] == "barcode-40x25"


# ------------------------------------------------------------------ variant picker
def test_variant_search_finds_by_sku_name_and_id_with_the_primary_barcode(variant, staff) -> None:
    code = services.assign_barcode(variant_id=variant.pk, actor=staff)
    by_sku = services.search_variants("blk-1")
    assert [r["id"] for r in by_sku] == [variant.pk]
    assert by_sku[0] == {
        "id": variant.pk,
        "sku": "PLA-BLK-1KG",
        "product_name": "PLA Filament",
        "variant_name": "Black 1kg",
        "brand_name": "AVN",
        "is_active": True,
        "barcode": code.value,
    }
    assert [r["id"] for r in services.search_variants("filament")] == [variant.pk]
    assert [r["id"] for r in services.search_variants(str(variant.pk))] == [variant.pk]
    assert services.search_variants("   ") == []
    assert services.search_variants("no-such-thing") == []


def test_variant_search_lists_inactive_variants_last_and_caps_the_result(variant) -> None:
    old = ProductVariant.objects.create(
        product=variant.product,
        sku="PLA-AAA-OLD",
        title="Old stock",
        price_inr=Decimal("899"),
        mrp_inr=Decimal("999"),
        is_active=False,
    )
    rows = services.search_variants("PLA")
    assert [r["id"] for r in rows] == [variant.pk, old.pk]
    assert rows[1]["is_active"] is False and rows[1]["barcode"] == ""
    for i in range(25):
        ProductVariant.objects.create(
            product=variant.product,
            sku=f"PLA-X-{i:02d}",
            title=f"X {i}",
            price_inr=Decimal("899"),
            mrp_inr=Decimal("999"),
        )
    assert len(services.search_variants("PLA")) == 20


def test_variant_search_api_needs_print_rights_and_the_flag(variant) -> None:
    ensure_rbac_groups()
    inventory = User.objects.create_user(email="inv2@example.com", password="x-Strong-pass-1")
    inventory.groups.add(Group.objects.get(name=ROLE_INVENTORY_MANAGER))
    customer = User.objects.create_user(email="c2@example.com", password="x-Strong-pass-1")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    inv_client, cust_client = APIClient(), APIClient()
    inv_client.force_authenticate(inventory)
    cust_client.force_authenticate(customer)
    set_flag("label_management", False)
    assert inv_client.get("/api/v1/labels/variants/", {"q": "PLA"}).status_code == 404
    set_flag("label_management", True)
    found = inv_client.get("/api/v1/labels/variants/", {"q": "PLA"})
    assert found.status_code == 200 and found.json()[0]["sku"] == "PLA-BLK-1KG"
    assert cust_client.get("/api/v1/labels/variants/", {"q": "PLA"}).status_code == 403
    assert APIClient().get("/api/v1/labels/variants/", {"q": "PLA"}).status_code in (401, 403)


# ------------------------------------------------------------------ variables (one source)
def test_every_variable_has_a_sample_and_no_sample_is_orphaned() -> None:
    """The Studio shows these samples; a name added to one list but not the other fails here."""
    from labels.schema import VARIABLES

    assert set(services.SAMPLE_DATA) == set(VARIABLES)


def test_variables_api_returns_the_server_list_in_order(api) -> None:
    from labels.schema import VARIABLES

    set_flag("label_management", False)
    assert api.get("/api/v1/labels/variables/").status_code == 404
    set_flag("label_management", True)
    got = api.get("/api/v1/labels/variables/")
    assert got.status_code == 200
    assert got.json() == [
        {"name": n, "label": label, "sample": services.SAMPLE_DATA[n]}
        for n, label in VARIABLES.items()
    ]


def test_variables_api_needs_print_rights() -> None:
    set_flag("label_management", True)
    ensure_rbac_groups()
    inventory = User.objects.create_user(email="inv3@example.com", password="x-Strong-pass-1")
    inventory.groups.add(Group.objects.get(name=ROLE_INVENTORY_MANAGER))
    customer = User.objects.create_user(email="c3@example.com", password="x-Strong-pass-1")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    a, b = APIClient(), APIClient()
    a.force_authenticate(inventory)
    b.force_authenticate(customer)
    assert a.get("/api/v1/labels/variables/").status_code == 200
    assert b.get("/api/v1/labels/variables/").status_code == 403


def test_method_permission_reads_per_request_and_documents_both() -> None:
    from types import SimpleNamespace
    from typing import cast

    from labelprint.views import AgentListCreateView, LabelPrinterListCreateView
    from labels.views import TemplateListCreateView

    assert (
        TemplateListCreateView.required_permission
        == "print_labels to read, manage_labels to change"
    )
    assert AgentListCreateView.required_permission == "manage_labels"
    view = TemplateListCreateView()
    view.request = cast(Any, SimpleNamespace(method="GET"))
    assert view.required_permission == "print_labels"
    view.request = cast(Any, SimpleNamespace(method="POST"))
    assert view.required_permission == "manage_labels"
    printers = LabelPrinterListCreateView()
    printers.request = cast(Any, SimpleNamespace(method="GET"))
    assert printers.required_permission == "print_labels"

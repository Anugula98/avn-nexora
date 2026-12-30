"""Business rules for barcodes, label layouts and label jobs.

Views and admin call these functions; none of the rules live in a view or a serializer.
Other apps are read only through their ``services`` (``catalog.services``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Max, Sum

from audit.services import record_audit_event
from catalog import services as catalog_services
from labels import barcodes
from labels.models import (
    BarcodeCounter,
    BarcodeIdentifier,
    LabelJob,
    LabelJobItem,
    LabelPrintEvent,
    LabelTemplate,
    LabelTemplateVersion,
)
from labels.renderer import MAX_LABELS_PER_JOB, RenderResult, render_labels
from labels.schema import (
    VARIABLES,
    LayoutError,
    empty_layout,
    validate_layout,
    validate_sheet_config,
    variables_in,
)
from labels.zpl import SUPPORTED_DPI, render_zpl

MAX_ITEMS_PER_JOB = 200
MAX_DECLARATION_LENGTH = 200

# Values a person types for a job. Everything else on a label comes from the catalogue.
DECLARATION_KEYS = (
    "net_quantity",
    "unit_sale_price",
    "manufacturer_name",
    "packer_name",
    "importer_name",
    "country_of_origin",
    "month_year",
    "batch_number",
    "manufacture_date",
    "expiry_date",
    "customer_care",
    "website",
    "serial_number",
    "warranty_period",
)

# Product type -> starter template (docs/abms: product-specific template mapping).
PRODUCT_TYPE_TEMPLATES = {
    "printer": "electronics-100x75",
    "scanner": "electronics-100x75",
    "filament": "filament-100x50",
    "resin": "product-70x40",
    "accessory": "mrp-50x30",
    "spare_part": "barcode-40x25",
    "printed_product": "product-70x40",
}

# Fields the owner's compliance reviewer may require on a packaged-goods label. These are
# warnings, not rules: the legally required set depends on the product and packaging, so a
# professional must confirm it (docs/abms/00_repo_audit.md, "Compliance").
MRP_REVIEW_FIELDS = (
    "manufacturer_name",
    "country_of_origin",
    "net_quantity",
    "month_year",
    "customer_care",
)

SAMPLE_DATA: dict[str, str] = {
    "brand_name": "AVN Nexora",
    "product_name": "SAMPLE PLA Filament",
    "variant_name": "Black, 1.75 mm, 1 kg",
    "sku": "SAMPLE-PLA-BLK",
    "hsn_code": "3916",
    "barcode": "2000000000015",
    "mrp": "999.00",
    "selling_price": "899.00",
    "net_quantity": "1 kg",
    "unit_sale_price": "\u20b9 999.00 per kg",
    "manufacturer_name": "Sample Manufacturer Pvt Ltd",
    "packer_name": "Sample Packer",
    "importer_name": "",
    "country_of_origin": "India",
    "month_year": "01/2027",
    "batch_number": "B-0001",
    "manufacture_date": "2027-01-01",
    "expiry_date": "",
    "customer_care": "support@example.com",
    "website": "https://example.com",
    "serial_number": "SN0001",
    "warranty_period": "12 months",
    "printed_on": "2027-01-01",
}


class LabelError(ValueError):
    """A rule was broken. The message is safe to show to staff."""


class AlreadyPrintedError(LabelError):
    """The job was printed before, so another print must be a reprint with a reason."""


def _layout_error(exc: LayoutError) -> LabelError:
    return LabelError("Layout not valid: " + " ".join(exc.errors))


# --------------------------------------------------------------------------- templates


def _check_size(width_mm: Decimal, height_mm: Decimal, sheet: dict[str, Any] | None) -> dict:
    if not (Decimal("10") <= width_mm <= Decimal("400")):
        raise LabelError("Label width must be between 10 and 400 mm.")
    if not (Decimal("10") <= height_mm <= Decimal("600")):
        raise LabelError("Label height must be between 10 and 600 mm.")
    try:
        return validate_sheet_config(sheet, width_mm=width_mm, height_mm=height_mm)
    except LayoutError as exc:
        raise _layout_error(exc) from exc


@transaction.atomic
def create_template(
    *,
    code: str,
    name: str,
    category: str,
    width_mm: Decimal,
    height_mm: Decimal,
    sheet_config: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
    is_system: bool = False,
    actor: Any = None,
) -> LabelTemplate:
    sheet = _check_size(width_mm, height_mm, sheet_config)
    layout = layout if layout is not None else empty_layout()
    try:
        validate_layout(layout, width_mm=width_mm, height_mm=height_mm)
    except LayoutError as exc:
        raise _layout_error(exc) from exc
    if LabelTemplate.objects.filter(code=code).exists():
        raise LabelError(f"A template with code {code!r} already exists.")
    template = LabelTemplate.objects.create(
        code=code,
        name=name,
        category=category,
        width_mm=width_mm,
        height_mm=height_mm,
        sheet_config=sheet,
        is_system=is_system,
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    LabelTemplateVersion.objects.create(
        template=template,
        version=1,
        width_mm=width_mm,
        height_mm=height_mm,
        sheet_config=sheet,
        schema_json=layout,
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    record_audit_event(
        action="label_template_created",
        model_name="labels.LabelTemplate",
        object_id=str(template.pk),
        actor=actor,
        new_values={"code": code, "category": category, "size": f"{width_mm}x{height_mm}"},
    )
    return template


@transaction.atomic
def save_draft(
    *,
    template: LabelTemplate,
    layout: dict[str, Any],
    width_mm: Decimal | None = None,
    height_mm: Decimal | None = None,
    sheet_config: dict[str, Any] | None = None,
    actor: Any = None,
) -> LabelTemplateVersion:
    """Save the layout as the template's draft (creating the next version if none is open)."""
    template = LabelTemplate.objects.select_for_update().get(pk=template.pk)
    width = width_mm if width_mm is not None else template.width_mm
    height = height_mm if height_mm is not None else template.height_mm
    sheet = _check_size(
        width, height, sheet_config if sheet_config is not None else template.sheet_config
    )
    try:
        validate_layout(layout, width_mm=width, height_mm=height)
    except LayoutError as exc:
        raise _layout_error(exc) from exc
    user = actor if getattr(actor, "is_authenticated", False) else None
    draft = template.versions.filter(status=LabelTemplateVersion.STATUS_DRAFT).first()
    if draft is None:
        number = (template.versions.aggregate(m=Max("version"))["m"] or 0) + 1
        draft = LabelTemplateVersion.objects.create(
            template=template,
            version=number,
            width_mm=width,
            height_mm=height,
            sheet_config=sheet,
            schema_json=layout,
            created_by=user,
        )
    else:
        draft.width_mm, draft.height_mm = width, height
        draft.sheet_config, draft.schema_json = sheet, layout
        draft.save()
    template.width_mm, template.height_mm, template.sheet_config = width, height, sheet
    template.save(update_fields=["width_mm", "height_mm", "sheet_config", "updated_at"])
    record_audit_event(
        action="label_draft_saved",
        model_name="labels.LabelTemplateVersion",
        object_id=str(draft.pk),
        actor=actor,
        new_values={"template": template.code, "version": draft.version},
    )
    return draft


@transaction.atomic
def publish_template(*, template: LabelTemplate, actor: Any = None) -> LabelTemplateVersion:
    """Make the draft the live version. The previous live version is archived, never changed."""
    template = LabelTemplate.objects.select_for_update().get(pk=template.pk)
    draft = template.versions.filter(status=LabelTemplateVersion.STATUS_DRAFT).first()
    if draft is None:
        raise LabelError("There is no draft to publish. Save a draft first.")
    try:
        validate_layout(draft.schema_json, width_mm=draft.width_mm, height_mm=draft.height_mm)
    except LayoutError as exc:
        raise _layout_error(exc) from exc
    if not draft.schema_json["elements"]:
        raise LabelError("An empty layout cannot be published.")
    for old in template.versions.filter(status=LabelTemplateVersion.STATUS_PUBLISHED):
        old.status = LabelTemplateVersion.STATUS_ARCHIVED
        old.save()
    from django.utils import timezone

    draft.status = LabelTemplateVersion.STATUS_PUBLISHED
    draft.published_at = timezone.now()
    draft.published_by = actor if getattr(actor, "is_authenticated", False) else None
    draft.save()
    record_audit_event(
        action="label_template_published",
        model_name="labels.LabelTemplateVersion",
        object_id=str(draft.pk),
        actor=actor,
        new_values={"template": template.code, "version": draft.version},
    )
    return draft


def published_version(template: LabelTemplate) -> LabelTemplateVersion | None:
    return template.versions.filter(status=LabelTemplateVersion.STATUS_PUBLISHED).first()


def suggest_template_code(product_type: str) -> str | None:
    return PRODUCT_TYPE_TEMPLATES.get(product_type)


def preview(
    *,
    layout: dict[str, Any],
    width_mm: Decimal,
    height_mm: Decimal,
    sheet_config: dict[str, Any] | None = None,
    sample: dict[str, Any] | None = None,
) -> RenderResult:
    """One label with sample data, for the designer. Nothing is saved or logged."""
    sheet = _check_size(width_mm, height_mm, sheet_config)
    try:
        validate_layout(layout, width_mm=width_mm, height_mm=height_mm)
    except LayoutError as exc:
        raise _layout_error(exc) from exc
    data = {**SAMPLE_DATA, **{k: str(v) for k, v in (sample or {}).items() if k in VARIABLES}}
    return render_labels(
        layout=layout,
        width_mm=width_mm,
        height_mm=height_mm,
        sheet_config=sheet,
        items=[(data, 1)],
    )


# --------------------------------------------------------------------------- barcodes


def _next_instore_number() -> int:
    counter, _ = BarcodeCounter.objects.select_for_update().get_or_create(
        prefix=barcodes.INSTORE_PREFIX
    )
    counter.last_number += 1
    counter.save(update_fields=["last_number"])
    return counter.last_number


def primary_barcode(variant_id: int) -> str:
    code = BarcodeIdentifier.objects.filter(
        variant_id=variant_id, is_primary=True, is_active=True
    ).first()
    return code.value if code else ""


@transaction.atomic
def assign_barcode(
    *,
    variant_id: int,
    barcode_type: str = BarcodeIdentifier.TYPE_EAN13,
    value: str | None = None,
    make_primary: bool = True,
    source: str = BarcodeIdentifier.SOURCE_GENERATED,
    actor: Any = None,
) -> BarcodeIdentifier:
    """Give a variant a barcode: the given value, or the next in-store EAN-13."""
    if catalog_services.get_variant_label_data(variant_id) is None:
        raise LabelError("That product variant does not exist.")
    if value is None:
        if barcode_type != BarcodeIdentifier.TYPE_EAN13:
            raise LabelError("Only EAN-13 numbers can be generated. Give the Code 128 value.")
        value = barcodes.instore_ean13(_next_instore_number())
        source = BarcodeIdentifier.SOURCE_GENERATED
    else:
        value = value.strip()
        if barcode_type == BarcodeIdentifier.TYPE_EAN13 and not barcodes.is_valid_ean13(value):
            raise LabelError(
                "That is not a valid EAN-13: it needs 13 digits and a correct check digit."
            )
        if barcode_type == BarcodeIdentifier.TYPE_CODE128 and not barcodes.is_valid_code128(value):
            raise LabelError("Code 128 values are 1 to 40 printable ASCII characters.")
        if source == BarcodeIdentifier.SOURCE_GENERATED:
            source = BarcodeIdentifier.SOURCE_IMPORTED
    existing = BarcodeIdentifier.objects.filter(value=value).first()
    if existing is not None:
        if existing.variant_id == variant_id and existing.is_active:
            return existing  # asking again is not an error
        raise LabelError(f"The barcode {value} is already used by another product.")
    user = actor if getattr(actor, "is_authenticated", False) else None
    if make_primary:
        BarcodeIdentifier.objects.filter(
            variant_id=variant_id, is_primary=True, is_active=True
        ).update(is_primary=False)
    has_primary = BarcodeIdentifier.objects.filter(
        variant_id=variant_id, is_primary=True, is_active=True
    ).exists()
    try:
        with transaction.atomic():
            code = BarcodeIdentifier.objects.create(
                variant_id=variant_id,
                barcode_type=barcode_type,
                value=value,
                is_primary=make_primary or not has_primary,
                source=source,
                created_by=user,
            )
    except IntegrityError as exc:
        raise LabelError(f"The barcode {value} is already used by another product.") from exc
    record_audit_event(
        action="barcode_assigned",
        model_name="labels.BarcodeIdentifier",
        object_id=str(code.pk),
        actor=actor,
        new_values={"variant_id": variant_id, "value": value, "type": barcode_type},
    )
    return code


def label_variables() -> list[dict[str, str]]:
    """Every name a layout may use, with its label and the sample the designer shows.

    The one source for the Label Studio (``GET labels/variables/``); the browser keeps no copy.
    """
    return [
        {"name": name, "label": label, "sample": SAMPLE_DATA.get(name, "")}
        for name, label in VARIABLES.items()
    ]


def search_variants(query: str, limit: int = 20) -> list[dict[str, Any]]:
    """Variants to choose from on the print screens, each with its primary barcode ("" if none)."""
    rows = catalog_services.search_variants_for_labels(query, limit=limit)
    primary = dict(
        BarcodeIdentifier.objects.filter(
            variant_id__in=[r["id"] for r in rows], is_primary=True, is_active=True
        ).values_list("variant_id", "value")
    )
    return [{**r, "barcode": primary.get(r["id"], "")} for r in rows]


def lookup_barcode(value: str) -> dict[str, Any] | None:
    """Resolve a scanned value to a variant (retired codes still resolve, flagged)."""
    code = BarcodeIdentifier.objects.filter(value=value.strip()).first()
    if code is None:
        return None
    info = catalog_services.get_variant_label_data(code.variant_id)
    if info is None:
        return None
    return {**info, "barcode": code.value, "barcode_active": code.is_active}


# --------------------------------------------------------------------------- jobs


def _layout_variables(layout: dict[str, Any]) -> set[str]:
    names: set[str] = set()
    for el in layout["elements"]:
        for key in ("text", "data"):
            if isinstance(el.get(key), str):
                names.update(variables_in(el[key]))
    return names


def _clean_declarations(raw: dict[str, Any] | None, where: str) -> dict[str, str]:
    cleaned: dict[str, str] = {}
    for key, value in (raw or {}).items():
        if key not in DECLARATION_KEYS:
            raise LabelError(
                f"{where}: {key!r} cannot be set here. Allowed: {', '.join(DECLARATION_KEYS)}."
            )
        text = str(value).strip()
        if len(text) > MAX_DECLARATION_LENGTH:
            raise LabelError(f"{where}: {key} is longer than {MAX_DECLARATION_LENGTH} characters.")
        cleaned[key] = text
    return cleaned


def compliance_warnings(category: str, data: dict[str, Any]) -> list[str]:
    """Notes for the reviewer. They never block printing: see ``MRP_REVIEW_FIELDS``."""
    if category != LabelTemplate.CATEGORY_MRP:
        return []
    missing = [name for name in MRP_REVIEW_FIELDS if not data.get(name)]
    if not missing:
        return []
    return [
        f"{data.get('sku', '?')}: no value for {', '.join(missing)}. Check with your "
        "Legal Metrology adviser which declarations this product needs."
    ]


def _item_snapshot(
    *,
    variant_id: int,
    extra: dict[str, str],
    layout_names: set[str],
    category: str,
    printed_on: str,
) -> dict[str, Any]:
    info = catalog_services.get_variant_label_data(variant_id)
    if info is None:
        raise LabelError(f"Variant {variant_id} does not exist.")
    mrp, selling = info["mrp_inr"], info["selling_price_inr"]
    if mrp is not None and selling is not None and mrp < selling:
        raise LabelError(
            f"{info['sku']}: the MRP is below the selling price. Fix the catalogue first."
        )
    if category == LabelTemplate.CATEGORY_MRP and mrp is None:
        raise LabelError(f"{info['sku']}: this product has no MRP, so an MRP label cannot be made.")
    barcode = primary_barcode(variant_id)
    if "barcode" in layout_names and not barcode:
        raise LabelError(f"{info['sku']}: it has no barcode yet. Assign one first.")
    money = lambda v: "" if v is None else f"{Decimal(v):.2f}"  # noqa: E731
    data: dict[str, Any] = {
        "brand_name": info["brand_name"],
        "product_name": info["product_name"],
        "variant_name": info["variant_name"],
        "sku": info["sku"],
        "hsn_code": info["hsn_code"],
        "barcode": barcode,
        "mrp": money(mrp),
        "selling_price": money(selling),
        "printed_on": printed_on,
    }
    data.update(extra)
    return data


@transaction.atomic
def create_job(
    *,
    template_code: str,
    items: list[dict[str, Any]],
    declarations: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
    actor: Any = None,
) -> tuple[LabelJob, bool]:
    """Make a print job from the template's published layout. Returns (job, created)."""
    if idempotency_key:
        existing = LabelJob.objects.filter(idempotency_key=idempotency_key).first()
        if existing is not None:
            return existing, False
    template = LabelTemplate.objects.filter(code=template_code, is_active=True).first()
    if template is None:
        raise LabelError(f"There is no active template {template_code!r}.")
    version = published_version(template)
    if version is None:
        raise LabelError("That template has no published layout yet.")
    if not items:
        raise LabelError("Add at least one product.")
    if len(items) > MAX_ITEMS_PER_JOB:
        raise LabelError(f"A job can have at most {MAX_ITEMS_PER_JOB} products.")
    job_declarations = _clean_declarations(declarations, "declarations")
    layout_names = _layout_variables(version.schema_json)
    printed_on = date.today().isoformat()
    prepared: list[tuple[int, int, dict[str, Any]]] = []
    warnings: list[str] = []
    for index, item in enumerate(items, start=1):
        try:
            variant_id, copies = int(item["variant_id"]), int(item.get("copies", 1))
        except (KeyError, TypeError, ValueError) as exc:
            raise LabelError(f"Item {index}: variant_id and copies must be whole numbers.") from exc
        if not 1 <= copies <= 5000:
            raise LabelError(f"Item {index}: copies must be from 1 to 5000.")
        extra = {**job_declarations, **_clean_declarations(item.get("extra"), f"Item {index}")}
        data = _item_snapshot(
            variant_id=variant_id,
            extra=extra,
            layout_names=layout_names,
            category=template.category,
            printed_on=printed_on,
        )
        warnings.extend(compliance_warnings(template.category, data))
        prepared.append((variant_id, copies, data))
    if sum(copies for _, copies, _ in prepared) > MAX_LABELS_PER_JOB:
        raise LabelError(f"A job can print at most {MAX_LABELS_PER_JOB} labels.")
    # Draw one copy of each item now, so a barcode that cannot be printed is found here and
    # not at the printer.
    dry = render_labels(
        layout=version.schema_json,
        width_mm=version.width_mm,
        height_mm=version.height_mm,
        sheet_config=version.sheet_config,
        items=[(data, 1) for _, _, data in prepared],
    )
    warnings.extend(dry.warnings)
    user = actor if getattr(actor, "is_authenticated", False) else None
    try:
        with transaction.atomic():
            job = LabelJob.objects.create(
                template_version=version,
                idempotency_key=idempotency_key or None,
                declarations=job_declarations,
                warnings=list(dict.fromkeys(warnings)),
                created_by=user,
            )
    except IntegrityError:
        existing = LabelJob.objects.filter(idempotency_key=idempotency_key).first()
        if existing is not None:
            return existing, False
        raise
    LabelJobItem.objects.bulk_create(
        [LabelJobItem(job=job, variant_id=v, copies=c, data_snapshot=d) for v, c, d in prepared]
    )
    record_audit_event(
        action="label_job_created",
        model_name="labels.LabelJob",
        object_id=str(job.pk),
        actor=actor,
        new_values={
            "job": job.job_number,
            "template": template.code,
            "version": version.version,
            "labels": sum(c for _, c, _ in prepared),
        },
    )
    return job, True


OUTPUTS = ("pdf", "zpl")


@dataclass(frozen=True)
class PrintOutput:
    """What leaves the system when a job is printed: a PDF or a ZPL script."""

    content: bytes
    output: str
    label_count: int
    warnings: list[str] = field(default_factory=list)

    @property
    def content_type(self) -> str:
        return "application/pdf" if self.output == "pdf" else "text/plain; charset=us-ascii"

    @property
    def extension(self) -> str:
        return self.output


def _render_job(job: LabelJob, output: str, dpi: int) -> PrintOutput:
    if output not in OUTPUTS:
        raise LabelError("Output must be pdf or zpl.")
    if dpi not in SUPPORTED_DPI:
        raise LabelError(f"dpi must be one of {', '.join(map(str, SUPPORTED_DPI))}.")
    version = job.template_version
    items = [(i.data_snapshot, i.copies) for i in job.items.all()]
    if output == "zpl":
        zpl = render_zpl(
            layout=version.schema_json,
            width_mm=version.width_mm,
            height_mm=version.height_mm,
            sheet_config=version.sheet_config,
            items=items,
            dpi=dpi,
        )
        return PrintOutput(
            zpl.zpl.encode("ascii", errors="replace"), "zpl", zpl.label_count, zpl.warnings
        )
    pdf = render_labels(
        layout=version.schema_json,
        width_mm=version.width_mm,
        height_mm=version.height_mm,
        sheet_config=version.sheet_config,
        items=items,
    )
    return PrintOutput(pdf.pdf, "pdf", pdf.label_count, pdf.warnings)


@transaction.atomic
def print_job(
    *, job: LabelJob, actor: Any = None, output: str = "pdf", dpi: int = 203
) -> PrintOutput:
    """First print of a job. Later prints are reprints and need a reason."""
    job = LabelJob.objects.select_for_update().get(pk=job.pk)
    if job.events.exists():
        raise AlreadyPrintedError(
            "This job was already printed. Use a reprint and give the reason."
        )
    result = _render_job(job, output, dpi)
    LabelPrintEvent.objects.create(
        job=job,
        action=LabelPrintEvent.ACTION_RENDERED,
        copies_total=result.label_count,
        output=output,
        performed_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    job.status = LabelJob.STATUS_RENDERED
    job.save(update_fields=["status"])
    record_audit_event(
        action="label_job_printed",
        model_name="labels.LabelJob",
        object_id=str(job.pk),
        actor=actor,
        new_values={"job": job.job_number, "labels": result.label_count, "output": output},
    )
    return result


@transaction.atomic
def reprint_job(
    *, job: LabelJob, reason: str, actor: Any = None, output: str = "pdf", dpi: int = 203
) -> PrintOutput:
    """Print the same job again, exactly as first made. A reason is required (BR-013)."""
    reason = (reason or "").strip()
    if len(reason) < 5:
        raise LabelError("Give the reason for the reprint (at least 5 characters).")
    if len(reason) > 255:
        raise LabelError("The reason is too long (255 characters at most).")
    job = LabelJob.objects.select_for_update().get(pk=job.pk)
    if not job.events.exists():
        raise LabelError("This job has not been printed yet. Print it first.")
    result = _render_job(job, output, dpi)
    LabelPrintEvent.objects.create(
        job=job,
        action=LabelPrintEvent.ACTION_REPRINTED,
        copies_total=result.label_count,
        output=output,
        reason=reason,
        performed_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    record_audit_event(
        action="label_job_reprinted",
        model_name="labels.LabelJob",
        object_id=str(job.pk),
        actor=actor,
        new_values={"job": job.job_number, "reason": reason, "output": output},
    )
    return result


# --------------------------------------------------------------------------- for other apps


def job_facts(job_id: int) -> dict[str, Any] | None:
    """What the print queue needs to know about a job, or None if it does not exist."""
    job = LabelJob.objects.select_related("template_version").filter(pk=job_id).first()
    if job is None:
        return None
    version = job.template_version
    return {
        "id": job.pk,
        "job_number": job.job_number,
        "printed": job.events.exists(),
        "width_mm": version.width_mm,
        "height_mm": version.height_mm,
        "is_sheet": bool(version.sheet_config),
    }


def job_summaries(job_ids: list[int]) -> dict[int, dict[str, Any]]:
    """Number, template code and label count of each job, for the print queue (one query)."""
    jobs = (
        LabelJob.objects.filter(pk__in=job_ids)
        .select_related("template_version__template")
        .annotate(labels=Sum("items__copies"))
    )
    return {
        job.pk: {
            "job_number": job.job_number,
            "template": job.template_version.template.code,
            "labels": int(job.labels or 0),
        }
        for job in jobs
    }


def print_job_by_id(
    *, job_id: int, actor: Any = None, output: str = "pdf", dpi: int = 203, reason: str = ""
) -> PrintOutput:
    """First print, or a reprint when the job was printed before (which needs ``reason``)."""
    job = LabelJob.objects.filter(pk=job_id).first()
    if job is None:
        raise LabelError("That label job does not exist.")
    if job.events.exists():
        return reprint_job(job=job, reason=reason, actor=actor, output=output, dpi=dpi)
    return print_job(job=job, actor=actor, output=output, dpi=dpi)

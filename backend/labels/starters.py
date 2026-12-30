"""The eight starter templates (docs/abms): sizes are presets, not legal dimensions."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from labels.models import LabelTemplate
from labels.schema import SCHEMA_VERSION


def _t(
    i: str, x: float, y: float, w: float, h: float, text: str, size: float = 7, **kw: Any
) -> dict:
    return {
        "id": i,
        "type": "text",
        "x": x,
        "y": y,
        "w": w,
        "h": h,
        "text": text,
        "font_size": size,
        **kw,
    }


def _bc(i: str, x: float, y: float, w: float, h: float, sym: str = "code128") -> dict:
    return {
        "id": i,
        "type": "barcode",
        "x": x,
        "y": y,
        "w": w,
        "h": h,
        "data": "{{barcode}}",
        "symbology": sym,
    }


def _layout(*elements: dict) -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "elements": list(elements)}


STARTERS: list[dict[str, Any]] = [
    {
        "code": "barcode-40x25",
        "name": "Small barcode",
        "category": "barcode",
        "w": 40,
        "h": 25,
        "layout": _layout(
            _t("name", 1.5, 1, 37, 4, "{{product_name}}", 6),
            _bc("bc", 1.5, 6, 37, 14, "ean13"),
            _t("sku", 1.5, 20.5, 37, 3.5, "{{sku}}", 6, align="center"),
        ),
    },
    {
        "code": "mrp-50x30",
        "name": "Standard MRP",
        "category": "mrp",
        "w": 50,
        "h": 30,
        "layout": _layout(
            _t("name", 2, 1.5, 46, 6, "{{product_name}}", 8, bold=True),
            _t("var", 2, 7.5, 46, 4, "{{variant_name}}", 6),
            _t("mrp", 2, 12, 46, 6, "MRP \u20b9 {{mrp}} (incl. of all taxes)", 8, bold=True),
            _bc("bc", 2, 18.5, 30, 9, "ean13"),
            _t("sku", 33, 20, 15, 4, "{{sku}}", 5, align="right"),
        ),
    },
    {
        "code": "product-70x40",
        "name": "Premium product",
        "category": "product",
        "w": 70,
        "h": 40,
        "layout": _layout(
            _t("brand", 3, 2, 64, 5, "{{brand_name}}", 9, bold=True),
            _t("name", 3, 8, 64, 6, "{{product_name}}", 10),
            _t("var", 3, 14.5, 64, 4.5, "{{variant_name}}", 7),
            _t("mrp", 3, 20, 40, 6, "MRP \u20b9 {{mrp}}", 10, bold=True),
            _bc("bc", 3, 27, 40, 10, "ean13"),
            {"id": "qr", "type": "qr", "x": 50, "y": 22, "w": 16, "h": 16, "data": "{{website}}"},
        ),
    },
    {
        "code": "filament-100x50",
        "name": "Filament label",
        "category": "product",
        "w": 100,
        "h": 50,
        "layout": _layout(
            _t("brand", 4, 3, 60, 6, "{{brand_name}}", 11, bold=True),
            _t("name", 4, 10, 92, 7, "{{product_name}}", 12),
            _t("var", 4, 18, 92, 5, "{{variant_name}}", 9),
            _t("mrp", 4, 25, 45, 7, "MRP \u20b9 {{mrp}}", 12, bold=True),
            _t("batch", 4, 33, 45, 4, "Batch {{batch_number}}  {{month_year}}", 7),
            _bc("bc", 52, 25, 44, 15, "ean13"),
            _t("coo", 4, 41, 92, 4, "Made in {{country_of_origin}}  {{customer_care}}", 6),
        ),
    },
    {
        # Every detail of Rule 6 of the Legal Metrology (Packaged Commodities) Rules. All of it in
        # capitals of 2.5 mm or more (10 pt): Rule 7 asks that for a box side of 100 to 500 cm2.
        "code": "legal-100x150",
        "name": "Package label with all legal details",
        "category": "mrp",
        "w": 100,
        "h": 150,
        "layout": _layout(
            _t("brand", 4, 4, 92, 7, "{{brand_name}}", 14, bold=True),
            _t("name", 4, 12, 92, 11, "{{product_name}}", 12, bold=True, wrap=True),
            _t("var", 4, 23.5, 92, 5, "{{variant_name}}", 10.5),
            _t("qty", 4, 33, 92, 7, "NET QUANTITY: {{net_quantity}}", 14, bold=True),
            _t("mrp", 4, 45, 92, 7, "MRP \u20b9 {{mrp}} (INCL. OF ALL TAXES)", 12, bold=True),
            _t("unit", 4, 52.5, 92, 5, "UNIT SALE PRICE: {{unit_sale_price}}", 10.5),
            _t("date", 4, 58.5, 92, 5, "MFD.: {{month_year}}   BATCH: {{batch_number}}", 10.5),
            _t("coo", 4, 64.5, 92, 5, "COUNTRY OF ORIGIN: {{country_of_origin}}", 10.5),
            _t("made", 4, 71, 92, 5, "MANUFACTURED BY:", 10.5, bold=True),
            _t("maker", 4, 76, 92, 17, "{{manufacturer_name}}", 10.5, wrap=True),
            _t("packed", 4, 94, 92, 5, "PACKED AND SOLD BY:", 10.5, bold=True),
            _t("packer", 4, 99, 92, 17, "{{packer_name}}", 10.5, wrap=True),
            _t("care", 4, 117, 92, 5, "CONSUMER COMPLAINTS:", 10.5, bold=True),
            _t("contact", 4, 122, 92, 11, "{{customer_care}}", 10.5, wrap=True),
            _bc("bc", 4, 134, 50, 13, "ean13"),
            _t("sku", 57, 138, 39, 5, "{{sku}}", 10.5),
        ),
    },
    {
        "code": "electronics-100x75",
        "name": "Electronics label",
        "category": "product",
        "w": 100,
        "h": 75,
        "layout": _layout(
            _t("brand", 5, 4, 90, 7, "{{brand_name}}", 13, bold=True),
            _t("name", 5, 12, 90, 8, "{{product_name}}", 12),
            _t("var", 5, 21, 90, 5, "{{variant_name}}", 9),
            _t("mrp", 5, 28, 60, 8, "MRP \u20b9 {{mrp}} (incl. of all taxes)", 11, bold=True),
            _t("sn", 5, 38, 90, 5, "S/N {{serial_number}}", 9),
            _bc("bc", 5, 45, 55, 18, "code128"),
            {"id": "qr", "type": "qr", "x": 68, "y": 45, "w": 25, "h": 25, "data": "{{website}}"},
            _t("legal", 5, 65, 60, 6, "{{manufacturer_name}} | {{customer_care}}", 6, wrap=True),
        ),
    },
    {
        "code": "shipping-100x150",
        "name": "Shipping label",
        "category": "shipping",
        "w": 100,
        "h": 150,
        "layout": _layout(
            _t("from", 5, 5, 90, 8, "{{brand_name}}", 12, bold=True),
            {"id": "l1", "type": "line", "x": 5, "y": 15, "w": 90, "h": 0},
            _t("ref", 5, 18, 90, 8, "Ref {{sku}}", 11),
            _bc("bc", 10, 30, 80, 30, "code128"),
        ),
    },
    {
        "code": "warranty-50x25",
        "name": "Warranty label",
        "category": "warranty",
        "w": 50,
        "h": 25,
        "layout": _layout(
            _t("title", 2, 1.5, 46, 4, "WARRANTY {{warranty_period}}", 7, bold=True),
            _t("sn", 2, 6, 46, 4, "S/N {{serial_number}}", 7),
            _bc("bc", 2, 11, 46, 11, "code128"),
        ),
    },
]


def ensure_starter_templates(actor: Any = None) -> list[str]:
    """Create the missing starter templates, published. Existing ones are left alone."""
    from labels import services

    created: list[str] = []
    for spec in STARTERS:
        if LabelTemplate.objects.filter(code=spec["code"]).exists():
            continue
        template = services.create_template(
            code=spec["code"],
            name=spec["name"],
            category=spec["category"],
            width_mm=Decimal(spec["w"]),
            height_mm=Decimal(spec["h"]),
            layout=spec["layout"],
            is_system=True,
            actor=actor,
        )
        services.publish_template(template=template, actor=actor)
        created.append(spec["code"])
    return created

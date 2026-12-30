"""Label layout schema: what a template may contain.

A layout is plain data. Text is filled by replacing ``{{name}}`` with a value from a fixed list
(``VARIABLES``); nothing is evaluated. Unknown element types, unknown variables, boxes outside the
label and absurd sizes are refused when the layout is saved, not when it is printed.

Coordinates are millimetres from the top-left corner of the label, as in the designer.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

SCHEMA_VERSION = 1
MAX_ELEMENTS = 60
MAX_TEXT_LENGTH = 400

# The data dictionary. Only these names can appear between {{ }}.
VARIABLES: dict[str, str] = {
    "brand_name": "Brand",
    "product_name": "Product name",
    "variant_name": "Variant",
    "sku": "SKU",
    "hsn_code": "HSN code",
    "barcode": "Barcode value",
    "mrp": "Maximum retail price (inclusive of all taxes)",
    "selling_price": "Selling price",
    "unit_sale_price": "Unit sale price (per kg or per piece)",
    "net_quantity": "Net quantity",
    "manufacturer_name": "Manufacturer",
    "packer_name": "Packer",
    "importer_name": "Importer",
    "country_of_origin": "Country of origin",
    "month_year": "Month and year of manufacture or packing",
    "batch_number": "Batch number",
    "manufacture_date": "Manufacture date",
    "expiry_date": "Expiry date",
    "customer_care": "Customer care",
    "website": "Website",
    "serial_number": "Serial number",
    "warranty_period": "Warranty period",
    "printed_on": "Date printed",
}

ELEMENT_TYPES = ("text", "barcode", "qr", "line", "rect")
SYMBOLOGIES = ("ean13", "code128")
ALIGNS = ("left", "center", "right")
ROTATIONS = (0, 90, 180, 270)
_VARIABLE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
_TOLERANCE = Decimal("0.01")


class LayoutError(ValueError):
    """The layout breaks a rule. ``errors`` lists every problem, so the designer can show them."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


def variables_in(text: str) -> list[str]:
    return _VARIABLE.findall(text)


def _number(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, int | float | str | Decimal):
        return None
    try:
        return Decimal(str(value))
    except ArithmeticError:
        return None


def _check_template_text(where: str, text: Any, errors: list[str]) -> None:
    if not isinstance(text, str):
        errors.append(f"{where}: text must be a string.")
        return
    if len(text) > MAX_TEXT_LENGTH:
        errors.append(f"{where}: text is longer than {MAX_TEXT_LENGTH} characters.")
    for name in variables_in(text):
        if name not in VARIABLES:
            errors.append(f"{where}: unknown variable {{{{{name}}}}}.")


def _check_box(where: str, el: dict[str, Any], width: Decimal, height: Decimal, errors: list[str]):
    values: dict[str, Decimal] = {}
    for key in ("x", "y", "w", "h"):
        number = _number(el.get(key))
        if number is None:
            errors.append(f"{where}: {key} must be a number (millimetres).")
            return
        values[key] = number
    if values["x"] < 0 or values["y"] < 0:
        errors.append(f"{where}: x and y cannot be negative.")
    # A line is allowed to have zero height (horizontal) or zero width (vertical), not both.
    if values["w"] < 0 or values["h"] < 0 or (values["w"] == 0 and values["h"] == 0):
        errors.append(f"{where}: w and h must be positive (a line may have one of them 0).")
    if el.get("type") != "line" and (values["w"] == 0 or values["h"] == 0):
        errors.append(f"{where}: w and h must be greater than 0.")
    if values["x"] + values["w"] > width + _TOLERANCE:
        errors.append(f"{where}: goes past the right edge of the {width} mm label.")
    if values["y"] + values["h"] > height + _TOLERANCE:
        errors.append(f"{where}: goes past the bottom edge of the {height} mm label.")


def validate_layout(schema: Any, *, width_mm: Decimal, height_mm: Decimal) -> dict[str, Any]:
    """Return the layout if it is valid, else raise ``LayoutError`` listing every problem."""
    errors: list[str] = []
    if not isinstance(schema, dict):
        raise LayoutError(["The layout must be an object."])
    if schema.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION}.")
    elements = schema.get("elements")
    if not isinstance(elements, list):
        raise LayoutError([*errors, "elements must be a list."])
    if len(elements) > MAX_ELEMENTS:
        errors.append(f"A label can have at most {MAX_ELEMENTS} elements.")
    seen: set[str] = set()
    for index, el in enumerate(elements[:MAX_ELEMENTS], start=1):
        where = f"Element {index}"
        if not isinstance(el, dict):
            errors.append(f"{where}: must be an object.")
            continue
        el_id = el.get("id")
        if not isinstance(el_id, str) or not _ID.match(el_id):
            errors.append(f"{where}: id must be 1 to 40 letters, digits, - or _.")
        elif el_id in seen:
            errors.append(f"{where}: id {el_id!r} is used twice.")
        else:
            seen.add(el_id)
        kind = el.get("type")
        if kind not in ELEMENT_TYPES:
            errors.append(f"{where}: type must be one of {', '.join(ELEMENT_TYPES)}.")
            continue
        _check_box(where, el, width_mm, height_mm, errors)
        if el.get("rotation", 0) not in ROTATIONS:
            errors.append(f"{where}: rotation must be 0, 90, 180 or 270.")
        if kind == "text":
            _check_template_text(where, el.get("text", ""), errors)
            size = _number(el.get("font_size", 8))
            if size is None or not Decimal("3") <= size <= Decimal("72"):
                errors.append(f"{where}: font_size must be between 3 and 72 points.")
            if el.get("align", "left") not in ALIGNS:
                errors.append(f"{where}: align must be left, center or right.")
        elif kind in ("barcode", "qr"):
            _check_template_text(where, el.get("data", ""), errors)
            if not el.get("data"):
                errors.append(f"{where}: data is required, for example {{{{barcode}}}}.")
            if kind == "barcode" and el.get("symbology", "code128") not in SYMBOLOGIES:
                errors.append(f"{where}: symbology must be ean13 or code128.")
    if errors:
        raise LayoutError(errors)
    return schema


def empty_layout() -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "elements": []}


SHEET_KEYS = {
    "page_width_mm",
    "page_height_mm",
    "cols",
    "rows",
    "margin_left_mm",
    "margin_top_mm",
    "gap_x_mm",
    "gap_y_mm",
}


def validate_sheet_config(sheet: Any, *, width_mm: Decimal, height_mm: Decimal) -> dict[str, Any]:
    """An empty sheet means one label per page (a roll). Otherwise the grid must fit the page."""
    if sheet in (None, {}):
        return {}
    if not isinstance(sheet, dict):
        raise LayoutError(["sheet_config must be an object."])
    errors = [f"Unknown sheet setting {k!r}." for k in sheet if k not in SHEET_KEYS]
    values: dict[str, Decimal] = {}
    for key in ("cols", "rows"):
        number = _number(sheet.get(key))
        if number is None or number != number.to_integral_value() or not 1 <= number <= 50:
            errors.append(f"{key} is required and must be a whole number from 1 to 50.")
        else:
            values[key] = number
    for key, default in (
        ("page_width_mm", 210),
        ("page_height_mm", 297),
        ("margin_left_mm", 0),
        ("margin_top_mm", 0),
        ("gap_x_mm", 0),
        ("gap_y_mm", 0),
    ):
        number = _number(sheet.get(key, default))
        if number is None or number < 0:
            errors.append(f"{key} must be a number of millimetres, 0 or more.")
        else:
            values[key] = number
    if not errors:
        need_w = (
            values["margin_left_mm"]
            + values["cols"] * width_mm
            + (values["cols"] - 1) * values["gap_x_mm"]
        )
        need_h = (
            values["margin_top_mm"]
            + values["rows"] * height_mm
            + (values["rows"] - 1) * values["gap_y_mm"]
        )
        if need_w > values["page_width_mm"] + _TOLERANCE:
            errors.append(
                f"The columns need {need_w} mm but the page is {values['page_width_mm']} mm wide."
            )
        if need_h > values["page_height_mm"] + _TOLERANCE:
            errors.append(
                f"The rows need {need_h} mm but the page is {values['page_height_mm']} mm high."
            )
    if errors:
        raise LayoutError(errors)
    return sheet

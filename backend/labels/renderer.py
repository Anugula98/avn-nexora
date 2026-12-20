"""Draw labels with ReportLab from a validated layout and a data snapshot.

One renderer serves the preview, the print PDF and a reprint, so they cannot disagree. Printing is
deterministic: the same layout version and the same snapshot always give the same label.

Rules that protect the person scanning the label:

* a barcode whose value is empty or fails its check digit is *not drawn*, and a warning says so
  (ReportLab itself would draw an EAN-13 with a wrong check digit without complaint);
* a bar width under 0.19 mm warns, because a 203 dpi printer cannot print it reliably;
* text that does not fit is shrunk down to 4 pt, then reported.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

from django.conf import settings
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import createBarcodeDrawing
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from labels.barcodes import is_valid_code128, is_valid_ean13

MAX_LABELS_PER_JOB = 5000
MIN_FONT_PT = 4.0
MIN_BAR_WIDTH_MM = 0.19
_VARIABLE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_FONT_DIRS = (
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/dejavu",
    "/usr/local/share/fonts",
)
RUPEE = "\u20b9"


@dataclass
class RenderResult:
    pdf: bytes
    label_count: int
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _Fonts:
    regular: str
    bold: str
    has_rupee: bool


@lru_cache(maxsize=1)
def _fonts() -> _Fonts:
    """DejaVu Sans when found (it has the rupee sign), else Helvetica with ``Rs.`` instead."""
    configured = getattr(settings, "LABEL_FONT_DIR", "")
    for directory in ([configured] if configured else []) + list(_FONT_DIRS):
        regular, bold = Path(directory) / "DejaVuSans.ttf", Path(directory) / "DejaVuSans-Bold.ttf"
        if regular.is_file() and bold.is_file():
            pdfmetrics.registerFont(TTFont("LabelSans", str(regular)))
            pdfmetrics.registerFont(TTFont("LabelSans-Bold", str(bold)))
            return _Fonts("LabelSans", "LabelSans-Bold", True)
    return _Fonts("Helvetica", "Helvetica-Bold", False)


def fill(text: str, data: dict[str, Any]) -> str:
    """Replace ``{{name}}`` with the value; a missing value becomes empty. Nothing is evaluated."""
    return _VARIABLE.sub(lambda m: str(data.get(m.group(1), "") or ""), text)


def _printable(text: str, fonts: _Fonts) -> str:
    if fonts.has_rupee:
        return text
    return text.replace(RUPEE, "Rs.").encode("cp1252", errors="replace").decode("cp1252")


def _draw_text(
    c: canvas.Canvas,
    el: dict[str, Any],
    data: dict[str, Any],
    w: float,
    h: float,
    warnings: list[str],
    fonts: _Fonts,
) -> None:
    text = _printable(fill(str(el.get("text", "")), data), fonts).strip()
    if not text:
        return
    face = fonts.bold if el.get("bold") else fonts.regular
    size = float(el.get("font_size", 8))
    wrap = bool(el.get("wrap", False))
    align = el.get("align", "left")

    def lines_at(pt: float) -> list[str]:
        return simpleSplit(text, face, pt, w) if wrap else [text]

    lines = lines_at(size)
    while size > MIN_FONT_PT and (
        size * 1.15 * len(lines) > h
        or max(pdfmetrics.stringWidth(x, face, size) for x in lines) > w
    ):
        size -= 0.5
        lines = lines_at(size)
    too_wide = max(pdfmetrics.stringWidth(x, face, size) for x in lines) > w + 0.01
    if too_wide or size * 1.15 * len(lines) > h + 0.01:
        warnings.append(f"Text in {el['id']} does not fit its box even at {MIN_FONT_PT:g} pt.")
    c.setFont(face, size)
    line_height = size * 1.15
    y = h - size  # first baseline, measured up from the bottom of the box
    for line in lines:
        width = pdfmetrics.stringWidth(line, face, size)
        x = {"left": 0.0, "center": (w - width) / 2, "right": w - width}[align]
        c.drawString(x, y, line)
        y -= line_height


def _draw_barcode(
    c: canvas.Canvas,
    el: dict[str, Any],
    data: dict[str, Any],
    w: float,
    h: float,
    warnings: list[str],
) -> None:
    value = fill(str(el.get("data", "")), data).strip()
    symbology = el.get("symbology", "code128")
    if not value:
        warnings.append(f"Barcode {el['id']} has no value, so it was not printed.")
        return
    if symbology == "ean13" and not is_valid_ean13(value):
        warnings.append(
            f"Barcode {el['id']}: {value!r} is not a valid EAN-13, so it was not printed."
        )
        return
    if symbology == "code128" and not is_valid_code128(value):
        warnings.append(f"Barcode {el['id']}: {value!r} cannot be printed as Code 128.")
        return
    if symbology == "ean13":
        drawing = createBarcodeDrawing("EAN13", value=value, humanReadable=True)
        bar_width = 0.33 * mm  # the EAN-13 module at 100 % magnification
    else:
        bar_width = 0.254 * mm
        drawing = createBarcodeDrawing(
            "Code128",
            value=value,
            barWidth=bar_width,
            lquiet=10 * bar_width,
            rquiet=10 * bar_width,
            barHeight=max(h - 9, 6),
            humanReadable=True,
        )
    scale_x = w / drawing.width
    scale_y = min(1.0, h / drawing.height)
    if bar_width * scale_x / mm < MIN_BAR_WIDTH_MM:
        warnings.append(
            f"Barcode {el['id']} bars are {bar_width * scale_x / mm:.2f} mm wide, under "
            f"{MIN_BAR_WIDTH_MM} mm: it may not scan. Widen the box or shorten the value."
        )
    c.saveState()
    c.translate(0, h - drawing.height * scale_y)
    c.scale(scale_x, scale_y)
    renderPDF.draw(drawing, c, 0, 0)
    c.restoreState()


def _draw_qr(
    c: canvas.Canvas,
    el: dict[str, Any],
    data: dict[str, Any],
    w: float,
    h: float,
    warnings: list[str],
) -> None:
    value = fill(str(el.get("data", "")), data).strip()
    if not value:
        warnings.append(f"QR code {el['id']} has no value, so it was not printed.")
        return
    side = min(w, h)
    drawing = createBarcodeDrawing("QR", value=value, width=side, height=side, barBorder=3)
    c.saveState()
    c.translate((w - side) / 2, (h - side) / 2)
    renderPDF.draw(drawing, c, 0, 0)
    c.restoreState()


def _draw_label(
    c: canvas.Canvas,
    layout: dict[str, Any],
    data: dict[str, Any],
    origin_x: float,
    origin_y: float,
    warnings: list[str],
    fonts: _Fonts,
) -> None:
    """Draw one label whose top-left corner is at (origin_x, origin_y), measured from the page
    bottom-left in points."""
    for el in layout["elements"]:
        x, y = float(el["x"]) * mm, float(el["y"]) * mm
        w, h = float(el["w"]) * mm, float(el["h"]) * mm
        rotation = int(el.get("rotation", 0))
        c.saveState()
        # Designer coordinates run down from the top; PDF coordinates run up from the bottom.
        bottom_left_x = origin_x + x
        bottom_left_y = origin_y - y - h
        if rotation:
            c.translate(bottom_left_x + w / 2, bottom_left_y + h / 2)
            c.rotate(rotation)
            c.translate(-w / 2, -h / 2)
        else:
            c.translate(bottom_left_x, bottom_left_y)
        kind = el["type"]
        if kind == "text":
            _draw_text(c, el, data, w, h, warnings, fonts)
        elif kind == "barcode":
            _draw_barcode(c, el, data, w, h, warnings)
        elif kind == "qr":
            _draw_qr(c, el, data, w, h, warnings)
        elif kind == "line":
            c.setLineWidth(0.25 * mm)
            if h <= w:
                c.line(0, h / 2, w, h / 2)
            else:
                c.line(w / 2, 0, w / 2, h)
        elif kind == "rect":
            c.setLineWidth(0.25 * mm)
            c.rect(0, 0, w, h, stroke=1, fill=0)
        c.restoreState()


def render_labels(
    *,
    layout: dict[str, Any],
    width_mm: Decimal,
    height_mm: Decimal,
    sheet_config: dict[str, Any] | None,
    items: list[tuple[dict[str, Any], int]],
) -> RenderResult:
    """Render every copy of every item. ``items`` is (data, copies) in print order."""
    total = sum(copies for _, copies in items)
    if total < 1:
        raise ValueError("There is nothing to print.")
    if total > MAX_LABELS_PER_JOB:
        raise ValueError(f"A job can print at most {MAX_LABELS_PER_JOB} labels.")
    fonts = _fonts()
    warnings: list[str] = []
    label_w, label_h = float(width_mm) * mm, float(height_mm) * mm
    buffer = io.BytesIO()
    sheet = sheet_config or {}
    if sheet:
        page_w = float(sheet.get("page_width_mm", 210)) * mm
        page_h = float(sheet.get("page_height_mm", 297)) * mm
        cols, rows = int(sheet["cols"]), int(sheet["rows"])
        margin_x = float(sheet.get("margin_left_mm", 0)) * mm
        margin_y = float(sheet.get("margin_top_mm", 0)) * mm
        gap_x = float(sheet.get("gap_x_mm", 0)) * mm
        gap_y = float(sheet.get("gap_y_mm", 0)) * mm
    else:
        page_w, page_h, cols, rows = label_w, label_h, 1, 1
        margin_x = margin_y = gap_x = gap_y = 0.0
    c = canvas.Canvas(buffer, pagesize=(page_w, page_h), pageCompression=1, invariant=1)
    c.setTitle("AVN Nexora labels")
    position = 0
    for data, copies in items:
        for _ in range(copies):
            slot = position % (cols * rows)
            if position and slot == 0:
                c.showPage()
            col, row = slot % cols, slot // cols
            origin_x = margin_x + col * (label_w + gap_x)
            origin_y = page_h - margin_y - row * (label_h + gap_y)
            _draw_label(c, layout, data, origin_x, origin_y, warnings, fonts)
            position += 1
    c.showPage()
    c.save()
    unique = list(dict.fromkeys(warnings))
    return RenderResult(pdf=buffer.getvalue(), label_count=total, warnings=unique)

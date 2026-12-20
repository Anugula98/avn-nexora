"""ZPL II output for thermal label printers (Zebra and compatibles).

Same layout and same data snapshot as the PDF renderer, so a thermal label and a PDF label of one
job say the same thing. There is no printer in the test setup, so this module is checked against
the ZPL commands themselves (see ``tests/test_zpl.py``) and must be proven on real hardware before
it is certified (docs/abms/print_agent_threat_model.md, "Hardware certification").

Limits, each reported as a warning and never silently dropped:

* rotated elements are skipped (rotation on printers differs by model; not verified yet);
* text size is estimated, not measured: ZPL has no text-measuring command;
* sheets (A4 grids) are for PDF only: a thermal job prints one label per ``^XA..^XZ``;
* the rupee sign is not in a printer's built-in font, so it is printed as ``Rs.``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from labels.barcodes import is_valid_code128, is_valid_ean13
from labels.renderer import MAX_LABELS_PER_JOB, MIN_BAR_WIDTH_MM, fill

SUPPORTED_DPI = (203, 300, 600)
MIN_FONT_PT = 4.0
_AVG_CHAR_WIDTH = 0.58  # average width of font 0 as a fraction of its height (estimate)
_QR_BYTES_M = (14, 26, 42, 62, 84, 106, 122, 152, 180, 213)  # capacity per version, level M
_SAFE = re.compile(r"[A-Za-z0-9 .,:;/()+\-*#@%&=?!'\"<>|\[\]{}$]")
_ALIGN = {"left": "L", "center": "C", "right": "R"}


@dataclass
class ZplResult:
    zpl: str
    label_count: int
    warnings: list[str] = field(default_factory=list)


def _dots(mm: float, dpi: int) -> int:
    return max(0, round(mm * dpi / 25.4))


def _ascii(text: str) -> str:
    """Printable ASCII only; the rupee sign becomes ``Rs.``."""
    return text.replace("\u20b9", "Rs.").encode("ascii", errors="replace").decode("ascii")


def _escape(text: str) -> str:
    """Escape for ``^FH_``: any character ZPL treats as a command becomes ``_HH``."""
    return "".join(c if _SAFE.fullmatch(c) else f"_{ord(c):02X}" for c in _ascii(text))


def _text(
    el: dict[str, Any],
    data: dict[str, Any],
    x: int,
    y: int,
    w: int,
    h: int,
    dpi: int,
    warnings: list[str],
) -> str:
    text = fill(str(el.get("text", "")), data).strip()
    if not text:
        return ""
    size = float(el.get("font_size", 8))
    wrap = bool(el.get("wrap", False))
    plain = _ascii(text)
    height = max(round(size * dpi / 72), 8)
    if not wrap:
        floor = round(MIN_FONT_PT * dpi / 72)
        while height > floor and len(plain) * height * _AVG_CHAR_WIDTH > w:
            height -= 1
        if len(plain) * height * _AVG_CHAR_WIDTH > w * 1.02 or height * 1.15 > h * 1.02:
            warnings.append(f"Text in {el['id']} may not fit its box on the thermal label.")
        lines = 1
    else:
        lines = max(1, int(h // (height * 1.15)))
    align = _ALIGN[el.get("align", "left")]
    return f"^FO{x},{y}^A0N,{height}^FB{w},{lines},0,{align}^FH_^FD{_escape(text)}^FS"


def _barcode(
    el: dict[str, Any],
    data: dict[str, Any],
    x: int,
    y: int,
    w: int,
    h: int,
    dpi: int,
    warnings: list[str],
) -> str:
    value = fill(str(el.get("data", "")), data).strip()
    symbology = el.get("symbology", "code128")
    if not value:
        warnings.append(f"Barcode {el['id']} has no value, so it was not printed.")
        return ""
    if symbology == "ean13":
        if not is_valid_ean13(value):
            warnings.append(
                f"Barcode {el['id']}: {value!r} is not a valid EAN-13, so it was not printed."
            )
            return ""
        lead, total = 9, 9 + 95 + 7  # modules: left digit space + bars + right space
    else:
        if not is_valid_code128(value):
            warnings.append(f"Barcode {el['id']}: {value!r} cannot be printed as Code 128.")
            return ""
        lead, total = 10, 11 * len(value) + 35 + 20  # start+data+check+stop, 10-module quiet zones
    module = max(1, min(10, w // total))
    if module * 25.4 / dpi < MIN_BAR_WIDTH_MM:
        warnings.append(
            f"Barcode {el['id']} bars are {module * 25.4 / dpi:.2f} mm wide, under "
            f"{MIN_BAR_WIDTH_MM} mm: it may not scan. Widen the box, shorten the value "
            "or use 300 dpi."
        )
    if total * module > w * 1.02:
        warnings.append(f"Barcode {el['id']} is wider than its box and may be cut off.")
    bar_height = max(h - round(0.12 * h) - 6, 10)
    start = x + lead * module
    if symbology == "ean13":
        return f"^FO{start},{y}^BY{module}^BEN,{bar_height},Y,N^FD{value[:12]}^FS"
    return f"^FO{start},{y}^BY{module}^BCN,{bar_height},Y,N,N^FH_^FD{_escape(value)}^FS"


def _qr(
    el: dict[str, Any], data: dict[str, Any], x: int, y: int, w: int, h: int, warnings: list[str]
) -> str:
    value = fill(str(el.get("data", "")), data).strip()
    if not value:
        warnings.append(f"QR code {el['id']} has no value, so it was not printed.")
        return ""
    size = len(_ascii(value).encode())  # capacity is counted on the unescaped text
    version = next((i for i, cap in enumerate(_QR_BYTES_M, start=1) if size <= cap), None)
    if version is None:
        warnings.append(f"QR code {el['id']} holds too much text for thermal output.")
        return ""
    modules = 17 + 4 * version + 8  # plus a 4-module margin each side
    side = min(w, h)
    magnification = max(1, min(10, side // modules))
    if magnification * 25.4 / 203 < 0.25:  # under ~2 dots at 203 dpi is unreliable
        warnings.append(f"QR code {el['id']} is small for its content and may not scan.")
    offset = 4 * magnification
    return f"^FO{x + offset},{y + offset}^BQN,2,{magnification}^FH_^FDMA,{_escape(value)}^FS"


def render_zpl(
    *,
    layout: dict[str, Any],
    width_mm: Decimal,
    height_mm: Decimal,
    sheet_config: dict[str, Any] | None,
    items: list[tuple[dict[str, Any], int]],
    dpi: int = 203,
) -> ZplResult:
    """One ``^XA..^XZ`` block per item, repeated with ``^PQ`` for its copies."""
    if dpi not in SUPPORTED_DPI:
        raise ValueError(f"dpi must be one of {', '.join(map(str, SUPPORTED_DPI))}.")
    total = sum(copies for _, copies in items)
    if total < 1:
        raise ValueError("There is nothing to print.")
    if total > MAX_LABELS_PER_JOB:
        raise ValueError(f"A job can print at most {MAX_LABELS_PER_JOB} labels.")
    warnings: list[str] = []
    if sheet_config:
        warnings.append(
            "This template is laid out for an A4 sheet; thermal output prints one label each."
        )
    page_w, page_h = _dots(float(width_mm), dpi), _dots(float(height_mm), dpi)
    thickness = max(1, _dots(0.25, dpi))
    blocks: list[str] = []
    for data, copies in items:
        fields: list[str] = []
        for el in layout["elements"]:
            if int(el.get("rotation", 0)):
                warnings.append(
                    f"{el['id']} is rotated and was skipped: "
                    "rotation is not supported on thermal output yet."
                )
                continue
            x, y = _dots(float(el["x"]), dpi), _dots(float(el["y"]), dpi)
            w, h = _dots(float(el["w"]), dpi), _dots(float(el["h"]), dpi)
            kind = el["type"]
            if kind == "text":
                out = _text(el, data, x, y, w, h, dpi, warnings)
            elif kind == "barcode":
                out = _barcode(el, data, x, y, w, h, dpi, warnings)
            elif kind == "qr":
                out = _qr(el, data, x, y, w, h, warnings)
            elif kind == "line":
                horizontal = h <= w
                out = (
                    f"^FO{x},{y}^GB{w},{thickness},{thickness}^FS"
                    if horizontal
                    else f"^FO{x},{y}^GB{thickness},{h},{thickness}^FS"
                )
            else:  # rect
                out = f"^FO{x},{y}^GB{max(w, 1)},{max(h, 1)},{thickness}^FS"
            if out:
                fields.append(out)
        blocks.append(
            "\n".join(
                [
                    "^XA",
                    f"^PW{page_w}",
                    f"^LL{page_h}",
                    "^LH0,0",
                    *fields,
                    f"^PQ{copies},0,1,N",
                    "^XZ",
                ]
            )
        )
    return ZplResult(
        zpl="\n".join(blocks) + "\n", label_count=total, warnings=list(dict.fromkeys(warnings))
    )


# ---- the command allow-list, shared by the server and (re-implemented in) the print agent ----

ALLOWED_COMMANDS = frozenset(
    {"XA", "XZ", "PW", "LL", "LH", "FO", "FB", "FH", "FD", "FS", "BY", "BE", "BC", "BQ", "GB", "PQ"}
)
MAX_ZPL_BYTES = 4_000_000
_COMMAND_MARK = re.compile(r"([\^~])([A-Za-z0-9@]{0,2})")


def find_disallowed(zpl: str) -> list[str]:
    """Commands in a ZPL script that this system never generates. An empty list means safe.

    ``~`` commands are always refused (they store data on the printer, reset it or change its
    settings). ``^A`` (font) carries its font letter, so it is matched on its first character.
    Field data cannot hide a command: ``render_zpl`` escapes ``^`` and ``~`` there
    (as ``_5E`` and ``_7E``).
    """
    if len(zpl.encode("ascii", errors="replace")) > MAX_ZPL_BYTES:
        return ["script is too large"]
    if any(ord(c) > 126 or (ord(c) < 32 and c not in "\r\n") for c in zpl):
        return ["non-printable characters"]
    bad: list[str] = []
    for mark, name in _COMMAND_MARK.findall(zpl):
        if mark == "~":
            bad.append(f"~{name}")
        elif name[:1] != "A" and name not in ALLOWED_COMMANDS:
            bad.append(f"^{name}")
    return list(dict.fromkeys(bad))

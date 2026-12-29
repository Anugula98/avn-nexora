from __future__ import annotations

import textwrap
from decimal import Decimal

LINE_WIDTH = 95  # characters of 10 point Helvetica that fit between the margins
LINES_PER_PAGE = 52

_ONES = (
    "Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen "
    "Fifteen Sixteen Seventeen Eighteen Nineteen"
).split()
_TENS = "Twenty Thirty Forty Fifty Sixty Seventy Eighty Ninety".split()


def _words(number: int) -> str:
    """A whole number in words, counted the Indian way: crore, lakh, thousand, hundred."""
    if number < 20:
        return _ONES[number]
    if number < 100:
        tens = _TENS[number // 10 - 2]
        return f"{tens} {_ONES[number % 10]}" if number % 10 else tens
    for size, name in ((10**7, "Crore"), (10**5, "Lakh"), (1000, "Thousand"), (100, "Hundred")):
        if number >= size:
            rest = f" {_words(number % size)}" if number % size else ""
            return f"{_words(number // size)} {name}{rest}"
    raise AssertionError(number)


def amount_to_inr_words(amount: Decimal) -> str:
    """An amount in words, such as "Rupees One Thousand Two Hundred and Fifty Paise Only"."""
    rupees, paise = divmod(int((amount * 100).to_integral_value()), 100)
    return f"Rupees {_words(rupees)}{f' and {_words(paise)} Paise' if paise else ''} Only"


def _escape_pdf_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _page_stream(lines: list[str]) -> bytes:
    stream = ["BT", "/F1 10 Tf", "40 770 Td", "14 TL"]
    for idx, line in enumerate(lines):
        stream.append(f"{'T* ' if idx else ''}({_escape_pdf_text(line)}) Tj")
    stream.append("ET")
    return "\n".join(stream).encode("cp1252", errors="replace")


def render_simple_pdf(lines: list[str]) -> bytes:
    """Render a minimal valid PDF 1.4 document from text lines. Long lines wrap; pages are added."""
    wrapped = [part for line in lines for part in (textwrap.wrap(line, LINE_WIDTH) or [""])]
    pages = [wrapped[i : i + LINES_PER_PAGE] for i in range(0, len(wrapped), LINES_PER_PAGE)]
    pages = pages or [[]]

    # Objects 1 to 3: catalogue, page tree, font. Then each page, followed by its text.
    kids = " ".join(f"{4 + 2 * n} 0 R" for n in range(len(pages)))
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        f"2 0 obj << /Type /Pages /Kids [{kids}] /Count {len(pages)} >> endobj\n".encode("ascii"),
        b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        b"/Encoding /WinAnsiEncoding >> endobj\n",
    ]
    for n, page in enumerate(pages):
        number, stream = 4 + 2 * n, _page_stream(page)
        objects.append(
            f"{number} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {number + 1} 0 R >> endobj\n".encode(
                "ascii"
            )
        )
        objects.append(
            f"{number + 1} 0 obj << /Length {len(stream)} >> stream\n".encode("ascii")
            + stream
            + b"\nendstream endobj\n"
        )

    pdf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    trailer = (
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    )
    pdf.extend(trailer.encode("ascii"))
    return bytes(pdf)

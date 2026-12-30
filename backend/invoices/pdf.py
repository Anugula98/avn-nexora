"""The look of invoices and credit notes: one page design, drawn with ReportLab.

What a document says is decided in invoices/services.py. The same document always gives the same
bytes, so a lost file can be made again unchanged. The built-in Helvetica has no rupee sign: amounts
stand under a heading with "INR".
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from reportlab.lib.colors import HexColor, linearlyInterpolatedColor
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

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


WIDTH, HEIGHT = 595.0, 842.0  # A4 in points
LEFT, RIGHT = 48.0, WIDTH - 48.0
BOTTOM = 84.0  # the footer is below this
REGULAR, BOLD = "Helvetica", "Helvetica-Bold"

INK = HexColor("#10202b")
SOFT = HexColor("#465a67")
NAVY = HexColor("#0b1f3a")
ON_NAVY = HexColor("#c4d3e4")
WHITE = HexColor("#ffffff")
LINE = HexColor("#c9d6dd")
STRIPE = HexColor("#eef3f6")
HIGHLIGHT = HexColor("#d6ecf4")
CYAN, VIOLET = HexColor("#12d8fb"), HexColor("#6a5bff")


@dataclass(frozen=True)
class Column:
    heading: str
    width: float
    right: bool = False


@dataclass(frozen=True)
class Document:
    title: str
    number: str
    facts: Sequence[tuple[str, str]]
    seller_name: str
    seller_lines: Sequence[str]
    parties: Sequence[tuple[str, Sequence[str]]]
    columns: Sequence[Column]
    #: One text per column. The second line of a text is small print below it.
    rows: Sequence[Sequence[str]]
    totals: Sequence[tuple[str, str]]
    total: tuple[str, str]
    notes: Sequence[tuple[str, str]] = field(default_factory=tuple)
    #: The legal seller, below the company name and in the same size.
    seller_owner: str = ""
    thanks: str = ""
    contact: str = ""
    #: A PNG, and the words below it.
    signature: bytes | None = None
    signed_by: str = ""


def _printable(text: str) -> str:
    """Characters that Helvetica lacks become a question mark, not an empty box."""
    return text.encode("cp1252", errors="replace").decode("cp1252")


def _wrap(text: str, font: str, size: float, width: float) -> list[str]:
    """Lines that fit; a word that is too long for a line, such as an address, is cut."""
    lines: list[str] = []
    for line in simpleSplit(_printable(text), font, size, width) or [""]:
        while len(line) > 1 and stringWidth(line, font, size) > width:
            cut = len(line) - 1
            while cut > 1 and stringWidth(line[:cut], font, size) > width:
                cut -= 1
            lines.append(line[:cut])
            line = line[cut:]
        lines.append(line)
    return lines


class _Painter:
    def __init__(self, document: Document, pages: int) -> None:
        self.document = document
        self.pages = pages
        self.page = 1
        self.y = HEIGHT
        self.buffer = io.BytesIO()
        self.canvas = Canvas(
            self.buffer, pagesize=(WIDTH, HEIGHT), pdfVersion=(1, 4), pageCompression=1, invariant=1
        )
        self.canvas.setTitle(_printable(f"{document.title} {document.number}"))
        self.canvas.setAuthor(_printable(document.seller_name))

    def text(
        self,
        x: float,
        y: float,
        value: str,
        *,
        size: float = 9,
        font: str = REGULAR,
        color: HexColor = INK,
        right: bool = False,
    ) -> None:
        self.canvas.setFont(font, size)
        self.canvas.setFillColor(color)
        draw = self.canvas.drawRightString if right else self.canvas.drawString
        draw(x, y, _printable(value))

    def paragraph(
        self,
        x: float,
        y: float,
        value: str,
        width: float,
        *,
        size: float = 9,
        font: str = REGULAR,
        color: HexColor = INK,
    ) -> float:
        """Draw wrapped text; returns the height of the next line."""
        for line in _wrap(value, font, size, width):
            self.text(x, y, line, size=size, font=font, color=color)
            y -= size * 1.4
        return y

    def box(self, x: float, y: float, width: float, height: float, color: HexColor) -> None:
        self.canvas.setFillColor(color)
        self.canvas.rect(x, y, width, height, stroke=0, fill=1)

    def rule(self, y: float, x1: float = LEFT, x2: float = RIGHT) -> None:
        self.canvas.setStrokeColor(LINE)
        self.canvas.setLineWidth(0.8)
        self.canvas.line(x1, y, x2, y)

    def mark(self, x: float, top: float, scale: float) -> None:
        """The shop's mark, the same shape as in the header of the shop (Brand.tsx)."""
        c = self.canvas
        c.saveState()
        c.translate(x, top)
        c.scale(scale, -scale)
        path = c.beginPath()
        path.moveTo(15, 1.5)
        path.lineTo(21, 1.5)
        path.curveTo(21.8, 1.5, 22.5, 2, 22.8, 2.7)
        path.lineTo(35, 32)
        path.lineTo(28.5, 32)
        path.lineTo(18, 26.5)
        path.lineTo(7.5, 32)
        path.lineTo(1, 32)
        path.lineTo(13.2, 2.7)
        path.curveTo(13.5, 2, 14.2, 1.5, 15, 1.5)
        path.close()
        path.moveTo(18, 9)
        path.lineTo(12.4, 23.2)
        path.lineTo(18, 20.4)
        path.lineTo(23.6, 23.2)
        path.close()
        c.clipPath(path, stroke=0, fill=0, fillMode=0)
        c.linearGradient(0, 0, 36, 34, (CYAN, VIOLET))
        c.restoreState()

    def curves(self, bottom: float) -> None:
        """Lines like the layers of a print, behind the title."""
        c = self.canvas
        c.saveState()
        area = c.beginPath()
        area.rect(0, bottom, WIDTH, HEIGHT - bottom)
        c.clipPath(area, stroke=0, fill=0)
        c.setLineWidth(1.6)
        for n in range(13):
            bright = linearlyInterpolatedColor(CYAN, VIOLET, 0, 12, n)
            # Dark enough to read the white text on it.
            c.setStrokeColor(linearlyInterpolatedColor(NAVY, bright, 0, 100, 26))
            shift = n * 15.0
            c.bezier(
                250 + shift, bottom - 8,
                390 + shift, bottom + 6,
                400 + shift, HEIGHT - 34,
                660 + shift, HEIGHT + 30 - shift * 0.4,
            )  # fmt: skip
        c.restoreState()

    def first_header(self) -> None:
        doc = self.document
        seller = [part for line in doc.seller_lines for part in _wrap(line, REGULAR, 8.5, 285)]
        below = 22 if doc.seller_owner else 0
        height = max(102 + below + 12 * len(seller) + 12, 92 + 16 * len(doc.facts) + 12)
        bottom = HEIGHT - height
        self.box(0, bottom, WIDTH, height, NAVY)
        self.curves(bottom)
        self.mark(LEFT, HEIGHT - 32, 1.0)
        name = doc.seller_name
        size = 17.0
        while size > 9 and any(
            stringWidth(_printable(text), BOLD, size) > 245 for text in (name, doc.seller_owner)
        ):
            size -= 0.5
        self.text(LEFT + 46, HEIGHT - 55, name, size=size, font=BOLD, color=WHITE)
        self.text(
            LEFT + 46, HEIGHT - 55 - below, doc.seller_owner, size=size, font=BOLD, color=WHITE
        )
        y = HEIGHT - 96 - below
        for line in seller:
            self.text(LEFT, y, line, size=8.5, color=ON_NAVY)
            y -= 12
        self.text(RIGHT, HEIGHT - 52, doc.title, size=23, font=BOLD, color=WHITE, right=True)
        self.text(RIGHT, HEIGHT - 69, doc.number, size=10.5, color=WHITE, right=True)
        y = HEIGHT - 96
        for label, value in doc.facts:
            self.text(RIGHT - 128, y, label, size=8.5, font=BOLD, color=WHITE, right=True)
            self.text(RIGHT, y, value, size=8.5, color=WHITE, right=True)
            y -= 16
        self.y = bottom - 30

    def next_header(self) -> None:
        self.box(0, HEIGHT - 44, WIDTH, 44, NAVY)
        self.mark(LEFT, HEIGHT - 12, 0.6)
        self.text(LEFT + 30, HEIGHT - 27, self.document.seller_name, font=BOLD, color=WHITE)
        title = f"{self.document.title} {self.document.number}"
        self.text(RIGHT, HEIGHT - 27, title, font=BOLD, color=WHITE, right=True)
        self.y = HEIGHT - 72

    def footer(self) -> None:
        self.rule(60)
        self.text(LEFT, 45, self.document.thanks, size=8.5, font=BOLD)
        self.text(RIGHT, 45, self.document.contact, size=8.5, color=SOFT, right=True)
        if self.pages > 1:
            page = f"Page {self.page} of {self.pages}"
            self.text(RIGHT, 31, page, size=8, color=SOFT, right=True)

    def need(self, height: float) -> bool:
        """Start a new page when this much does not fit any more."""
        if self.y - height >= BOTTOM:
            return False
        self.footer()
        self.canvas.showPage()
        self.page += 1
        self.next_header()
        return True

    def parties(self) -> None:
        count = len(self.document.parties)
        width = (RIGHT - LEFT - 24 * (count - 1)) / count
        lowest = self.y
        for n, (heading, lines) in enumerate(self.document.parties):
            x = LEFT + n * (width + 24)
            self.text(x, self.y, heading, size=10, font=BOLD)
            self.rule(self.y - 7, x, x + width)
            y = self.y - 23
            for number, line in enumerate(lines):
                y = self.paragraph(x, y, line, width, size=9.5, font=REGULAR if number else BOLD)
            lowest = min(lowest, y)
        self.y = lowest - 14

    def table_head(self) -> None:
        self.box(LEFT, self.y - 22, RIGHT - LEFT, 22, NAVY)
        x = LEFT
        for column in self.document.columns:
            at = x + column.width - 8 if column.right else x + 8
            heading = column.heading
            self.text(at, self.y - 14.5, heading, font=BOLD, color=WHITE, right=column.right)
            x += column.width
        self.y -= 22

    def table(self) -> None:
        columns = self.document.columns
        self.need(70)
        self.table_head()
        for number, row in enumerate(self.document.rows):
            cells = []
            for column, value in zip(columns, row, strict=True):
                main, _, small = value.partition("\n")
                lines = [(part, 9.0, INK) for part in _wrap(main, REGULAR, 9, column.width - 16)]
                if small:
                    lines += [(t, 7.5, SOFT) for t in _wrap(small, REGULAR, 7.5, column.width - 16)]
                cells.append(lines)
            height = max(len(lines) for lines in cells) * 12 + 11
            if self.need(height):
                self.table_head()
            if number % 2 == 0:
                self.box(LEFT, self.y - height, RIGHT - LEFT, height, STRIPE)
            x = LEFT
            for column, lines in zip(columns, cells, strict=True):
                at, y = (x + column.width - 8 if column.right else x + 8), self.y - 15
                for part, size, color in lines:
                    self.text(at, y, part, size=size, color=color, right=column.right)
                    y -= 12
                x += column.width
            self.y -= height
        self.rule(self.y)

    def totals(self) -> None:
        self.need(18 * len(self.document.totals) + 54)
        self.y -= 18
        for label, value in self.document.totals:
            self.text(RIGHT - 118, self.y, label, size=9.5, color=SOFT, right=True)
            self.text(RIGHT - 8, self.y, value, size=9.5, right=True)
            self.y -= 18
        self.y -= 8
        label, value = self.document.total
        self.box(RIGHT - 240, self.y - 14, 240, 28, HIGHLIGHT)
        self.text(RIGHT - 118, self.y - 4, label, size=10.5, font=BOLD, right=True)
        self.text(RIGHT - 8, self.y - 4, value, size=13, font=BOLD, right=True)
        self.y -= 44

    def signature(self, picture: bytes) -> None:
        """At the right of the notes."""
        image = ImageReader(io.BytesIO(picture))
        width, height = image.getSize()
        scale = min(150 / width, 52 / height)
        width, height = width * scale, height * scale
        middle, line = RIGHT - 90, self.y - 56
        self.canvas.drawImage(image, middle - width / 2, line + 4, width, height)
        self.rule(line, RIGHT - 180, RIGHT)
        self.canvas.setFont(BOLD, 9)
        self.canvas.setFillColor(INK)
        name = _wrap(f"For {self.document.signed_by}", BOLD, 9, 180)[0]
        self.canvas.drawCentredString(middle, line - 13, name)
        self.canvas.setFont(REGULAR, 8.5)
        self.canvas.setFillColor(SOFT)
        self.canvas.drawCentredString(middle, line - 25, "Authorised signatory")

    def notes(self) -> None:
        width = RIGHT - LEFT
        if self.document.signature:
            self.need(100)
            self.signature(self.document.signature)
            width -= 210
        for heading, value in self.document.notes:
            lines = _wrap(value, REGULAR, 9, width)
            self.need(30 + 12.6 * min(len(lines), 4))
            self.text(LEFT, self.y, heading, size=9.5, font=BOLD)
            self.y -= 14
            for line in lines:
                self.need(12.6)
                self.text(LEFT, self.y, line, color=SOFT)
                self.y -= 12.6
            self.y -= 9

    def paint(self) -> bytes:
        self.first_header()
        self.parties()
        self.table()
        self.totals()
        self.notes()
        self.footer()
        self.canvas.save()
        return self.buffer.getvalue()


def render_document(document: Document) -> bytes:
    """The document as a PDF of as many pages as it needs."""
    draft = _Painter(document, pages=1)
    pdf = draft.paint()
    if draft.page == 1:
        return pdf
    return _Painter(document, pages=draft.page).paint()

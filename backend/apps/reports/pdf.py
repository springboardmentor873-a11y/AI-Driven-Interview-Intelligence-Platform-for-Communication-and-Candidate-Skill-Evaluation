"""A small toolkit on top of ReportLab for SmartHire's PDF reports (Milestone 4, Day 5).

Everything is drawn from data the server already has; nothing is fetched from the internet. Reports are made for
paper as well as screen: dark text on white, colours that still read in black and white (the number is always
printed next to a bar), and a page number on every page.

Text safety
  * Names, titles and questions come from users, so every piece of text goes through `text()`: characters the bundled
    font cannot draw (for example Devanagari or Telugu letters) become "?" instead of broken boxes, and `<`, `>`
    and `&` are escaped so nothing typed by a user can be read as PDF markup.
  * The DejaVu Sans fonts are bundled in `fonts/` (with their licence) because the server image has no system fonts.
"""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import BaseDocTemplate, Frame, HRFlowable, KeepTogether, PageTemplate, Paragraph, Spacer, Table, TableStyle

FONTS = Path(__file__).parent / "fonts"
REGULAR, BOLD = "DejaVuSans", "DejaVuSans-Bold"

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 18 * mm
WIDTH = PAGE_WIDTH - 2 * MARGIN   # the usable width of a page

BRAND = colors.HexColor("#6d28d9")
INK = colors.HexColor("#1f2430")
MUTED = colors.HexColor("#6b7280")
LINE = colors.HexColor("#e5e7eb")
TRACK = colors.HexColor("#e5e7eb")
PANEL = colors.HexColor("#f7f5fd")
GOOD = colors.HexColor("#047857")
WARN = colors.HexColor("#b45309")
BAD = colors.HexColor("#b91c1c")

# The same lines the app uses: under 60 is weak, under 75 is worth watching
WEAK_BELOW, WATCH_BELOW = 60, 75


@lru_cache(maxsize=1)
def _setup():
    pdfmetrics.registerFont(TTFont(REGULAR, str(FONTS / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont(BOLD, str(FONTS / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFontFamily(REGULAR, normal=REGULAR, bold=BOLD, italic=REGULAR, boldItalic=BOLD)
    return frozenset(pdfmetrics.getFont(REGULAR).face.charToGlyph)


def safe(value):
    """Text with every character the font cannot draw replaced by "?" (and control characters removed)."""
    glyphs = _setup()
    out = []
    for ch in str(value if value is not None else ""):
        if ch in "\n\t" or ord(ch) in glyphs:
            out.append(ch)
        elif ord(ch) >= 32:
            out.append("?")
    return "".join(out)


def text(value):
    """Text ready to go into a Paragraph: drawable, and with markup characters escaped."""
    return escape(safe(value)).replace("\n", "<br/>")


def tone(score):
    """The colour for a 0-100 score."""
    if score is None:
        return MUTED
    return BAD if score < WEAK_BELOW else WARN if score < WATCH_BELOW else GOOD


def _style(name, **kw):
    base = dict(fontName=REGULAR, fontSize=9.5, leading=13.5, textColor=INK)
    return ParagraphStyle(name, **{**base, **kw})


STYLES = {
    "body": _style("body"),
    "small": _style("small", fontSize=8, leading=11, textColor=MUTED),
    "title": _style("title", fontName=BOLD, fontSize=22, leading=26, textColor=BRAND),
    "subtitle": _style("subtitle", fontSize=11, leading=15, textColor=MUTED),
    "h2": _style("h2", fontName=BOLD, fontSize=12.5, leading=16, spaceBefore=14, spaceAfter=2),
    "cell": _style("cell", fontSize=8.5, leading=11.5),
    "cellb": _style("cellb", fontName=BOLD, fontSize=8.5, leading=11.5),
    "head": _style("head", fontName=BOLD, fontSize=8, leading=10, textColor=MUTED),
    "label": _style("label", fontSize=8, leading=10, textColor=MUTED),
    "bullet": _style("bullet", leftIndent=10, bulletIndent=0, spaceAfter=2),
}


def P(value, style="body", **overrides):
    """A paragraph of plain text (never markup) in one of the named styles."""
    base = STYLES[style]
    return Paragraph(text(value), ParagraphStyle(style + "_x", parent=base, **overrides) if overrides else base)


def markup(html, style="body", **overrides):
    """A paragraph of markup written by us (`<b>`, `<font color=...>`). Put any user text in it through `text()` first."""
    base = STYLES[style]
    return Paragraph(html, ParagraphStyle(style + "_m", parent=base, **overrides) if overrides else base)


def heading(title):
    """A section title and rule, as a list. Both stay on the same page as the first thing after them."""
    title_flowable = P(title, "h2")
    rule = HRFlowable(width="100%", thickness=0.6, color=LINE, spaceBefore=1, spaceAfter=6)
    title_flowable.keepWithNext = rule.keepWithNext = True
    return [title_flowable, rule]


def together(flowables):
    """Keep these on one page when they fit (a long list still continues onto the next page)."""
    return KeepTogether(flowables)


def spacer(height=4):
    return Spacer(1, height * mm)


# --- number formats -----------------------------------------------------------

def score_text(value):
    """72.5 -> "72.5", 80.0 -> "80", None -> a dash."""
    return "—" if value is None else str(round(float(value), 1)).removesuffix(".0")


def when(value, with_time=False):
    """A datetime (or ISO text) as "28 Nov 2026" or "28 Nov 2026, 14:05", in the server's time zone."""
    if not value:
        return "—"
    if isinstance(value, str):
        from django.utils.dateparse import parse_datetime

        value = parse_datetime(value)
    local = timezone.localtime(value)
    return local.strftime("%d %b %Y, %H:%M" if with_time else "%d %b %Y").lstrip("0")


def duration_text(seconds):
    if seconds is None:
        return "—"
    minutes = round(seconds / 60)
    if seconds < 60:
        return f"{round(seconds)} sec"
    return f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60} min"


# --- building blocks ----------------------------------------------------------

def bar(value, width=58 * mm, height=3.4 * mm):
    """A bar for a 0-100 score. The number is always printed next to it, so it also reads in black and white."""
    drawing = Drawing(width, height)
    drawing.add(Rect(0, 0, width, height, rx=height / 2, ry=height / 2, fillColor=TRACK, strokeColor=None))
    if value:
        drawing.add(Rect(0, 0, max(width * min(value, 100) / 100, height), height, rx=height / 2, ry=height / 2, fillColor=tone(value), strokeColor=None))
    return drawing


def tiles(items):
    """A row of number tiles. Each item is (label, value text, note, colour) and may end with a font size for the value."""
    count = len(items)
    cells = []
    for label, value, note, color, *size in items:
        size = size[0] if size else 19
        cells.append([
            P(label, "label"),
            Paragraph(text(value), _style("tv", fontName=BOLD, fontSize=size, leading=size + 4, textColor=color or INK)),
            P(note or " ", "small"),
        ])
    table = Table([[Table([[c] for c in cell], colWidths=[WIDTH / count - 6 * mm]) for cell in cells]], colWidths=[WIDTH / count] * count)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PANEL), ("BOX", (0, 0), (-1, -1), 0.6, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return table


def score_rows(rows):
    """Rows of (label, score, note) as label | bar | number | note."""
    data = [[
        P(label, "cellb"), bar(score), Paragraph(text(score_text(score)), _style("n", fontName=BOLD, fontSize=10, leading=12, textColor=tone(score))), P(note or "", "small"),
    ] for label, score, note in rows]
    table = Table(data, colWidths=[40 * mm, 60 * mm, 14 * mm, WIDTH - 114 * mm])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LINEBELOW", (0, 0), (-1, -2), 0.4, LINE), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return table


def key_values(rows, label_width=38 * mm):
    """Two columns of label and value. Rows with an empty value are left out."""
    rows = [(label, value) for label, value in rows if value not in (None, "")]
    table = Table([[P(label, "label"), P(value, "cell")] for label, value in rows], colWidths=[label_width, WIDTH - label_width])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return table


def grid(headers, rows, widths, aligns=None):
    """A table with a header row that repeats on every page. Cells are plain text, or a flowable such as a bar."""
    aligns = aligns or ["LEFT"] * len(headers)
    data = [[P(h, "head", alignment={"LEFT": 0, "RIGHT": 2, "CENTER": 1}[a]) for h, a in zip(headers, aligns)]]
    for row in rows:
        data.append([cell if not isinstance(cell, (str, int, float, type(None))) else P("—" if cell is None else cell, "cell", alignment={"LEFT": 0, "RIGHT": 2, "CENTER": 1}[a]) for cell, a in zip(row, aligns)])
    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, LINE), ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    return table


def bullets(items, empty=None):
    items = [item for item in items if item]
    if not items:
        return [P(empty, "small")] if empty else []
    return [Paragraph(text(item), STYLES["bullet"], bulletText="•") for item in items]


def line_chart(labels, series, width=WIDTH, height=62 * mm):
    """Lines over time on a 0-100 scale. `series` are {"name", "color", "values"}; a None value leaves a gap."""
    drawing = Drawing(width, height)
    left, right, top, bottom = 26, width - 10, height - 18, 18
    n = len(labels)
    y = lambda v: bottom + (top - bottom) * max(0, min(100, v)) / 100  # noqa: E731
    x = lambda i: left + ((right - left) * i / (n - 1) if n > 1 else (right - left) / 2)  # noqa: E731

    for value in (0, 25, 50, 75, 100):
        drawing.add(Line(left, y(value), right, y(value), strokeColor=LINE, strokeWidth=0.5))
        drawing.add(String(left - 6, y(value) - 2.5, str(value), fontName=REGULAR, fontSize=7, fillColor=MUTED, textAnchor="end"))
    for value in (WEAK_BELOW, WATCH_BELOW):
        drawing.add(Line(left, y(value), right, y(value), strokeColor=colors.HexColor("#d97706"), strokeWidth=0.6, strokeDashArray=[3, 3]))

    for item in series:
        segment = []
        segments = []
        for i, value in enumerate(item["values"]):
            if value is None:
                if segment:
                    segments.append(segment)
                segment = []
            else:
                segment.append((x(i), y(value)))
        if segment:
            segments.append(segment)
        for points in segments:
            if len(points) > 1:
                drawing.add(PolyLine([c for p in points for c in p], strokeColor=item["color"], strokeWidth=1.8 if item.get("bold") else 1.1, strokeLineJoin=1))
            for px, py in points:
                drawing.add(Circle(px, py, 2.1 if item.get("bold") else 1.6, fillColor=item["color"], strokeColor=colors.white, strokeWidth=0.6))

    for index in sorted({0, (n - 1) // 2, n - 1}):
        drawing.add(String(x(index), 6, safe(labels[index]), fontName=REGULAR, fontSize=7, fillColor=MUTED, textAnchor="middle"))
    cursor = left
    for item in series:
        drawing.add(Rect(cursor, height - 9, 6, 6, fillColor=item["color"], strokeColor=None))
        drawing.add(String(cursor + 9, height - 8, safe(item["name"]), fontName=REGULAR, fontSize=7.5, fillColor=INK))
        cursor += 18 + 4.4 * len(item["name"])
    drawing.add(String(right, height - 8, "dashed lines: 60 and 75", fontName=REGULAR, fontSize=6.5, fillColor=MUTED, textAnchor="end"))
    return drawing


# --- the document -------------------------------------------------------------

class _NumberedCanvas(canvas.Canvas):
    """Draws "Page X of Y" and the footer note on every page (the total is only known at the end)."""

    footer = ""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self.setFont(REGULAR, 7.5)
            self.setFillColor(MUTED)
            self.drawString(MARGIN, 11 * mm, safe(self.footer))
            self.drawRightString(PAGE_WIDTH - MARGIN, 11 * mm, f"Page {self._pageNumber} of {total}")
            super().showPage()
        super().save()


def build_pdf(story, *, title, subject, footer):
    """Lay out the story on A4 pages and return the PDF as bytes."""
    _setup()
    buffer = BytesIO()
    document = BaseDocTemplate(
        buffer, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=22 * mm, bottomMargin=19 * mm,
        title=safe(title), author="SmartHire", subject=safe(subject), creator="SmartHire",
    )

    def header(page, doc):
        page.saveState()
        page.setFont(BOLD, 10)
        page.setFillColor(BRAND)
        page.drawString(MARGIN, PAGE_HEIGHT - 12 * mm, "SmartHire")
        page.setFont(REGULAR, 8.5)
        page.setFillColor(MUTED)
        page.drawRightString(PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 12 * mm, safe(title))
        page.setStrokeColor(LINE)
        page.line(MARGIN, PAGE_HEIGHT - 14.5 * mm, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 14.5 * mm)
        page.restoreState()

    frame = Frame(MARGIN, 19 * mm, WIDTH, PAGE_HEIGHT - 41 * mm, id="body", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    document.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=header)])
    document.build(story, canvasmaker=type("Canvas", (_NumberedCanvas,), {"footer": footer}))
    return buffer.getvalue()


def colored(value, color, size=8.5, bold=True):
    """A small paragraph in a colour, for a score inside a table."""
    return Paragraph(text(value), _style("c", fontName=BOLD if bold else REGULAR, fontSize=size, leading=size + 3, textColor=color, alignment=2))

"""PDF back end: single flowing column, real text, standard fonts, no tables, no images, no hidden content.

Design choices come from the lab's findings (docs/RESULTS.md): one column keeps reading order linear, headings use
wording parsers recognise, and compatibility characters (ligatures, non-breaking hyphens) are never emitted.
Output is byte-deterministic for a given Document.
"""
from __future__ import annotations

from dataclasses import dataclass
from xml.sax.saxutils import escape

import pymupdf
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer

from phoenix.generator.render import _fonts, dejavu_available

from .model import Document
from .styles import STYLES, Style


class UnsupportedCharacters(ValueError):
    pass


def _needs_unicode_font(doc: Document) -> list[str]:
    bad = sorted({ch for s in doc.strings() for ch in s if not _cp1252(ch)})
    return bad


def _cp1252(ch: str) -> bool:
    try:
        ch.encode("cp1252")
        return True
    except UnicodeEncodeError:
        return False


def _styles(regular: str, bold: str, italic: str, base: float, style: Style) -> dict[str, ParagraphStyle]:
    k = style.spacing
    align = TA_CENTER if style.centered_header else TA_LEFT
    common = dict(fontName=regular, fontSize=base, leading=base * (1.12 + 0.16 * k), alignment=TA_LEFT,
                  textColor=colors.black)
    hdr = {**common, "alignment": align}
    return {
        "name": ParagraphStyle("name", **{**hdr, "fontName": bold, "fontSize": base + style.name_extra,
                                          "leading": base + style.name_extra + 3}),
        "headline": ParagraphStyle("headline", **{**hdr, "fontSize": base + 1.5, "leading": base + 4}),
        "contact": ParagraphStyle("contact", **{**hdr, "fontSize": base - 0.5}),
        "heading": ParagraphStyle("heading", **{**common, "fontName": bold, "fontSize": base + 1.5,
                                                "spaceBefore": 7 * k, "spaceAfter": 1, "keepWithNext": 1}),
        "group": ParagraphStyle("group", **{**common, "fontName": italic, "spaceBefore": 3 * k, "keepWithNext": 1}),
        "title": ParagraphStyle("title", **{**common, "fontName": bold, "spaceBefore": 3 * k, "keepWithNext": 1}),
        "dates": ParagraphStyle("dates", **{**common, "fontSize": base - 0.5, "keepWithNext": 1}),
        "meta": ParagraphStyle("meta", **{**common, "fontSize": base - 0.5, "keepWithNext": 1}),
        "body": ParagraphStyle("body", **common),
        "bullet": ParagraphStyle("bullet", **{**common, "leftIndent": 11, "bulletIndent": 2, "bulletFontName": regular}),
    }


_FACES = {"helvetica": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique"),
          "times": ("Times-Roman", "Times-Bold", "Times-Italic")}


def render_pdf(doc: Document, path: str, page: str = "letter", font_size: float | None = None,
               style: Style | str = "classic") -> str:
    style = STYLES[style] if isinstance(style, str) else style
    font_size = font_size or style.base_size
    bad = _needs_unicode_font(doc)
    if bad:
        if not dejavu_available():
            raise UnsupportedCharacters(f"text contains characters outside Windows-1252 {bad} and no Unicode "
                                        "font (DejaVu Sans) is installed to embed")
        regular, bold = _fonts("dejavu")
        italic = regular
    else:
        regular, bold, italic = _FACES[style.font]

    st = _styles(regular, bold, italic, font_size, style)
    margin = 0.6 * inch
    pdf = SimpleDocTemplate(path, pagesize=LETTER if page == "letter" else A4, leftMargin=margin, rightMargin=margin,
                            topMargin=0.55 * inch, bottomMargin=0.55 * inch, title=doc.title, author=doc.name,
                            subject="Curriculum vitae", creator="PHOENIX CVML", invariant=1)

    def p(text: str, style: str, **kw) -> Paragraph:
        return Paragraph(escape(text), st[style], **kw)

    flow = [p(doc.name.upper() if style.heading_case == "upper" else doc.name, "name")]
    if doc.headline:
        flow.append(p(doc.headline, "headline"))
    flow += [p(line, "contact") for line in doc.contact]

    for sec in doc.sections:
        head = p(sec.heading.upper() if style.heading_case == "upper" else sec.heading, "heading")
        rule = [HRFlowable(width="100%", thickness=0.6, color=colors.black, spaceAfter=2)] if style.heading_rule else []
        flow.append(KeepTogether([head, *rule]))
        for text in sec.paragraphs:
            flow.append(p(text, "body"))
        for cat, items in sec.skill_lines:
            flow.append(Paragraph(f"<b>{escape(cat)}:</b> {escape(items)}", st["body"]))
        last_group = None
        for e in sec.entries:
            if e.group and e.group != last_group:
                flow.append(p(e.group, "group"))
            last_group = e.group or last_group
            flow.append(p(e.title, "title"))
            if e.dates:
                flow.append(p(e.dates, "dates"))
            if e.meta:
                flow.append(p(e.meta, "meta"))
            for b in e.bullets:
                flow.append(Paragraph(escape(b), st["bullet"], bulletText="•"))
            flow.append(Spacer(1, 2))
    pdf.build(flow)
    return path


@dataclass
class FitResult:
    path: str
    font_size: float
    pages: int
    fits: bool


def fit_pdf(doc: Document, path: str, max_pages: int, page: str = "letter", start: float | None = None,
            minimum: float = 8.2, step: float = 0.2, style: Style | str = "classic") -> FitResult:
    """Render at the largest font size (from `start` down to `minimum`) that fits `max_pages`.

    Never goes below `minimum`: if the content still does not fit, the smallest render is kept and `fits` is False,
    so the caller can tell the author to cut content instead of shrinking text until it is unreadable.
    """
    st = STYLES[style] if isinstance(style, str) else style
    size = start or st.base_size
    while True:
        render_pdf(doc, path, page=page, font_size=round(size, 2), style=st)
        pages = pymupdf.open(path).page_count
        if pages <= max_pages or size - step < minimum - 1e-9:
            return FitResult(path, round(size, 2), pages, pages <= max_pages)
        size -= step

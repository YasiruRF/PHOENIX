"""DOCX back end. Uses Word's real heading and list styles (not hand-drawn lookalikes), so parsers that read the
document structure see headings and bullets as such. No tables, text boxes, headers/footers or images."""
from __future__ import annotations

from docx import Document as WordDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

from .model import Document
from .styles import STYLES, Style

BLACK = RGBColor(0, 0, 0)


def _style_fonts(word: WordDocument, base: float, family: str) -> None:
    for name in ("Normal", "List Bullet", "Heading 1", "Heading 2"):
        st = word.styles[name]
        st.font.name = family
        st.font.color.rgb = BLACK
    word.styles["Normal"].font.size = Pt(base)
    word.styles["List Bullet"].font.size = Pt(base)
    word.styles["Heading 1"].font.size = Pt(base + 2)
    word.styles["Heading 1"].font.bold = True
    word.styles["Heading 2"].font.size = Pt(base)
    word.styles["Heading 2"].font.bold = True
    word.styles["Heading 2"].font.italic = True


def _plain_bullets(word: WordDocument, family: str = "Arial") -> None:
    """Word's default bullet list draws its bullet in the Symbol font, which text extractors often return as garbage or
    nothing (and which PDF exports flag). Switch every bullet level to a plain "\u2022" in Arial."""
    from docx.oxml.ns import qn
    numbering = word.part.numbering_part.element
    for lvl in numbering.iter(qn("w:lvl")):
        fmt = lvl.find(qn("w:numFmt"))
        text = lvl.find(qn("w:lvlText"))
        if fmt is None or text is None or fmt.get(qn("w:val")) != "bullet":
            continue
        text.set(qn("w:val"), "\u2022")
        rpr = lvl.find(qn("w:rPr"))
        fonts = rpr.find(qn("w:rFonts")) if rpr is not None else None
        if fonts is not None:
            for attr in list(fonts.attrib):
                del fonts.attrib[attr]
            for attr in ("w:ascii", "w:hAnsi", "w:cs"):
                fonts.set(qn(attr), family)


def _para(word: WordDocument, text: str, bold: bool = False, size: float | None = None, after: float = 0,
          style: str | None = None):
    p = word.add_paragraph(style=style)
    run = p.add_run(text)
    run.bold = bold
    if size:
        run.font.size = Pt(size)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(0)
    return p


_FAMILY = {"helvetica": "Arial", "times": "Times New Roman"}


def render_docx(doc: Document, path: str, font_size: float | None = None, style: Style | str = "classic") -> str:
    style = STYLES[style] if isinstance(style, str) else style
    font_size = font_size or style.base_size + 0.8
    word = WordDocument()
    sec = word.sections[0]
    sec.left_margin = sec.right_margin = Inches(0.7)
    sec.top_margin = sec.bottom_margin = Inches(0.6)
    _style_fonts(word, font_size, _FAMILY[style.font])
    _plain_bullets(word, _FAMILY[style.font])

    props = word.core_properties
    props.title, props.author, props.subject, props.keywords, props.comments = (
        doc.title, doc.name, "Curriculum vitae", "", "")

    align = WD_ALIGN_PARAGRAPH.CENTER if style.centered_header else None
    head = [_para(word, doc.name.upper() if style.heading_case == "upper" else doc.name, bold=True,
                  size=font_size + style.name_extra - 1)]
    if doc.headline:
        head.append(_para(word, doc.headline, size=font_size + 1))
    head += [_para(word, line, size=font_size - 0.5) for line in doc.contact]
    for para in head:
        para.alignment = align

    for s in doc.sections:
        h = word.add_heading(s.heading.upper() if style.heading_case == "upper" else s.heading, level=1)
        h.paragraph_format.space_before = Pt(8)
        h.paragraph_format.space_after = Pt(2)
        for text in s.paragraphs:
            _para(word, text)
        for cat, items in s.skill_lines:
            p = word.add_paragraph()
            p.add_run(f"{cat}: ").bold = True
            p.add_run(items)
            p.paragraph_format.space_after = Pt(0)
        last_group = None
        for e in s.entries:
            if e.group and e.group != last_group:
                word.add_heading(e.group, level=2).paragraph_format.space_after = Pt(0)
            last_group = e.group or last_group
            _para(word, e.title, bold=True)
            if e.dates:
                _para(word, e.dates, size=font_size - 0.5)
            if e.meta:
                _para(word, e.meta, size=font_size - 0.5)
            for b in e.bullets:
                _para(word, b, style="List Bullet")
    word.save(path)
    return path


def read_docx_text(path: str) -> str:
    """Plain text of a DOCX in document order (paragraphs only; the renderer never emits tables)."""
    return "\n".join(p.text for p in WordDocument(path).paragraphs)

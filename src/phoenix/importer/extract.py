"""Read an uploaded CV (PDF, DOCX, text, Markdown) into positioned rows.

A Row is one visual line: its text, its segments (a right-aligned date is a separate segment on the same row as the title),
indentation, boldness and size. Parsing works from these signals, not from flat text, because that is what distinguishes
a heading from a sentence and a continuation from a new bullet.

Everything happens in memory: nothing is written to disk. Inputs are validated (type by content, size, page and
decompression limits) because they come from untrusted users.
"""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field

from phoenix.cvml.render.model import clean_text

MAX_PAGES = 12
MAX_ROWS = 4000
MAX_UNCOMPRESSED_MB = 40
BULLET_RE = re.compile(r"^\s*([•●▪◦‣∙·■►⁃*\-–—]|[-])\s+(?=\S)")


class ImportError_(ValueError):
    """The upload cannot be read (wrong type, encrypted, scanned, too large...). Safe to show to the user."""


@dataclass
class Seg:
    x0: float
    text: str
    bold: bool = False
    size: float = 0.0
    italic: bool = False


@dataclass
class Row:
    segs: list[Seg]
    y: float = 0.0
    page: int = 0
    column: int = 0
    style_bullet: bool = False        # DOCX list style / Markdown marker
    gap_before: bool = False          # visibly separated from the previous row (blank line / extra spacing)

    @property
    def x0(self) -> float:
        return self.segs[0].x0 if self.segs else 0.0

    @property
    def text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(s.text.strip() for s in self.segs if s.text.strip())).strip()

    @property
    def left(self) -> str:
        """Everything except a right-aligned trailing segment (usually a date)."""
        return self.text if not self.right else re.sub(
            r"\s+", " ", " ".join(s.text.strip() for s in self.segs[:-1])).strip()

    @property
    def right(self) -> str:
        if len(self.segs) >= 2 and self.segs[-1].x0 - self.segs[-2].x0 > 120:
            return self.segs[-1].text.strip()
        return ""

    @property
    def bold(self) -> bool:
        return bool(self.segs) and self.segs[0].bold

    @property
    def italic(self) -> bool:
        return bool(self.segs) and all(s.italic for s in self.segs if s.text.strip())

    @property
    def size(self) -> float:
        return max((s.size for s in self.segs), default=0.0)

    @property
    def is_bullet(self) -> bool:
        return self.style_bullet or bool(BULLET_RE.match(self.text))

    @property
    def bullet_text(self) -> str:
        return BULLET_RE.sub("", self.text, count=1).strip() if not self.style_bullet else self.text


@dataclass
class Extracted:
    rows: list[Row]
    kind: str                       # pdf | docx | text
    pages: int = 1
    notes: list[str] = field(default_factory=list)
    raw_text: str = ""              # flat text, for the coverage check


def sniff(data: bytes, filename: str = "") -> str:
    if data[:5] == b"%PDF-":
        return "pdf"
    if data[:2] == b"PK":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if "word/document.xml" in z.namelist():
                    return "docx"
        except zipfile.BadZipFile:
            pass
        raise ImportError_("this looks like a zip file but not a Word document (.docx)")
    if b"\x00" in data[:4096]:
        raise ImportError_("unsupported file type: upload a PDF, Word (.docx), text or Markdown file")
    return "text"


def _clean(s: str) -> str:
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", s)
    return clean_text(s)


# ---------------------------------------------------------------- PDF
def _pdf_rows(data: bytes) -> Extracted:
    import pymupdf
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as e:  # corrupt files raise assorted errors
        raise ImportError_("could not open the PDF (it may be damaged)") from e
    with doc:
        if doc.needs_pass or doc.is_encrypted:
            raise ImportError_("the PDF is password-protected; remove the password and upload it again")
        if doc.page_count > MAX_PAGES:
            raise ImportError_(f"the PDF has {doc.page_count} pages; the limit is {MAX_PAGES}")
        rows: list[Row] = []
        notes: list[str] = []
        raw: list[str] = []
        for pno, page in enumerate(doc):
            raw.append(page.get_text("text"))
            width = page.rect.width
            lines = []
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    segs = [Seg(s["bbox"][0], _clean(s["text"]), bool(s["flags"] & 16), s["size"], bool(s["flags"] & 2))
                            for s in line["spans"] if s["text"].strip()]
                    if segs:
                        lines.append((line["bbox"][1], line["bbox"][0], segs))
            rows += _merge_visual_rows(lines, pno, width)
        if not any(r.text for r in rows):
            raise ImportError_("no text found: this PDF looks scanned (an image). This tool does not do OCR; "
                               "export a text-based PDF from your editor and upload that")
        if len(rows) > MAX_ROWS:
            raise ImportError_("the document is too large to import")
        return Extracted(rows, "pdf", doc.page_count, notes, "\n".join(raw))


def _columns(lines: list, width: float) -> list[list]:
    """Split a page's text lines into reading-order columns (usually one).

    Two columns are recognised when a clear share of substantial lines start at the same x well right of the margin.
    Right-aligned dates are not mistaken for a column: they are short and start at varying positions.
    """
    left = min((x for _, x, _ in lines), default=0.0)
    cands = [x for _, x, segs in lines
             if x > left + 0.38 * width and sum(len(s.text) for s in segs) >= 8 and not DATE_ONLY.match(" ".join(s.text for s in segs))]
    substantial = [1 for _, _, segs in lines if sum(len(s.text) for s in segs) >= 8]
    if len(cands) >= 6 and len(cands) >= 0.2 * max(1, len(substantial)):
        bins: dict[int, int] = {}
        for x in cands:
            bins[round(x / 10)] = bins.get(round(x / 10), 0) + 1
        peak = max(bins, key=bins.get)
        if bins[peak] >= 0.6 * len(cands):
            gutter = peak * 10 - 8
            return [[ln for ln in lines if ln[1] < gutter], [ln for ln in lines if ln[1] >= gutter]]
    return [lines]


DATE_ONLY = re.compile(r"^\s*(?:[A-Za-z]{3,9}\.?\s+)?\d{4}(?:\s*[\u2013\u2014-]\s*(?:[A-Za-z]{3,9}\.?\s+)?(?:\d{4}|present|ongoing|current))?\s*(?:\([^)]*\))?\s*$", re.I)


def _merge_visual_rows(lines, pno: int, width: float) -> list[Row]:
    """Merge text runs that share a baseline (title + right-aligned date), one column at a time."""
    rows: list[Row] = []
    for ci, col in enumerate(_columns(lines, width)):
        col.sort(key=lambda t: (round(t[0] / 2.5), t[1]))
        start = len(rows)
        for y, x, segs in col:
            if len(rows) > start and abs(rows[-1].y - y) < 2.5:
                rows[-1].segs += segs
                rows[-1].segs.sort(key=lambda s: s.x0)
            else:
                rows.append(Row(sorted(segs, key=lambda s: s.x0), y, pno, ci))
        mine = rows[start:]
        steps = sorted(b.y - a.y for a, b in zip(mine, mine[1:]) if 0 < b.y - a.y < 60)
        typical = steps[len(steps) // 2] if steps else 12.0
        for a, b in zip(mine, mine[1:]):          # blank-line cue: a gap clearly larger than the usual line spacing
            if b.y - a.y > typical * 1.45:
                b.gap_before = True
    return rows


# ---------------------------------------------------------------- DOCX
def _docx_rows(data: bytes) -> Extracted:
    from docx import Document
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNCOMPRESSED_MB * 1024 * 1024:
                raise ImportError_("the Word document expands to an unreasonable size")
        doc = Document(io.BytesIO(data))
    except ImportError_:
        raise
    except Exception as e:
        raise ImportError_("could not open the Word document (it may be damaged)") from e
    rows: list[Row] = []
    for p in doc.paragraphs:
        text = _clean(p.text)
        if not text.strip():
            continue
        style = (p.style.name or "").lower() if p.style is not None else ""
        parts = [t for t in re.split(r"\t+", text) if t.strip()]
        bold = bool(p.runs) and all((r.bold or False) for r in p.runs if r.text.strip())
        size = next((r.font.size.pt for r in p.runs if r.font.size), 10.0)
        group_label = style.endswith("heading 2") or style.endswith("heading 3")   # a sub-heading, not a section
        if ("heading" in style or style == "title") and not group_label:
            bold, size = True, max(size, 11.0)
        segs = [Seg(0.0 if i == 0 else 300.0 * i, t.strip(), bold if i == 0 else bold, size, italic=group_label)
                for i, t in enumerate(parts)]
        rows.append(Row(segs, 0.0, 0, style_bullet="list" in style and "bullet" in style or style == "list paragraph"))
    if not rows:
        raise ImportError_("the Word document has no text")
    return Extracted(rows, "docx", 1, [], "\n".join(p.text for p in doc.paragraphs))


# ---------------------------------------------------------------- text / markdown
def _text_rows(data: bytes) -> Extracted:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    if len(text) > 400_000:
        raise ImportError_("the text file is too large")
    rows: list[Row] = []
    blank = False
    for raw in text.splitlines():
        line = _clean(raw.rstrip())
        if not line.strip():
            blank = True
            continue
        md_heading = re.match(r"^#{1,6}\s+(.*)", line)
        line = re.sub(r"^#{1,6}\s+", "", line).strip()
        whole_bold = bool(re.match(r"^\*\*[^*]+\*\*$", line)) or bool(md_heading)
        italic = bool(re.match(r"^(\*|_)[^*_].*[^*_](\*|_)$", line)) and not line.startswith("**")
        if italic:
            line = line[1:-1].strip()
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)            # inline bold markers
        line = re.sub(r"\\([\\`*_{}\[\]<>])", r"\1", line)    # backslash escapes
        parts = [t for t in re.split(r"\t+|\s{4,}", line) if t.strip()] or [line]
        row = Row([Seg(0.0 if i == 0 else 300.0 * i, p.strip(), whole_bold, 11.0 if whole_bold else 10.0, italic)
                   for i, p in enumerate(parts)], 0.0, 0, gap_before=blank)
        blank = False
        rows.append(row)
    if not rows:
        raise ImportError_("the text file is empty")
    return Extracted(rows, "text", 1, [], text)


def extract(data: bytes, filename: str = "") -> Extracted:
    kind = sniff(data, filename)
    return {"pdf": _pdf_rows, "docx": _docx_rows, "text": _text_rows}[kind](data)

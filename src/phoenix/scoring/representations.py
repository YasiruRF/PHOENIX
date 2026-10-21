"""Build a document in a given representation and extract text from it the way a parser would.

Representations:
  pdf        plain PDF
  pdf+json   PDF with the mirror-checked visible-content JSON attached
  docx       Word file, read paragraph by paragraph (python-docx)
  docx>pdf   the DOCX exported to PDF by LibreOffice, then read as a PDF (needs `soffice`)
  html       read as text with tags removed
  md, txt    read as text (Markdown is stripped of its markup)

Extractors are deliberately simple stand-ins for real parsers. A result describes these extractors, not any ATS.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path

from phoenix.cvml.render.docx_out import read_docx_text
from phoenix.cvml.render.embed import embed_visible_json
from phoenix.cvml.render.model import Document
from phoenix.cvml.render.pdf import fit_pdf, render_pdf
from phoenix.cvml.render.text_formats import render_html, render_markdown, render_text
from phoenix.cvml.render.docx_out import render_docx
from phoenix.pdfinspect.extractors import EXTRACTORS

REPRESENTATIONS = ["pdf", "pdf+json", "docx", "docx>pdf", "html", "md", "txt"]


def have_soffice() -> bool:
    return shutil.which("soffice") is not None


def available_representations() -> list[str]:
    """Representations that can be built here (`docx>pdf` needs LibreOffice)."""
    return [r for r in REPRESENTATIONS if r != "docx>pdf" or have_soffice()]


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):  # noqa: D401
        if tag in ("style", "script", "head"):
            self._skip += 1
        if tag in ("p", "li", "h1", "h2", "h3", "div", "section", "header", "br"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("style", "script", "head"):
            self._skip -= 1
        if tag in ("p", "li", "h1", "h2", "h3"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(raw: str) -> str:
    p = _Text()
    p.feed(raw)
    return re.sub(r"\n\s*\n+", "\n", "".join(p.parts)).strip()


def markdown_to_text(raw: str) -> str:
    out = []
    for line in raw.splitlines():
        line = re.sub(r"^#{1,6}\s+", "", line)
        line = re.sub(r"^\s*[-*]\s+", "• ", line)
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        line = re.sub(r"(?<!\\)\*(.+?)(?<!\\)\*", r"\1", line)
        line = re.sub(r"\\([\\`*_{}\[\]<>])", r"\1", line).rstrip()
        out.append(line)
    return "\n".join(out)


def materialise(doc: Document, rep: str, workdir: Path, style: str = "classic", max_pages: int | None = None,
                page: str = "letter") -> tuple[str, str]:
    """Build `doc` in representation `rep`. Returns (path, kind) where kind selects the extractors."""
    if rep not in REPRESENTATIONS:
        raise KeyError(f"unknown representation {rep!r}; available: {REPRESENTATIONS}")
    stem = str(workdir / f"doc-{rep.replace('+', '_').replace('>', '_')}")
    if rep in ("pdf", "pdf+json"):
        path = stem + ".pdf"
        if max_pages:
            fit_pdf(doc, path, max_pages, page=page, style=style)
        else:
            render_pdf(doc, path, page=page, style=style)
        if rep == "pdf+json":
            embed_visible_json(doc, path)
        return path, "pdf"
    if rep in ("docx", "docx>pdf"):
        path = render_docx(doc, stem + ".docx", style=style)
        if rep == "docx":
            return path, "docx"
        if not have_soffice():
            raise RuntimeError("LibreOffice (soffice) is not installed; cannot build docx>pdf")
        with tempfile.TemporaryDirectory() as profile_dir:  # isolated profile: no lock clashes between runs
            subprocess.run(["soffice", f"-env:UserInstallation=file://{profile_dir}", "--headless", "--convert-to",
                            "pdf", "--outdir", str(workdir), path], check=True, capture_output=True, timeout=180)
        return stem + ".pdf", "pdf"
    if rep == "html":
        return render_html(doc, stem + ".html"), "html"
    if rep == "md":
        return render_markdown(doc, stem + ".md"), "md"
    return render_text(doc, stem + ".txt"), "txt"


def extract_texts(path: str, kind: str) -> dict[str, str]:
    """{extractor name: text} for a built file."""
    if kind == "pdf":
        return {name: fn(path).text for name, fn in EXTRACTORS.items()}
    if kind == "docx":
        return {"python-docx": read_docx_text(path)}
    raw = Path(path).read_text(encoding="utf-8")
    if kind == "html":
        return {"html-text": html_to_text(raw)}
    if kind == "md":
        return {"markdown-stripped": markdown_to_text(raw)}
    return {"plain": raw}

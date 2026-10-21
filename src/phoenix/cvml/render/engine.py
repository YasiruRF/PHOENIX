"""The format engine: one registry, one call.

    results = build_all(tailored, ["pdf", "docx", "html", "md", "txt", "json", "jsonresume"], "build", "me-backend")

Adding a format is one function and one `register_format(...)` call; the CLI, the scorer and the lab pick it up from the
registry. Every format is produced from the same `Document` (or, for the JSON exports, the same tailored profile), so
formats cannot disagree about content.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from phoenix.cvml.tailor import Tailored

from .docx_out import render_docx
from .embed import embed_visible_json
from .json_out import profile_json
from .jsonresume import to_jsonresume
from .model import Document, build_document
from .pdf import fit_pdf, render_pdf
from .text_formats import render_html, render_markdown, render_text


@dataclass
class BuildOptions:
    style: str = "classic"
    headings: str = "standard"
    page: str = "letter"
    max_pages: int | None = None
    embed_json: bool = False
    source_text: str | None = None


@dataclass
class BuildResult:
    format: str
    path: str
    notes: list[str] = field(default_factory=list)
    ok: bool = True


@dataclass(frozen=True)
class Format:
    name: str
    extension: str
    description: str
    build: Callable[[Tailored, Document, Path, BuildOptions], BuildResult]


FORMATS: dict[str, Format] = {}


def register_format(fmt: Format) -> None:
    FORMATS[fmt.name] = fmt


def _pdf(t: Tailored, d: Document, path: Path, o: BuildOptions) -> BuildResult:
    notes: list[str] = []
    ok = True
    if o.max_pages:
        fit = fit_pdf(d, str(path), o.max_pages, page=o.page, style=o.style)
        notes.append(f"{fit.pages} page(s) at {fit.font_size}pt")
        if not fit.fits:
            ok = False
            notes.append(f"DOES NOT FIT {o.max_pages} page(s) at the minimum size; shorten the content")
    else:
        render_pdf(d, str(path), page=o.page, style=o.style)
    if o.embed_json:
        embed_visible_json(d, str(path))
        notes.append("visible-content JSON attached")
    return BuildResult("pdf", str(path), notes, ok)


def _simple(render: Callable[..., str], name: str):
    def build(t: Tailored, d: Document, path: Path, o: BuildOptions) -> BuildResult:
        render(d, str(path), **({"style": o.style} if name == "docx" else {}))
        return BuildResult(name, str(path))
    return build


def _json(t: Tailored, d: Document, path: Path, o: BuildOptions) -> BuildResult:
    path.write_text(json.dumps(profile_json(t, o.source_text), indent=2, ensure_ascii=False), encoding="utf-8")
    return BuildResult("json", str(path))


def _jsonresume(t: Tailored, d: Document, path: Path, o: BuildOptions) -> BuildResult:
    path.write_text(json.dumps(to_jsonresume(t), indent=2, ensure_ascii=False), encoding="utf-8")
    return BuildResult("jsonresume", str(path))


for _f in (
    Format("pdf", ".pdf", "PDF, single column, real text (deterministic)", _pdf),
    Format("docx", ".docx", "Word document with real heading/list styles", _simple(render_docx, "docx")),
    Format("html", ".html", "Semantic HTML5, no scripts", _simple(render_html, "html")),
    Format("md", ".md", "Markdown", _simple(render_markdown, "md")),
    Format("txt", ".txt", "Plain text", _simple(render_text, "txt")),
    Format("json", ".json", "Full tailored profile incl. claim status, evidence, provenance", _json),
    Format("jsonresume", ".resume.json", "JSON Resume (jsonresume.org) export, visible content only", _jsonresume),
):
    register_format(_f)


def build_all(t: Tailored, formats: list[str], out_dir: str | Path, stem: str,
              options: BuildOptions | None = None) -> list[BuildResult]:
    o = options or BuildOptions()
    unknown = [f for f in formats if f not in FORMATS]
    if unknown:
        raise KeyError(f"unknown format(s) {unknown}; available: {sorted(FORMATS)}")
    doc = build_document(t, o.headings)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    return [FORMATS[f].build(t, doc, out / f"{stem}{FORMATS[f].extension}", o) for f in formats]

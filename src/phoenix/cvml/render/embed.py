"""Optional: attach the *visible* content to a PDF as machine-readable JSON.

Allowed only if it mirrors the page: every word in the JSON must also be extractable from the PDF's own text,
otherwise the attachment would carry information a human reader cannot see, and embedding is refused.
The attachment is a normal PDF file attachment (listed in any viewer's attachments panel), not hidden content.
Off by default; whether any parser reads it is an experiment (phase E), not an assumption.
"""
from __future__ import annotations

import json
import shutil

from pypdf import PdfReader, PdfWriter

from phoenix.cvml.coverage import tokens
from phoenix.pdfinspect.extractors import extract_with_pymupdf

from .json_out import visible_json
from .model import Document

ATTACHMENT_NAME = "cv.visible.json"


class MirrorError(ValueError):
    pass


def _strings(obj) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for k, v in obj.items() if k != "schema" for s in _strings(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in _strings(v)]
    return []


def mirror_gap(payload: dict, pdf_text: str) -> set[str]:
    """Words present in the JSON payload but absent from the PDF's extracted text."""
    return tokens(" ".join(_strings(payload))) - tokens(pdf_text)


def embed_visible_json(doc: Document, pdf_path: str) -> str:
    payload = visible_json(doc)
    gap = mirror_gap(payload, extract_with_pymupdf(pdf_path).text)
    if gap:
        raise MirrorError(f"refusing to embed: {len(gap)} word(s) in the JSON are not visible in the PDF: "
                          f"{sorted(gap)[:10]}")
    tmp = pdf_path + ".tmp"
    writer = PdfWriter(clone_from=PdfReader(pdf_path))
    writer.add_attachment(ATTACHMENT_NAME, json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    with open(tmp, "wb") as fh:
        writer.write(fh)
    shutil.move(tmp, pdf_path)
    return pdf_path


def read_embedded(pdf_path: str) -> dict | None:
    files = PdfReader(pdf_path).attachments
    blobs = files.get(ATTACHMENT_NAME)
    return json.loads(blobs[0].decode("utf-8")) if blobs else None

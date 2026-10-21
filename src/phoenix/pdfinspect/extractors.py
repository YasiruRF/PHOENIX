"""Independent text extractors used to cross-check PDF extraction consistency.

Three extraction backends with different engines (MuPDF, pypdf, pdfminer) are
run over the same document. Where they disagree about reading order or
content, that disagreement is itself the signal: it marks text an ATS parser
is likely to mangle too.
"""
from __future__ import annotations

from dataclasses import dataclass

import pypdf
import pymupdf
from pdfminer.high_level import extract_text as pdfminer_extract_text


@dataclass
class ExtractionResult:
    engine: str
    text: str
    page_count: int


def extract_with_pymupdf(path: str) -> ExtractionResult:
    doc = pymupdf.open(path)
    try:
        text = "\n".join(page.get_text("text") for page in doc)
        return ExtractionResult(engine="pymupdf", text=text, page_count=doc.page_count)
    finally:
        doc.close()


def extract_with_pypdf(path: str) -> ExtractionResult:
    reader = pypdf.PdfReader(path)
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    return ExtractionResult(engine="pypdf", text=text, page_count=len(reader.pages))


def extract_with_pdfminer(path: str) -> ExtractionResult:
    text = pdfminer_extract_text(path)
    # pdfminer doesn't give an easy page count without a second pass; reuse pypdf's.
    page_count = len(pypdf.PdfReader(path).pages)
    return ExtractionResult(engine="pdfminer", text=text, page_count=page_count)


EXTRACTORS = {
    "pymupdf": extract_with_pymupdf,
    "pypdf": extract_with_pypdf,
    "pdfminer": extract_with_pdfminer,
}


def extract_all(path: str) -> dict[str, ExtractionResult]:
    """Run every extractor over the same document."""
    return {name: fn(path) for name, fn in EXTRACTORS.items()}

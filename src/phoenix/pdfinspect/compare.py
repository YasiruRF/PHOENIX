"""Compare extractor outputs and flag structural risks before an ATS ever sees the file."""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

import pymupdf

from .extractors import extract_all

RISKY_FONT_NAME_RE = re.compile(r"(symbol|wingdings|webdings)", re.IGNORECASE)


@dataclass
class StructuralFinding:
    code: str
    severity: str  # "info" | "warning" | "blocker"
    message: str


@dataclass
class InspectionReport:
    path: str
    extraction_similarity: dict[str, float]
    findings: list[StructuralFinding] = field(default_factory=list)
    extracted_word_counts: dict[str, int] = field(default_factory=dict)

    @property
    def is_reliable(self) -> bool:
        """True if no blocker-level finding was raised and extractors broadly agree."""
        if any(f.severity == "blocker" for f in self.findings):
            return False
        return all(score >= 0.85 for score in self.extraction_similarity.values())


def _similarity(a: str, b: str) -> float:
    a_norm = re.sub(r"\s+", " ", a).strip().lower()
    b_norm = re.sub(r"\s+", " ", b).strip().lower()
    if not a_norm and not b_norm:
        return 1.0
    return difflib.SequenceMatcher(None, a_norm, b_norm).ratio()


def _check_structure(path: str, findings: list[StructuralFinding]) -> None:
    doc = pymupdf.open(path)
    try:
        if doc.page_count == 0:
            findings.append(StructuralFinding("EMPTY_DOCUMENT", "blocker", "Document has no pages."))
            return

        any_text_found = False
        fonts_seen: set[str] = set()
        for page in doc:
            page_text = page.get_text("text").strip()
            if page_text:
                any_text_found = True
            for font in page.get_fonts():
                fonts_seen.add(font[3])  # font base name

            images = page.get_images()
            if images and not page_text:
                findings.append(
                    StructuralFinding(
                        "IMAGE_ONLY_PAGE",
                        "blocker",
                        f"Page {page.number + 1} appears to be an image with no extractable text "
                        "(likely a scan). Most ATS parsers will not OCR this.",
                    )
                )

        if not any_text_found:
            findings.append(
                StructuralFinding(
                    "NO_TEXT_LAYER",
                    "blocker",
                    "No extractable text layer found anywhere in the document.",
                )
            )

        for font in fonts_seen:
            if RISKY_FONT_NAME_RE.search(font):
                findings.append(
                    StructuralFinding(
                        "SYMBOL_FONT",
                        "warning",
                        f"Font '{font}' maps glyphs outside standard Unicode text and often "
                        "extracts as garbage or blank characters.",
                    )
                )

        widget_count = 0
        for page in doc:
            widget_count += len(list(page.widgets() or []))
        if widget_count:
            findings.append(
                StructuralFinding(
                    "FORM_FIELDS",
                    "warning",
                    f"{widget_count} form field(s) present; content inside form fields is "
                    "often skipped by plain-text extraction.",
                )
            )
    finally:
        doc.close()


def inspect(path: str) -> InspectionReport:
    """Run all extractors, diff them against each other, and flag structural risks."""
    results = extract_all(path)
    engines = list(results.keys())

    similarity: dict[str, float] = {}
    for i in range(len(engines)):
        for j in range(i + 1, len(engines)):
            e1, e2 = engines[i], engines[j]
            key = f"{e1}_vs_{e2}"
            similarity[key] = _similarity(results[e1].text, results[e2].text)

    findings: list[StructuralFinding] = []
    _check_structure(path, findings)

    word_counts = {name: len(r.text.split()) for name, r in results.items()}
    counts = list(word_counts.values())
    if counts and max(counts) > 0 and min(counts) / max(counts) < 0.5:
        findings.append(
            StructuralFinding(
                "EXTRACTION_WORD_COUNT_MISMATCH",
                "warning",
                f"Extractors disagree sharply on word count: {word_counts}. "
                "A real ATS parser may land close to any of these, likely losing content.",
            )
        )

    return InspectionReport(
        path=path,
        extraction_similarity=similarity,
        findings=findings,
        extracted_word_counts=word_counts,
    )

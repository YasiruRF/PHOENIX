"""A small, transparent reference ATS used as a known baseline for differential testing.

Real ATS platforms are opaque. This reference implementation is deliberately
simple and fully inspectable so that Milestone 2-3 experiments have a ground
truth: when an experiment flags a scoring change, we can always explain
*why*, because we wrote the scorer.

Stages are kept separate on purpose (see docs/methodology.md):
  parse       -> extract raw text (phoenix.pdfinspect.extractors)
  classify    -> split raw text into sections (this module)
  evaluate    -> score classified content against a job description (this module)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

SECTION_HEADERS = ["SUMMARY", "SKILLS", "EXPERIENCE", "EDUCATION"]


@dataclass
class ClassificationResult:
    sections: dict[str, str]
    missing_sections: list[str] = field(default_factory=list)


@dataclass
class EvaluationResult:
    matched_keywords: list[str]
    missing_keywords: list[str]
    score: float  # 0.0 - 1.0, truthful keyword coverage only


def classify(raw_text: str) -> ClassificationResult:
    """Split extracted text into named sections by locating known headers.

    This is intentionally naive -- a real classifier would use layout and NLP
    cues -- so that failures are attributable to extraction/layout quality
    rather than to classifier sophistication.
    """
    positions: list[tuple[str, int]] = []
    for header in SECTION_HEADERS:
        match = re.search(rf"(?m)^\s*{header}\b", raw_text, re.IGNORECASE)
        if match:
            positions.append((header, match.start()))
    positions.sort(key=lambda p: p[1])

    sections: dict[str, str] = {}
    for i, (header, start) in enumerate(positions):
        end = positions[i + 1][1] if i + 1 < len(positions) else len(raw_text)
        sections[header] = raw_text[start:end]

    missing = [h for h in SECTION_HEADERS if h not in sections]
    return ClassificationResult(sections=sections, missing_sections=missing)


def evaluate(classification: ClassificationResult, job_keywords: list[str]) -> EvaluationResult:
    """Score truthful keyword coverage of the candidate's own stated skills/experience.

    This only ever checks whether keywords genuinely present in the
    extracted, classified text are found -- it does not inject, hide, or
    fabricate keywords. A low score means the candidate's real content
    doesn't mention that keyword, or that it was lost during parsing; both
    are findings the methodology distinguishes (see docs/methodology.md).
    """
    haystack = " ".join(classification.sections.values()).lower()
    matched = [kw for kw in job_keywords if kw.lower() in haystack]
    missing = [kw for kw in job_keywords if kw.lower() not in haystack]
    score = len(matched) / len(job_keywords) if job_keywords else 0.0
    return EvaluationResult(matched_keywords=matched, missing_keywords=missing, score=score)

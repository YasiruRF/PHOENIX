"""Variant specifications: the single place where 'what changed' is declared.

An experiment compares a baseline VariantSpec to a variant that differs in
exactly one field. `changed_field()` enforces that, so a result can always be
attributed to one variable.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

DEFAULT_ORDER = ["SUMMARY", "SKILLS", "EXPERIENCE", "EDUCATION"]


class VariantSpec(BaseModel):
    layout: Literal["single", "two_column"] = "single"
    heading_style: Literal["upper", "title", "alias", "creative"] = "upper"
    section_order: list[str] = DEFAULT_ORDER
    bullet_char: str = "-"
    encoding: Literal["none", "nbsp", "ligatures", "hyphens", "nfd"] = "none"
    font: Literal["helvetica", "dejavu"] = "helvetica"

    def diff(self, other: "VariantSpec") -> dict[str, tuple]:
        a, b = self.model_dump(), other.model_dump()
        return {k: (a[k], b[k]) for k in a if a[k] != b[k]}

    def changed_field(self, baseline: "VariantSpec") -> str:
        d = baseline.diff(self)
        if len(d) != 1:
            raise ValueError(f"variant must differ from baseline in exactly one field, got {sorted(d)}")
        return next(iter(d))


HEADINGS: dict[str, dict[str, str]] = {
    "upper": {"SUMMARY": "SUMMARY", "SKILLS": "SKILLS", "EXPERIENCE": "EXPERIENCE", "EDUCATION": "EDUCATION"},
    "title": {"SUMMARY": "Summary", "SKILLS": "Skills", "EXPERIENCE": "Experience", "EDUCATION": "Education"},
    # all spellings the reference classifier documents as recognised
    "alias": {"SUMMARY": "Profile", "SKILLS": "Technical Skills", "EXPERIENCE": "Work Experience",
              "EDUCATION": "Academic Background"},
    # human-readable but not in the reference classifier's vocabulary
    "creative": {"SUMMARY": "My Story", "SKILLS": "What I Know", "EXPERIENCE": "Where I've Worked",
                 "EDUCATION": "Where I Studied"},
}


def standard_battery() -> list[tuple[str, VariantSpec, VariantSpec]]:
    """(family, baseline, variant) triples: the standard experiment set."""
    base = VariantSpec()
    ubase = VariantSpec(font="dejavu")
    out: list[tuple[str, VariantSpec, VariantSpec]] = []
    out.append(("formatting", base, base.model_copy(update={"layout": "two_column"})))
    out.append(("formatting", base, base.model_copy(update={"bullet_char": "•"})))
    out.append(("formatting", base, base.model_copy(update={"font": "dejavu"})))
    for style in ("title", "alias", "creative"):
        out.append(("semantic", base, base.model_copy(update={"heading_style": style})))
    out.append(("order", base, base.model_copy(update={"section_order": ["EDUCATION", "SKILLS", "EXPERIENCE", "SUMMARY"]})))
    out.append(("order", base, base.model_copy(update={"section_order": ["SUMMARY", "EXPERIENCE", "EDUCATION", "SKILLS"]})))
    for enc in ("nbsp", "ligatures", "hyphens", "nfd"):
        out.append(("encoding", ubase, ubase.model_copy(update={"encoding": enc})))
    return out

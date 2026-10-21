"""Stage-separated ground-truth scoring for generated (synthetic) CVs.

Because we generated the CV from a CandidateProfile, we know every claim and
which section it belongs in. That lets us attribute an error to a stage:

  parse_recall     claim text is anywhere in the extracted text
  classify_recall  claim text is in the section it belongs to
  field accuracy   email / phone / skills parsed into structured fields

A claim that is parsed but not classified is a classification failure; a
claim that is not parsed is an extraction failure. Neither is an evaluation
failure, and the reference scorer never gets blamed for either.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from phoenix.generator.profile import CandidateProfile

from .reference_ats import PipelineTrace


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def expected_claims(profile: CandidateProfile) -> list[tuple[str, str]]:
    """(section, claim text) for every claim in the profile."""
    claims: list[tuple[str, str]] = [("SUMMARY", profile.summary)]
    claims += [("SKILLS", s) for s in profile.skills]
    for exp in profile.experience:
        claims += [("EXPERIENCE", exp.title), ("EXPERIENCE", exp.company)]
        claims += [("EXPERIENCE", b) for b in exp.bullets]
    for edu in profile.education:
        claims += [("EDUCATION", edu.degree), ("EDUCATION", edu.school)]
    return claims


@dataclass
class GroundTruthReport:
    total_claims: int
    parse_recall: float
    classify_recall: float
    parse_missing: list[str] = field(default_factory=list)
    misclassified: list[tuple[str, str]] = field(default_factory=list)  # (expected section, claim)
    email_ok: bool = False
    phone_ok: bool = False
    skills_recall: float = 0.0
    interleaved: list[tuple[str, str]] = field(default_factory=list)  # section pairs whose claims overlap in reading order

    @property
    def failing_stage(self) -> str | None:
        """Earliest stage at which information was lost, or None if all correct."""
        if self.parse_missing or self.interleaved:
            return "parse"
        if self.misclassified or self.skills_recall < 1.0 or not (self.email_ok and self.phone_ok):
            return "classify"
        return None


def score_against_truth(trace: PipelineTrace, profile: CandidateProfile) -> GroundTruthReport:
    raw = _norm(trace.parse.text)
    sections = {k: _norm(v) for k, v in trace.classify.classification.sections.items()}
    claims = expected_claims(profile)

    parse_missing: list[str] = []
    misclassified: list[tuple[str, str]] = []
    parsed = classified = 0
    spans: dict[str, list[int]] = {}
    for section, claim in claims:
        c = _norm(claim)
        pos = raw.find(c)
        if pos >= 0:
            if raw.count(c) == 1:  # ambiguous claims ("Python" also appears in the summary) can't be located
                lo, hi = spans.setdefault(section, [pos, pos + len(c)])
                spans[section] = [min(lo, pos), max(hi, pos + len(c))]
            parsed += 1
            if c in sections.get(section, ""):
                classified += 1
            else:
                misclassified.append((section, claim))
        else:
            parse_missing.append(claim)

    names = sorted(spans)
    interleaved = [
        (a, b) for i, a in enumerate(names) for b in names[i + 1:]
        if spans[a][0] < spans[b][1] and spans[b][0] < spans[a][1]
    ]

    fields = trace.classify.fields
    found_skills = {_norm(s) for s in fields.skills}
    want_skills = {_norm(s) for s in profile.skills}
    n = len(claims) or 1
    return GroundTruthReport(
        total_claims=len(claims),
        parse_recall=parsed / n,
        classify_recall=classified / n,
        parse_missing=parse_missing,
        misclassified=misclassified,
        email_ok=_norm(fields.email or "") == _norm(profile.email),
        phone_ok=_norm(fields.phone or "") == _norm(profile.phone),
        skills_recall=len(found_skills & want_skills) / (len(want_skills) or 1),
        interleaved=interleaved,
    )

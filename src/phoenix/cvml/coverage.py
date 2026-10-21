"""Transcription check: which words of a PDF are absent from a CVML source, and vice versa.

A word-level set comparison (case-folded, NFKC). It is a tripwire for dropped or invented text,
not proof of equivalence: word order and attribution are not checked.
"""
from __future__ import annotations

import re

from phoenix.evaluation.reference_ats import normalise_text

_TOKEN = re.compile(r"[a-z0-9][a-z0-9+#/]*(?:['.\-][a-z0-9+#/]+)*")


def tokens(text: str) -> set[str]:
    return set(_TOKEN.findall(normalise_text(text).lower()))


_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def _date(d) -> str:
    """ISO plus the 'Mon YYYY' spelling, so either rendering in a PDF is recognised."""
    if d is None:
        return ""
    return f"{d} {_MONTHS[d.month - 1]} {d.year}" if d.month else str(d)


def source_strings(profile) -> str:
    """Every string the profile carries, as the PDF would show it."""
    p = profile.person
    parts = [p.name, p.email, p.phone, p.location, p.headline, p.summary, *p.links]
    for e in profile.education:
        parts += [e.institution, e.degree, e.location, e.notes, _date(e.start), _date(e.end)]
    for g in profile.skills:
        parts += [g.category, *g.items]
    for x in profile.experience:
        parts += [x.organisation, x.role, x.location, _date(x.start), _date(x.end), *x.stack, *[c.text for c in x.claims]]
    for x in profile.projects:
        parts += [x.name, x.role, x.team, _date(x.start), _date(x.end), *x.stack, *[c.text for c in x.claims]]
    for x in profile.awards:
        parts += [x.title, x.issuer, x.detail, _date(x.date), _date(x.end), *[c.text for c in x.claims]]
    return "\n".join(s for s in parts if s)


def compare(profile, pdf_text: str) -> tuple[set[str], set[str]]:
    """(in PDF but not in CVML, in CVML but not in PDF)."""
    pdf, src = tokens(pdf_text), tokens(source_strings(profile))
    return pdf - src, src - pdf

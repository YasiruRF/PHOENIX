"""Neutral document model: the single description of "what the CV says" that every back end renders.

PDF, DOCX and the embedded JSON are all produced from `Document`, so they cannot disagree about content.
Every string here is visible text; the model has no field for anything a reader would not see.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from phoenix.cvml.ir import Award, Education, Experience, PartialDate, Project
from phoenix.cvml.tailor import Tailored

_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_HYPHENS = str.maketrans({"‐": "-", "‑": "-", " ": " "})

HEADINGS = {  # wording the reference ATS and common parsers recognise as section headers
    "summary": "Professional Summary",
    "education": "Education",
    "skills": "Technical Skills",
    "experience": "Professional Experience",
    "leadership": "Leadership & Community",
    "projects": "Projects",
    "awards": "Competitions & Awards",
}


def clean_text(text: str) -> str:
    """NFKC (folds ligatures and other compatibility characters) plus non-breaking hyphens/spaces to plain ones.

    The lab showed these characters defeat exact keyword matching; the renderer simply never emits them.
    """
    return unicodedata.normalize("NFKC", text).translate(_HYPHENS)


def fmt_date(d: PartialDate | None) -> str:
    if d is None:
        return ""
    return f"{_MONTHS[d.month - 1]} {d.year}" if d.month else str(d.year)


def fmt_range(start: PartialDate | None, end: PartialDate | None, current: bool, open_word: str) -> str:
    left = fmt_date(start)
    right = open_word if current else fmt_date(end)
    if left and right:
        return f"{left} – {right}"
    return left or right


@dataclass
class Entry:
    title: str
    dates: str = ""
    meta: str = ""                      # e.g. "Sri Lanka  ·  Revit, ANSYS Fluent"
    bullets: list[str] = field(default_factory=list)
    group: str | None = None            # sub-heading shown when it changes between entries


@dataclass
class Section:
    key: str
    heading: str
    paragraphs: list[str] = field(default_factory=list)            # summary
    skill_lines: list[tuple[str, str]] = field(default_factory=list)  # (category, "a, b, c")
    entries: list[Entry] = field(default_factory=list)


@dataclass
class Document:
    name: str
    headline: str
    contact: list[str]                  # lines
    sections: list[Section]
    title: str = ""

    def strings(self) -> list[str]:
        """Every visible string, in order. Used by the mirror check and by tests."""
        out = [self.name, self.headline, *self.contact]
        for s in self.sections:
            out.append(s.heading)
            out += s.paragraphs
            out += [f"{c}: {v}" for c, v in s.skill_lines]
            for e in s.entries:
                out += [x for x in (e.group, e.title, e.dates, e.meta, *e.bullets) if x]
        return [x for x in out if x]


def _entry_experience(e: Experience) -> Entry:
    meta = "  ·  ".join(x for x in (e.location, ", ".join(e.stack)) if x)
    return Entry(title=f"{e.role}, {e.organisation}", dates=fmt_range(e.start, e.end, e.current, "Present"),
                 meta=meta, bullets=[c.text for c in e.claims])


def _entry_project(p: Project) -> Entry:
    title = p.name + (f" ({p.team})" if p.team else "")
    if p.role:
        title += f", {p.role}"
    meta = ", ".join(p.stack)
    return Entry(title=title, dates=fmt_range(p.start, p.end, p.current, "Ongoing"), meta=meta,
                 bullets=[c.text for c in p.claims], group=p.group)


def _entry_award(a: Award) -> Entry:
    meta = "  ·  ".join(x for x in (a.issuer, a.detail) if x)
    return Entry(title=a.title, dates=fmt_range(a.date, a.end, a.current, "Ongoing"), meta=meta,
                 bullets=[c.text for c in a.claims])


def _entry_education(e: Education) -> Entry:
    title = f"{e.degree}, {e.institution}" if e.degree else e.institution
    meta = "  ·  ".join(x for x in (e.location, e.notes) if x)
    return Entry(title=title, dates=fmt_range(e.start, e.end, e.current, "Present"), meta=meta)


def build_document(t: Tailored) -> Document:
    p = t.profile
    person = p.person
    contact = [x for x in ("  |  ".join(y for y in (person.location, person.phone, person.email) if y),
                           "  |  ".join(person.links)) if x]
    sections: list[Section] = []
    for key in t.sections:
        sec = Section(key=key, heading=HEADINGS[key])
        if key == "summary" and person.summary:
            sec.paragraphs = [person.summary]
        elif key == "education":
            sec.entries = [_entry_education(e) for e in p.education]
        elif key == "skills":
            sec.skill_lines = [(g.category, ", ".join(g.items)) for g in p.skills]
        elif key == "experience":
            sec.entries = [_entry_experience(e) for e in p.experience if e.kind != "leadership"]
        elif key == "leadership":
            sec.entries = [_entry_experience(e) for e in p.experience if e.kind == "leadership"]
        elif key == "projects":
            sec.entries = [_entry_project(x) for x in p.projects]
        elif key == "awards":
            sec.entries = [_entry_award(a) for a in p.awards]
        if sec.paragraphs or sec.skill_lines or sec.entries:
            sections.append(sec)
    doc = Document(name=person.name, headline=person.headline or "", contact=contact, sections=sections,
                   title=f"{person.name} - CV")
    return _cleaned(doc)


def _cleaned(d: Document) -> Document:
    c = clean_text
    d.name, d.headline, d.title = c(d.name), c(d.headline), c(d.title)
    d.contact = [c(x) for x in d.contact]
    for s in d.sections:
        s.paragraphs = [c(x) for x in s.paragraphs]
        s.skill_lines = [(c(a), c(b)) for a, b in s.skill_lines]
        for e in s.entries:
            e.title, e.dates, e.meta = c(e.title), c(e.dates), c(e.meta)
            e.bullets = [c(x) for x in e.bullets]
            e.group = c(e.group) if e.group else None
    return d

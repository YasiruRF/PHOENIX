"""The PHOENIX score card: how well do machines read a document, and how well does its true content match a job?

Two separate numbers, on purpose:

READABILITY (0-100) depends only on the document. It cannot be raised by adding keywords, because it never looks at a job.
  fidelity     every visible line/bullet/heading is recovered intact            weight 0.35
  structure    each section is found and its content filed under it            weight 0.25
  fields       name, email, phone and each listed skill are extracted           weight 0.15
  agreement    independent extractors return near-identical text (if >1)       weight 0.15
  cleanliness  structural inspection: no image-only pages, symbol fonts, etc.  weight 0.10
Fidelity, structure and fields use the WORST extractor (a document is only as readable as the least capable parser it must
survive); weights of components that do not apply (e.g. agreement for a one-extractor format) are redistributed.

MATCH depends on the job and is bounded by the truth of your history:
  match        weighted keyword coverage after parsing (required x2, preferred x1), worst extractor
  match_ideal  the same coverage of the document's own words, i.e. with a perfect parser
  ceiling      the same coverage of your ENTIRE history, whatever this view shows
  absent       job keywords found nowhere in your history -- never add these unless true and evidenced
So match <= match_ideal <= ceiling. A gap between match and match_ideal is a parsing problem; a gap between match_ideal and
ceiling is a content-selection choice; and the distance from the ceiling to 100% is a fact about your history.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from statistics import mean

from phoenix.cvml.ir import Profile
from phoenix.cvml.render.model import Document
from phoenix.cvml.tailor import _keyword_in, _profile_texts
from phoenix.evaluation.reference_ats import (
    JobSpec, classify, evaluate, extract_fields, normalise_text,
)
from phoenix.pdfinspect.compare import InspectionReport, _similarity

WEIGHTS = {"fidelity": 0.35, "structure": 0.25, "fields": 0.15, "agreement": 0.15, "cleanliness": 0.10}
SECTION_KEY = {"summary": "SUMMARY", "education": "EDUCATION", "skills": "SKILLS", "experience": "EXPERIENCE",
               "leadership": "LEADERSHIP", "projects": "PROJECTS", "awards": "AWARDS"}
BANDS = [(95, "excellent"), (85, "good"), (70, "fair"), (0, "poor")]  # a reading aid, not a standard


def _collapse(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip().lower()


def band(score: float) -> str:
    return next(name for floor, name in BANDS if score >= floor)


@dataclass
class ExtractorScore:
    fidelity: float
    structure: float
    fields: float
    units_lost: list[str] = field(default_factory=list)
    misfiled: list[str] = field(default_factory=list)
    sections_found: list[str] = field(default_factory=list)
    match: float | None = None
    required_missing: list[str] = field(default_factory=list)


@dataclass
class ScoreCard:
    readability: float
    band: str
    components: dict[str, float | None]
    weights_used: dict[str, float]
    per_extractor: dict[str, ExtractorScore]
    normalised: bool
    match: float | None = None
    match_ideal: float | None = None
    ceiling: float | None = None
    absent: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _units(doc: Document) -> list[tuple[str | None, str]]:
    """(section key or None, visible text unit). Units are the lines a reader would recognise as one thing."""
    out: list[tuple[str | None, str]] = [(None, doc.name)]
    out += [(None, x) for x in (doc.headline, *doc.contact) if x]
    for s in doc.sections:
        out.append((s.key, s.heading))
        out += [(s.key, p) for p in s.paragraphs]
        out += [(s.key, f"{c}: {v}") for c, v in s.skill_lines]
        for e in s.entries:
            out += [(s.key, x) for x in (e.group, e.title, e.dates, e.meta, *e.bullets) if x]
    return out


def _skill_items(doc: Document) -> list[str]:
    items: list[str] = []
    for s in doc.sections:
        for _, v in s.skill_lines:
            items += [x.strip() for x in re.split(r",(?![^(]*\))", v) if x.strip()]
    return items


def _coverage(texts: str, job: JobSpec) -> float:
    total = 2 * len(job.required) + len(job.preferred)
    if not total:
        return 0.0
    got = 2 * sum(_keyword_in(k, texts) for k in job.required) + sum(_keyword_in(k, texts) for k in job.preferred)
    return got / total


def score_extraction(doc: Document, text: str, normalise: bool, job: JobSpec | None) -> ExtractorScore:
    # When the ATS normalises, it rewrites the text on purpose (e.g. an en dash becomes a hyphen). That is not a loss, so
    # the document's own lines are put through the same transformation before they are compared.
    prep = normalise_text if normalise else (lambda x: x)
    text = prep(text)
    flat = _collapse(text)
    units = [(k, prep(u)) for k, u in _units(doc)]
    headings = {s.key: prep(s.heading) for s in doc.sections}
    lost = [u for _, u in units if _collapse(u) not in flat]
    fidelity = 1 - len(lost) / len(units)

    cls = classify(text)
    filed, total, misfiled = 0, 0, []
    for key, unit in units:
        if key is None:
            continue
        total += 1
        section = _collapse(cls.sections.get(SECTION_KEY[key], ""))
        if _collapse(unit) in section or (unit == headings[key] and SECTION_KEY[key] in cls.sections):
            filed += 1
        else:
            misfiled.append(unit)
    structure = filed / total if total else 1.0

    fields = extract_fields(text, cls)
    checks: list[float] = []
    first_lines = _collapse(" ".join(text.splitlines()[:3]))
    checks.append(float(_collapse(doc.name) in first_lines))
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", " ".join(doc.contact))
    phone = re.search(r"\+?\d[\d\s().-]{7,}\d", " ".join(doc.contact))
    if email:
        checks.append(float(_collapse(fields.email or "") == _collapse(email.group(0))))
    if phone:
        checks.append(float(_collapse(fields.phone or "") == _collapse(phone.group(0))))
    wanted = {_collapse(prep(x)) for x in _skill_items(doc)}
    if wanted:
        checks.append(len(wanted & {_collapse(x) for x in fields.skills}) / len(wanted))

    match, req_missing = None, []
    if job:
        ev = evaluate(cls, job)
        match, req_missing = ev.score, ev.required_missing
    return ExtractorScore(round(fidelity, 4), round(structure, 4), round(mean(checks), 4), lost, misfiled,
                          list(cls.sections), match, req_missing)


def score_document(doc: Document, texts: dict[str, str], *, inspection: InspectionReport | None = None,
                   normalise: bool = False, job: JobSpec | None = None, source: Profile | None = None) -> ScoreCard:
    per = {name: score_extraction(doc, t, normalise, job) for name, t in texts.items()}
    comps: dict[str, float | None] = {
        "fidelity": min(p.fidelity for p in per.values()),
        "structure": min(p.structure for p in per.values()),
        "fields": min(p.fields for p in per.values()),
        "agreement": None, "cleanliness": None,
    }
    if len(texts) > 1:
        names = list(texts)
        pairs = [_similarity(texts[a], texts[b]) for i, a in enumerate(names) for b in names[i + 1:]]
        comps["agreement"] = round(min(pairs), 4)
    if inspection is not None:
        blockers = any(f.severity == "blocker" for f in inspection.findings)
        warnings = sum(f.severity == "warning" for f in inspection.findings)
        comps["cleanliness"] = 0.0 if blockers else max(0.0, 1 - 0.25 * warnings)

    used = {k: w for k, w in WEIGHTS.items() if comps[k] is not None}
    norm = sum(used.values())
    weights_used = {k: round(w / norm, 4) for k, w in used.items()}
    readability = round(100 * sum(weights_used[k] * comps[k] for k in weights_used), 2)

    card = ScoreCard(readability, band(readability), comps, weights_used, per, normalise)
    if job:
        card.match = round(min(p.match for p in per.values() if p.match is not None), 4)
        card.match_ideal = round(_coverage("\n".join(doc.strings()), job), 4)
        if source is not None:
            everything = "\n".join(t for _, t in _profile_texts(source))
            card.ceiling = round(_coverage(everything, job), 4)
            card.absent = [k for k in (*job.required, *job.preferred) if not _keyword_in(k, everything)]
    return card


def format_card(card: ScoreCard, title: str = "") -> str:
    lines = [f"{title}  READABILITY {card.readability:.1f}/100 ({card.band})" if title
             else f"READABILITY {card.readability:.1f}/100 ({card.band})"]
    for k in WEIGHTS:
        v = card.components[k]
        lines.append(f"  {k:12} " + ("n/a" if v is None else f"{v:.3f}") +
                     (f"   (weight {card.weights_used[k]:.2f})" if v is not None else ""))
    for name, p in card.per_extractor.items():
        extra = []
        if p.units_lost:
            extra.append(f"{len(p.units_lost)} line(s) not recovered intact")
        if p.misfiled:
            extra.append(f"{len(p.misfiled)} line(s) filed under the wrong section")
        lines.append(f"  [{name}] fidelity {p.fidelity:.3f} structure {p.structure:.3f} fields {p.fields:.3f}"
                     + (f"  <- {'; '.join(extra)}" if extra else ""))
    if card.match is not None:
        lines.append(f"  MATCH {card.match:.0%} after parsing | {card.match_ideal:.0%} with a perfect parser"
                     + (f" | {card.ceiling:.0%} ceiling from your whole history" if card.ceiling is not None else ""))
        if card.absent:
            lines.append(f"  not in your history at all (do not add unless true and evidenced): {card.absent}")
    return "\n".join(lines)

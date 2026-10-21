"""A small, transparent reference ATS used as a known baseline for differential testing.

Real ATS platforms are opaque. This reference implementation is deliberately
simple and fully inspectable so that Milestone 3 experiments have a ground
truth: when a variant's score changes, we can always say which stage changed
it, because we wrote every stage and each one records a trace.

Stages are kept separate on purpose (see docs/methodology.md):
  parse       -> raw text from one extractor
  classify    -> sections + structured fields (contact, skills, dates)
  evaluate    -> score classified content against a job spec

The scorer only checks keywords genuinely present in the candidate's own
text. It never injects, hides or fabricates keywords.
"""
from __future__ import annotations

import hashlib
import re
import time
import unicodedata
from dataclasses import asdict, dataclass, field

from phoenix.pdfinspect.extractors import EXTRACTORS

# Canonical section -> accepted header spellings (matched whole-line, case-insensitive).
SECTION_ALIASES: dict[str, list[str]] = {
    "SUMMARY": ["summary", "professional summary", "profile", "objective", "about me"],
    "SKILLS": ["skills", "technical skills", "core skills", "key skills", "competencies"],
    "EXPERIENCE": [
        "experience", "professional experience", "work experience",
        "employment", "employment history", "work history",
    ],
    "EDUCATION": ["education", "academic background", "qualifications"],
    "PROJECTS": ["projects", "personal projects", "selected projects"],
    "LEADERSHIP": ["leadership", "leadership & community", "leadership and community", "community"],
    "AWARDS": ["awards", "honors", "honours", "achievements", "competitions", "competitions & awards"],
}
# Sections a CV is expected to have; absence is reported as missing.
CORE_SECTIONS = ["SUMMARY", "SKILLS", "EXPERIENCE", "EDUCATION"]
# Back-compat alias.
SECTION_HEADERS = CORE_SECTIONS

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
DATE_RANGE_RE = re.compile(
    rf"((?:{MONTH}\s+)?\d{{4}}(?:-\d{{2}})?)\s*(?:–|—|-|to)\s*"
    rf"((?:{MONTH}\s+)?\d{{4}}(?:-\d{{2}})?|Present|Current|Ongoing)",
    re.IGNORECASE,
)
BULLET_RE = re.compile(r"^\s*[•\-*▪●]\s+")


# ---------------------------------------------------------------- text normalisation

_DASHES = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"), "-")


def normalise_text(text: str) -> str:
    """NFKC (folds ligatures, composes accents, NBSP -> space) plus dash folding.

    Off by default: the baseline ATS is deliberately naive. Turning it on is
    the 'fix' whose effect Milestone 3 measures.
    """
    return unicodedata.normalize("NFKC", text).translate(_DASHES)


# ---------------------------------------------------------------- data

@dataclass
class JobSpec:
    title: str
    required: list[str]
    preferred: list[str] = field(default_factory=list)


@dataclass
class ParseTrace:
    extractor: str
    text: str
    text_sha256: str
    word_count: int
    page_count: int
    seconds: float


@dataclass
class ClassificationResult:
    sections: dict[str, str]
    missing_sections: list[str] = field(default_factory=list)
    unsectioned_text: str = ""


@dataclass
class ExtractedFields:
    email: str | None
    phone: str | None
    skills: list[str]
    date_ranges: list[str]
    bullet_count: int


@dataclass
class ClassifyTrace:
    classification: ClassificationResult
    fields: ExtractedFields


@dataclass
class EvaluationResult:
    matched_keywords: list[str]
    missing_keywords: list[str]
    score: float  # keyword coverage in [0, 1]
    required_matched: list[str] = field(default_factory=list)
    required_missing: list[str] = field(default_factory=list)
    preferred_matched: list[str] = field(default_factory=list)
    preferred_missing: list[str] = field(default_factory=list)
    section_completeness: float = 1.0
    keyword_locations: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class PipelineTrace:
    pdf_path: str
    pdf_sha256: str
    job: JobSpec
    parse: ParseTrace
    classify: ClassifyTrace
    evaluate: EvaluationResult

    def to_dict(self) -> dict:
        d = asdict(self)
        d["parse"]["text"] = f"<{self.parse.word_count} words>"  # keep reports compact
        return d


# ---------------------------------------------------------------- stage 2: classify

def _normalise_header(line: str) -> str:
    return re.sub(r"[^a-z& ]", "", line.lower()).strip()


def _header_to_section(line: str) -> str | None:
    stripped = line.strip()
    if not stripped or len(stripped) > 40:
        return None
    norm = _normalise_header(stripped)
    for section, aliases in SECTION_ALIASES.items():
        if norm in aliases:
            return section
    # "ROBOTICS & EMBEDDED PROJECTS" style: all-caps line ending in a known keyword.
    if stripped.isupper():
        last = norm.split()[-1] if norm.split() else ""
        for section, aliases in SECTION_ALIASES.items():
            if last in {a.split()[-1] for a in aliases} and section in {"PROJECTS", "AWARDS"}:
                return section
        if norm.startswith("competitions"):
            return "AWARDS"
    return None


def classify(raw_text: str) -> ClassificationResult:
    """Split extracted text into named sections by locating header lines.

    Intentionally naive -- a real classifier would use layout and NLP cues --
    so that failures are attributable to extraction/layout quality rather than
    classifier sophistication. Repeated headers (e.g. two PROJECTS blocks)
    are concatenated into one section.
    """
    sections: dict[str, list[str]] = {}
    preamble: list[str] = []
    current: str | None = None
    for line in raw_text.splitlines():
        section = _header_to_section(line)
        if section:
            current = section
            sections.setdefault(section, [])
            continue
        (sections[current] if current else preamble).append(line)

    joined = {k: "\n".join(v).strip() for k, v in sections.items()}
    missing = [s for s in CORE_SECTIONS if s not in joined]
    return ClassificationResult(
        sections=joined, missing_sections=missing, unsectioned_text="\n".join(preamble).strip()
    )


def _split_skills(skills_text: str) -> list[str]:
    """Parse a skills section into individual skills.

    Handles 'Category: a, b, c' lines and wrapped continuation lines.
    """
    lines = [ln.strip() for ln in skills_text.splitlines() if ln.strip()]
    if lines and not any("," in ln or ":" in ln for ln in lines):
        return [re.sub(r"^[•\-*▪●]\s*", "", ln).strip(" .;") for ln in lines]  # one skill per line
    merged: list[str] = []
    for line in skills_text.splitlines():
        line = line.strip()
        if not line:
            continue
        starts_new = bool(re.match(r"^[A-Z][\w &/+.-]{1,40}:\s", line))
        if merged and not starts_new:
            merged[-1] += " " + line
        else:
            merged.append(line)
    skills: list[str] = []
    for entry in merged:
        entry = re.sub(r"^[A-Z][\w &/+.-]{1,40}:\s*", "", entry)
        # split on commas not inside parentheses
        for part in re.split(r",(?![^(]*\))", entry):
            part = part.strip(" .;")
            if part:
                skills.append(part)
    return skills


def extract_fields(raw_text: str, classification: ClassificationResult) -> ExtractedFields:
    head = classification.unsectioned_text or raw_text[:600]
    email = EMAIL_RE.search(head) or EMAIL_RE.search(raw_text)
    phone = PHONE_RE.search(head)
    exp_text = "\n".join(
        classification.sections.get(s, "") for s in ("EXPERIENCE", "PROJECTS", "EDUCATION")
    )
    ranges = [f"{m.group(1)} – {m.group(2)}" for m in DATE_RANGE_RE.finditer(exp_text)]
    bullets = sum(1 for ln in exp_text.splitlines() if BULLET_RE.match(ln))
    return ExtractedFields(
        email=email.group(0) if email else None,
        phone=phone.group(0).strip() if phone else None,
        skills=_split_skills(classification.sections.get("SKILLS", "")),
        date_ranges=ranges,
        bullet_count=bullets,
    )


# ---------------------------------------------------------------- stage 3: evaluate

def _keyword_in(kw: str, text: str) -> bool:
    # word-boundary match so "Go" does not match "Google" and "C" does not match "CAD".
    pattern = rf"(?<![\w+#]){re.escape(kw.lower())}(?![\w+#])"
    return re.search(pattern, text.lower()) is not None


def evaluate(
    classification: ClassificationResult,
    job_keywords: list[str] | JobSpec,
) -> EvaluationResult:
    """Score truthful keyword coverage of the candidate's own classified text.

    Accepts a plain keyword list (all treated as required) or a JobSpec.
    Required keywords carry weight 2, preferred weight 1. `score` is the
    weighted coverage. A low score means the candidate's real content lacks
    the keyword, or it was lost/misfiled earlier -- the pipeline trace and
    ground-truth comparison tell those apart.
    """
    if isinstance(job_keywords, JobSpec):
        required, preferred = job_keywords.required, job_keywords.preferred
    else:
        required, preferred = list(job_keywords), []

    haystack = "\n".join(classification.sections.values())
    locations: dict[str, list[str]] = {}
    for kw in [*required, *preferred]:
        locations[kw] = [name for name, txt in classification.sections.items() if _keyword_in(kw, txt)]

    req_hit = [k for k in required if _keyword_in(k, haystack)]
    pref_hit = [k for k in preferred if _keyword_in(k, haystack)]
    total_w = 2 * len(required) + len(preferred)
    got_w = 2 * len(req_hit) + len(pref_hit)
    score = got_w / total_w if total_w else 0.0

    all_kw = [*required, *preferred]
    matched = [k for k in all_kw if k in req_hit or k in pref_hit]
    completeness = 1 - len(classification.missing_sections) / len(CORE_SECTIONS)
    return EvaluationResult(
        matched_keywords=matched,
        missing_keywords=[k for k in all_kw if k not in matched],
        score=score,
        required_matched=req_hit,
        required_missing=[k for k in required if k not in req_hit],
        preferred_matched=pref_hit,
        preferred_missing=[k for k in preferred if k not in pref_hit],
        section_completeness=completeness,
        keyword_locations=locations,
    )


# ---------------------------------------------------------------- pipeline

class ReferenceATS:
    """parse -> classify -> evaluate, with every stage's output retained."""

    VERSION = "0.3.1"

    def __init__(self, extractor: str = "pymupdf", normalise: bool = False) -> None:
        if extractor not in EXTRACTORS:
            raise ValueError(f"unknown extractor {extractor!r}; choose from {sorted(EXTRACTORS)}")
        self.extractor = extractor
        self.normalise = normalise

    @property
    def name(self) -> str:
        return f"reference_ats[{self.extractor}{'+nfkc' if self.normalise else ''}]"

    def parse(self, pdf_path: str) -> ParseTrace:
        t0 = time.perf_counter()
        result = EXTRACTORS[self.extractor](pdf_path)
        text = normalise_text(result.text) if self.normalise else result.text
        return ParseTrace(
            extractor=self.extractor,
            text=text,
            text_sha256=hashlib.sha256(text.encode()).hexdigest(),
            word_count=len(text.split()),
            page_count=result.page_count,
            seconds=time.perf_counter() - t0,
        )

    def run(self, pdf_path: str, job: JobSpec) -> PipelineTrace:
        with open(pdf_path, "rb") as fh:
            pdf_hash = hashlib.sha256(fh.read()).hexdigest()
        parsed = self.parse(pdf_path)
        classification = classify(parsed.text)
        fields = extract_fields(parsed.text, classification)
        evaluation = evaluate(classification, job)
        return PipelineTrace(
            pdf_path=pdf_path,
            pdf_sha256=pdf_hash,
            job=job,
            parse=parsed,
            classify=ClassifyTrace(classification, fields),
            evaluate=evaluation,
        )

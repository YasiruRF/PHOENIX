"""Iterative optimiser: search for the presentation that machines read best, and for which of your own true content to
show, against the lab's score card.

What it may change (and nothing else):
  * PRESENTATION: style, heading wording (only vocabularies the reference ATS recognises) and PDF font size (never below
    8.2pt, never past the page budget). Score: READABILITY, which ignores the job entirely.
  * CONTENT SELECTION: which of your existing claims/skill groups a view shows. Each step adds one existing item that
    raises job coverage, re-renders, and keeps the page budget. These are SUGGESTIONS: the source file is never edited,
    and nothing is ever added, reworded or invented. `verify_tailoring` still gates every simulated profile.
It stops as soon as the target is met, nothing improves, or the budget is spent; it does not run to "perfect".
"""
from __future__ import annotations

import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path

from phoenix.cvml.ir import Profile
from phoenix.cvml.render.model import Document, build_document
from phoenix.cvml.render.pdf import fit_pdf, render_pdf
from phoenix.cvml.render.styles import HEADING_SETS, STYLES
from phoenix.cvml.tailor import Tailored, _keyword_in, applies, tailor
from phoenix.evaluation.reference_ats import JobSpec
from phoenix.pdfinspect.compare import inspect
from phoenix.pdfinspect.extractors import EXTRACTORS
from phoenix.scoring.scorecard import ScoreCard, _coverage, score_document

MIN_FONT = 8.2
EPS = 0.05  # readability points that count as an improvement


@dataclass(frozen=True)
class Config:
    style: str = "classic"
    headings: str = "standard"
    font_delta: float = 0.0  # points below the style's base size

    def describe(self) -> str:
        return f"style={self.style} headings={self.headings} font=-{self.font_delta:g}pt"


@dataclass
class Trial:
    config: Config
    readability: float
    pages: int
    feasible: bool
    note: str = ""


@dataclass
class Addition:
    what: str            # human description
    keywords: list[str]  # job keywords this brings in
    gain: float          # increase in match_ideal
    match_after: float
    pages: int


@dataclass
class OptimiseResult:
    best: Config
    best_card: ScoreCard
    baseline_readability: float
    trials: list[Trial] = field(default_factory=list)
    stop_reason: str = ""
    additions: list[Addition] = field(default_factory=list)
    content_stop_reason: str = ""
    match_before: float | None = None
    match_after: float | None = None
    ceiling: float | None = None


def _pages(path: str) -> int:
    import pymupdf
    return pymupdf.open(path).page_count


def _evaluate(t: Tailored, source: Profile, cfg: Config, job: JobSpec | None, max_pages: int | None,
              normalise: bool) -> tuple[ScoreCard, int, Document]:
    doc = build_document(t, cfg.headings)
    st = STYLES[cfg.style]
    size = round(st.base_size - cfg.font_delta, 2)
    with tempfile.TemporaryDirectory() as td:
        path = str(Path(td) / "t.pdf")
        render_pdf(doc, path, style=st, font_size=size)
        pages = _pages(path)
        texts = {n: fn(path).text for n, fn in EXTRACTORS.items()}
        card = score_document(doc, texts, inspection=inspect(path), normalise=normalise, job=job, source=source)
    return card, pages, doc


def _effective_font(cfg: Config) -> float:
    return STYLES[cfg.style].base_size - cfg.font_delta


def _distance(cfg: Config) -> int:
    default = Config()
    return (cfg.style != default.style) + (cfg.headings != default.headings) + (cfg.font_delta != default.font_delta)


def better(a: Trial, b: Trial) -> bool:
    """Is trial `a` better than `b`? Feasible beats infeasible; then clearly higher readability; when readability is
    effectively tied, a larger font wins (kinder to human readers), then fewer departures from the defaults."""
    if a.feasible != b.feasible:
        return a.feasible
    if abs(a.readability - b.readability) > EPS:
        return a.readability > b.readability
    fa, fb = _effective_font(a.config), _effective_font(b.config)
    if abs(fa - fb) > 1e-9:
        return fa > fb
    return _distance(a.config) < _distance(b.config)


def _values(cfg: Config) -> list[tuple[str, list]]:
    base = STYLES[cfg.style].base_size
    deltas = [d for d in (0.0, 0.4, 0.8, 1.2) if base - d >= MIN_FONT - 1e-9]
    return [("font_delta", deltas), ("headings", list(HEADING_SETS)), ("style", list(STYLES))]


def optimise_presentation(t: Tailored, source: Profile, job: JobSpec | None = None, *, target: float = 99.0,
                          budget: int = 60, max_pages: int | None = None, mode: str = "climb",
                          normalise: bool = False) -> OptimiseResult:
    if budget < 1:
        raise ValueError("budget must be at least 1")
    cache: dict[Config, tuple[ScoreCard, int]] = {}
    trials: list[Trial] = []

    def trial(cfg: Config) -> Trial | None:
        if cfg in cache:
            return None
        if len(trials) >= budget:
            return None
        card, pages, _ = _evaluate(t, source, cfg, job, max_pages, normalise)
        cache[cfg] = (card, pages)
        ok = max_pages is None or pages <= max_pages
        tr = Trial(cfg, card.readability, pages, ok, "" if ok else f"{pages} pages > budget {max_pages}")
        trials.append(tr)
        return tr

    start = Config()
    first = trial(start)
    best_cfg = start
    best = first
    reason = ""
    if mode == "grid":
        for st in STYLES:
            for hs in HEADING_SETS:
                for d in dict(_values(Config(style=st)))["font_delta"]:
                    cfg = Config(st, hs, d)
                    tr = trial(cfg)
                    if tr and better(tr, best):
                        best_cfg, best = cfg, tr
        reason = "grid exhausted" if len(trials) < budget else "budget exhausted"
    else:
        while True:
            if best.feasible and best.readability >= target and _distance(best_cfg) <= 1:
                reason = f"target {target:g} reached"
                break
            improved = False
            for dim, values in _values(best_cfg):
                for v in values:
                    cfg = replace(best_cfg, **{dim: v})
                    if dim == "style":
                        cfg = replace(cfg, font_delta=0.0)  # font offsets are relative to a style's own base size
                    tr = trial(cfg)
                    if tr and better(tr, best):
                        best_cfg, best, improved = cfg, tr, True
            if not improved:
                reason = "no variant improved readability (converged)"
                break
            if len(trials) >= budget:
                reason = "budget exhausted"
                break
    card, pages = cache[best_cfg]
    return OptimiseResult(best_cfg, card, first.readability, trials, reason)


# ---------------------------------------------------------------- content selection (suggestions only)

def _candidates(source: Profile, t: Tailored):
    """Existing content the view currently hides, as (label, apply(profile_copy))."""
    shown_claims = {c.text for grp in (t.profile.experience, t.profile.projects, t.profile.awards)
                    for it in grp for c in it.claims}
    shown_groups = {g.category for g in t.profile.skills}
    out = []
    for g in source.skills:
        if g.category not in shown_groups:
            out.append((f"skills block {g.category!r}", ("skills", g.category, None)))
    for kind, items in (("experience", source.experience), ("project", source.projects), ("award", source.awards)):
        for it in items:
            name = getattr(it, "organisation", None) or getattr(it, "name", None) or it.title
            for c in it.claims:
                if c.text not in shown_claims:
                    out.append((f"{kind} {name!r}: {c.text[:70]}", (kind, name, c.text)))
    return out


def _with_tag(profile: Profile, spec: tuple, tag: str) -> Profile:
    p = profile.model_copy(deep=True)
    kind, name, text = spec
    if kind == "skills":
        for g in p.skills:
            if g.category == name and not applies(g.tags, [tag]):
                g.tags = [*g.tags, tag]
        return p
    items = {"experience": p.experience, "project": p.projects, "award": p.awards}[kind]
    for it in items:
        if (getattr(it, "organisation", None) or getattr(it, "name", None) or it.title) == name:
            if not applies(it.tags, [tag]):
                it.tags = [*it.tags, tag]
            for c in it.claims:
                if c.text == text and not applies(c.tags, [tag]):
                    c.tags = [*c.tags, tag]
    return p


def suggest_content(source: Profile, view: str, job: JobSpec, cfg: Config, *, target: float = 0.95,
                    max_pages: int = 2, max_additions: int = 10) -> tuple[list[Addition], str, float, float]:
    """Greedy: repeatedly add the one hidden claim/skill group with the largest job-coverage gain that still fits."""
    v = next(x for x in source.views if x.name == view)
    tag = v.tags[0]
    work = source
    t = tailor(work, view)
    before = _coverage("\n".join(build_document(t, cfg.headings).strings()), job)
    current = before
    adds: list[Addition] = []
    reason = ""
    rejected: set[str] = set()
    while len(adds) < max_additions:
        if current >= target:
            reason = f"target {target:.0%} reached"
            break
        best = None
        for label, spec in _candidates(source, t):
            if label in rejected:
                continue
            trial_profile = _with_tag(work, spec, tag)
            tt = tailor(trial_profile, view)
            doc = build_document(tt, cfg.headings)
            cov = _coverage("\n".join(doc.strings()), job)
            gain = cov - current
            if gain > 1e-9 and (best is None or gain > best[0] + 1e-12):
                best = (gain, label, trial_profile, tt, doc, cov)
        if best is None:
            reason = "no hidden content raises job coverage"
            break
        gain, label, trial_profile, tt, doc, cov = best
        with tempfile.TemporaryDirectory() as td:
            path = str(Path(td) / "t.pdf")
            fit = fit_pdf(doc, path, max_pages, style=cfg.style)
        if not fit.fits:
            rejected.add(label)  # would overflow the page budget; try the next best
            continue
        old_text, new_text = ("\n".join(build_document(x, cfg.headings).strings()) for x in (t, tt))
        gained = [k for k in (*job.required, *job.preferred) if not _keyword_in(k, old_text) and _keyword_in(k, new_text)]
        adds.append(Addition(label, gained, round(gain, 4), round(cov, 4), fit.pages))
        work, t, current = trial_profile, tt, cov
    else:
        reason = "addition budget reached"
    return adds, reason, before, current

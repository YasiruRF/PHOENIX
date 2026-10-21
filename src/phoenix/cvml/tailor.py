"""Tailoring: choose, from a validated Profile, what a given audience (a `view`) sees.

Guarantees (checked by `verify_tailoring` on every call, and by the test suite):
  * every claim in the output exists, unchanged and with the same status, in the source;
  * nothing is added, reworded or strengthened -- the only authored text that changes is the headline and
    summary, and those come verbatim from the view block;
  * every inclusion and omission is logged with its reason.

Selection rule: content with no tags is shown in every view; tagged content is shown only in views that share at
least one tag with it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from phoenix.evaluation.reference_ats import JobSpec, _keyword_in

from .ir import Award, Claim, Experience, Profile, Project, SkillGroup


@dataclass
class Decision:
    action: Literal["include", "omit", "override", "reorder"]
    item: str
    reason: str


@dataclass
class Tailored:
    view: str
    profile: Profile
    sections: list[str]
    decisions: list[Decision] = field(default_factory=list)


def applies(item_tags: list[str], view_tags: list[str]) -> bool:
    return not item_tags or bool(set(item_tags) & set(view_tags))


def _why(tags: list[str], view_tags: list[str], shown: bool) -> str:
    if not tags:
        return "untagged: shown in every view"
    if shown:
        return f"tagged {tags} matches view tags {sorted(set(tags) & set(view_tags))}"
    return f"tagged {tags}, view tags are {view_tags}"


def _label(kind: str, name: str, text: str | None = None) -> str:
    return f"{kind} {name!r}" + (f" claim {text[:50]!r}" if text else "")


def tailor(profile: Profile, view_name: str) -> Tailored:
    views = {v.name: v for v in profile.views}
    if view_name not in views:
        raise KeyError(f"no view named {view_name!r}; available: {sorted(views) or 'none'}")
    view = views[view_name]
    out = Tailored(view=view_name, profile=profile.model_copy(deep=True), sections=list(view.sections))
    log = out.decisions.append

    def pick_claims(kind: str, name: str, claims: list[Claim]) -> list[Claim]:
        kept = []
        for c in claims:
            shown = applies(c.tags, view.tags)
            if not shown:
                log(Decision("omit", _label(kind, name, c.text), _why(c.tags, view.tags, False)))
            if shown:
                kept.append(c)
        return kept

    def pick_items(kind: str, items: list, namer) -> list:
        kept = []
        for it in items:
            name = namer(it)
            if not applies(it.tags, view.tags):
                log(Decision("omit", _label(kind, name), _why(it.tags, view.tags, False)))
                continue
            claims = getattr(it, "claims", None)
            if claims:
                new = pick_claims(kind, name, claims)
                if not new:
                    log(Decision("omit", _label(kind, name), "every claim is tagged for other views"))
                    continue
                it = it.model_copy(update={"claims": new})
            log(Decision("include", _label(kind, name), _why(it.tags, view.tags, True)))
            kept.append(it)
        return kept

    p = out.profile
    p.experience = pick_items("experience", p.experience, lambda e: e.organisation)
    p.projects = pick_items("project", p.projects, lambda x: x.name)
    p.awards = pick_items("award", p.awards, lambda a: a.title)
    p.skills = pick_items("skills", p.skills, lambda g: g.category)
    p.views = []
    if view.order:
        def rank(name: str) -> int:
            return next((i for i, e in enumerate(view.order) if name.startswith(e)), len(view.order))
        for attr, namer in (("experience", lambda e: e.organisation), ("projects", lambda x: x.name),
                            ("awards", lambda a: a.title)):
            items = getattr(p, attr)
            ordered = sorted(items, key=lambda it: rank(namer(it)))  # stable: ties keep source order
            if [id(i) for i in ordered] != [id(i) for i in items]:
                setattr(p, attr, ordered)
                log(Decision("reorder", attr, f"view {view_name!r} order puts {view.order} first"))
    if view.headline is not None:
        p.person = p.person.model_copy(update={"headline": view.headline})
        log(Decision("override", "person.headline", f"verbatim from view {view_name!r}"))
    if view.summary is not None:
        p.person = p.person.model_copy(update={"summary": view.summary})
        log(Decision("override", "person.summary", f"verbatim from view {view_name!r}"))

    verify_tailoring(profile, out.profile)
    return out


def verify_tailoring(source: Profile, result: Profile) -> None:
    """Raise if the result contains any claim, item or status that the source does not."""
    index: dict[tuple[str, str], list] = {}
    for grp in (source.experience, source.projects, source.awards):
        for i in grp:   # items may legitimately share every non-claim field, so keep all candidates per key
            index.setdefault((type(i).__name__, i.model_dump_json(exclude={"claims", "line"})), []).append(i)
    for grp in (result.experience, result.projects, result.awards):
        for item in grp:
            key = (type(item).__name__, item.model_dump_json(exclude={"claims", "line"}))
            if key not in index:
                raise RuntimeError(f"tailoring produced an item not in the source: {key[1][:80]}")
            for c in item.claims:
                if not any(s.text == c.text and s.status == c.status and s.evidence == c.evidence
                           for cand in index[key] for s in cand.claims):
                    raise RuntimeError(f"tailoring altered or invented a claim: {c.text[:80]!r}")
    src_groups = {g.category: g for g in source.skills}
    for g in result.skills:
        if g.category not in src_groups or g.items != src_groups[g.category].items:
            raise RuntimeError(f"tailoring altered a skill group: {g.category!r}")


# ---------------------------------------------------------------- job report

@dataclass
class Suggestion:
    item: str
    text: str
    keywords: list[str]
    hint: str


@dataclass
class JobReport:
    covered: list[str]                 # job keywords the tailored CV already contains
    available: list[Suggestion]        # true content in your source that this view omitted
    absent: list[str]                  # job keywords that appear nowhere in your source: do not add


def _profile_texts(p: Profile) -> list[tuple[str, str]]:
    texts: list[tuple[str, str]] = []
    if p.person.summary:
        texts.append(("summary", p.person.summary))
    for g in p.skills:
        texts += [(f"skills {g.category!r}", s) for s in g.items]
    for kind, items in (("experience", p.experience), ("project", p.projects), ("award", p.awards)):
        for it in items:
            name = getattr(it, "organisation", None) or getattr(it, "name", None) or it.title
            texts += [(_label(kind, name), s) for s in getattr(it, "stack", [])]
            texts += [(_label(kind, name, c.text), c.text) for c in it.claims]
    return texts


def job_report(source: Profile, tailored: Tailored, job: JobSpec) -> JobReport:
    wanted = [*job.required, *job.preferred]
    have = " \n".join(t for _, t in _profile_texts(tailored.profile))
    covered = [k for k in wanted if _keyword_in(k, have)]
    all_source = " \n".join(t for _, t in _profile_texts(source))
    absent = [k for k in wanted if not _keyword_in(k, all_source)]

    view = next(v for v in source.views if v.name == tailored.view)
    shown_claims = {c.text for it in (*tailored.profile.experience, *tailored.profile.projects, *tailored.profile.awards)
                    for c in it.claims}
    suggestions: list[Suggestion] = []
    for kind, items in (("experience", source.experience), ("project", source.projects), ("award", source.awards)):
        for it in items:
            name = getattr(it, "organisation", None) or getattr(it, "name", None) or it.title
            for c in it.claims:
                if c.text in shown_claims:
                    continue
                hits = [k for k in wanted if k not in covered and _keyword_in(k, c.text)]
                if hits:
                    other = c.tags or it.tags
                    suggestions.append(Suggestion(
                        _label(kind, name), c.text, hits,
                        f"true content currently shown only to {other}; add one of {view.tags} to its "
                        "`tagged(...)` if you want it in this view"))
    shown_groups = {g.category for g in tailored.profile.skills}
    for g in source.skills:
        if g.category in shown_groups:
            continue
        hits = [k for k in wanted if k not in covered and any(_keyword_in(k, item) for item in g.items)]
        if hits:
            suggestions.append(Suggestion(
                _label("skills", g.category), ", ".join(g.items), hits,
                f"true content currently shown only to {g.tags}; add one of {view.tags} to its "
                "`tags` if you want it in this view"))
    return JobReport(covered=covered, available=suggestions, absent=absent)

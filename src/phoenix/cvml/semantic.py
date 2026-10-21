"""Semantic analysis: raw block tree -> typed Profile + diagnostics.

Rules (codes are stable; tests assert on them):
  E001/E002  exactly one `person` block
  E060       required field missing        E061  block needs a title
  E070       unknown field                 E071  field has the wrong type
  E072       duplicate field               E080  claims not allowed in this block
  E010       start after end               E011  impossible month
  W012       overlapping periods of two `work` experiences
  W013       experience or education entry with no start date
  E020       duplicate claim text that could appear together in one view
  E031       `verified` claim without evidence
  W032       quantified (numeric) claim without evidence
  E040       claim `uses` a skill that is not declared in a `skills` block
  E073       field value not in its allowed set (experience `kind`)
  E101-E106  structured claims: unknown verb / missing `what` / unknown slot / wrong slot type / bad tense / duplicate slot
  E090       duplicate view name         E092  unknown section in a view
  W093       view tag matches nothing    W094  tagged content that no view can show
  W095       view `order` entry matches no item

A claim's status is copied from the source and never changed.
"""
from __future__ import annotations

import re
from datetime import date

from .compose import SLOTS, ComposeError, compose, lookup_verb
from .ir import (
    SECTIONS, Award, Claim, Diagnostic, Education, Experience, PartialDate, Person, Profile, Project, SkillGroup,
    Status, View,
)
from .parser import SUPPORTED_VERSIONS, RawBlock, RawClaim, RawDocument, RawValue

# kind -> {field: (type, required)}   types: string | date | enddate | list
SPEC: dict[str, dict[str, tuple[str, bool]]] = {
    "person": {"name": ("string", True), "email": ("string", True), "phone": ("string", False),
               "location": ("string", False), "headline": ("string", False), "summary": ("string", False),
               "links": ("list", False)},
    "education": {"degree": ("string", False), "start": ("date", False), "end": ("enddate", False),
                  "location": ("string", False), "notes": ("string", False)},
    "experience": {"role": ("string", True), "start": ("date", False), "end": ("enddate", False),
                   "location": ("string", False), "stack": ("list", False), "kind": ("string", False),
                   "tags": ("list", False)},
    "project": {"role": ("string", False), "start": ("date", False), "end": ("enddate", False),
                "link": ("string", False), "stack": ("list", False), "team": ("string", False),
                "group": ("string", False), "tags": ("list", False)},
    "skills": {"items": ("list", True), "tags": ("list", False)},
    "award": {"issuer": ("string", False), "date": ("date", False), "end": ("enddate", False),
              "detail": ("string", False), "tags": ("list", False)},
    "view": {"tags": ("list", True), "headline": ("string", False), "summary": ("string", False),
             "sections": ("list", False), "order": ("list", False)},
}
KINDS = {"work", "volunteer", "leadership"}
TITLE_REQUIRED = {"education", "experience", "project", "skills", "award", "view"}
CLAIMS_ALLOWED = {"experience", "project", "award"}
FAR_FUTURE = date(9999, 12, 31)


class _Ctx:
    def __init__(self) -> None:
        self.diags: list[Diagnostic] = []

    def err(self, code: str, msg: str, line: int, col: int) -> None:
        self.diags.append(Diagnostic(severity="error", code=code, message=msg, line=line, col=col))

    def warn(self, code: str, msg: str, line: int, col: int) -> None:
        self.diags.append(Diagnostic(severity="warning", code=code, message=msg, line=line, col=col))


def _check_block(b: RawBlock, ctx: _Ctx) -> dict[str, RawValue]:
    spec = SPEC[b.kind]
    if b.kind in TITLE_REQUIRED and not b.title:
        ctx.err("E061", f"`{b.kind}` block needs a title string", b.line, b.col)
    for name, line, col in b.duplicate_fields:
        ctx.err("E072", f"duplicate field `{name}`", line, col)
    if b.claims and b.kind not in CLAIMS_ALLOWED:
        ctx.err("E080", f"`{b.kind}` blocks cannot contain claims", b.claims[0].line, b.claims[0].col)
    ok: dict[str, RawValue] = {}
    for name, v in b.fields.items():
        if name not in spec:
            near = ", ".join(sorted(spec))
            ctx.err("E070", f"unknown field `{name}` in `{b.kind}` (allowed: {near})", v.line, v.col)
            continue
        ftype = spec[name][0]
        allowed = {"string": {"string"}, "date": {"date"}, "enddate": {"date", "present"}, "list": {"list"}}[ftype]
        if v.kind not in allowed:
            ctx.err("E071", f"field `{name}` expects {'/'.join(sorted(allowed))}, got {v.kind}", v.line, v.col)
            continue
        if v.kind == "date" and v.data.month is not None and not 1 <= v.data.month <= 12:
            ctx.err("E011", f"month {v.data.month} is not valid in `{name}`", v.line, v.col)
            continue
        if b.kind == "experience" and name == "kind" and v.data not in KINDS:
            ctx.err("E073", f"`kind` must be one of {sorted(KINDS)}, got {v.data!r}", v.line, v.col)
            continue
        if b.kind == "view" and name == "sections":
            bad = [x for x in v.data if x not in SECTIONS]
            if bad:
                ctx.err("E092", f"unknown section(s) {bad} (allowed: {list(SECTIONS)})", v.line, v.col)
                continue
        ok[name] = v
    for name, (_, required) in spec.items():
        if required and name not in b.fields:
            ctx.err("E060", f"`{b.kind}` block is missing required field `{name}`", b.line, b.col)
    return ok


def _s(f: dict[str, RawValue], k: str) -> str | None:
    return f[k].data if k in f and f[k].kind == "string" else None


def _d(f: dict[str, RawValue], k: str) -> PartialDate | None:
    return f[k].data if k in f and f[k].kind == "date" else None


def _cur(f: dict[str, RawValue]) -> bool:
    return "end" in f and f["end"].kind == "present"


def _list(f: dict[str, RawValue], k: str) -> list[str]:
    return f[k].data if k in f and f[k].kind == "list" else []


def _compose_claim(c: RawClaim, tense: str, ctx: _Ctx) -> tuple[str, str, dict] | None:
    """Validate a structured claim and turn it into (text, canonical verb, slots); None if it has errors."""
    comp = c.composed
    start = len(ctx.diags)
    try:
        verb = lookup_verb(comp.verb)
    except ComposeError as e:
        ctx.err(e.code, e.message, comp.line, comp.col)
        return None
    slots: dict = {}
    for sl in comp.slots:
        if sl.name in slots:
            ctx.err("E106", f"duplicate slot `{sl.name}`", sl.line, sl.col)
            continue
        if sl.name not in SLOTS:
            ctx.err("E103", f"unknown slot `{sl.name}` (allowed: {', '.join(SLOTS)})", sl.line, sl.col)
            continue
        want = SLOTS[sl.name][0]
        if sl.kind != want:
            ctx.err("E104", f"slot `{sl.name}` expects a {want}, got a {sl.kind}", sl.line, sl.col)
            continue
        slots[sl.name] = sl.data
    if not str(slots.get("what", "")).strip() and not any(d.code in ("E103", "E104", "E106") for d in ctx.diags[start:]):
        ctx.err("E102", "a structured claim needs a non-empty `what` slot", comp.line, comp.col)
    if len(ctx.diags) > start:
        return None
    try:
        return compose(verb.lemma, slots, tense), verb.lemma, slots  # type: ignore[arg-type]
    except ComposeError as e:
        ctx.err(e.code, e.message, comp.line, comp.col)
        return None


def _claims(b: RawBlock, ctx: _Ctx) -> list[Claim]:
    ongoing = b.kind in ("experience", "project") and "end" in b.fields and b.fields["end"].kind == "present"
    tense = "present" if ongoing else "past"
    out = []
    for c in b.claims:
        verb, slots = None, {}
        if c.composed is not None:
            made = _compose_claim(c, tense, ctx)
            if made is None:
                continue
            text, verb, slots = made
        else:
            text = c.text or ""
        if c.status is Status.VERIFIED and not c.evidence:
            ctx.err("E031", "claim is marked `verified` but has no evidence(...)", c.line, c.col)
        if re.search(r"\d", text) and not c.evidence:
            ctx.warn("W032", "quantified claim has no evidence(...)", c.line, c.col)
        out.append(Claim(text=text, verb=verb, slots=slots, status=c.status, evidence=c.evidence, uses=c.uses,
                         tags=c.tags, line=c.line))
    return out


def _order(start: PartialDate | None, end: PartialDate | None, b: RawBlock, ctx: _Ctx) -> None:
    if start and end and start.start_of() > end.end_of():
        ctx.err("E010", f"start {start} is after end {end}", b.line, b.col)


def _together(a: list[str], b: list[str]) -> bool:
    """Could two pieces of tagged content appear in the same view? Untagged content appears in every view."""
    return not a or not b or bool(set(a) & set(b))


def analyse(doc: RawDocument, lint: bool = True) -> tuple[Profile | None, list[Diagnostic]]:
    ctx = _Ctx()
    if doc.version is not None and doc.version not in SUPPORTED_VERSIONS:
        ctx.err("E003", f"unsupported CVML version {doc.version} (this tool reads 0.1 to 0.3)", doc.version_line, 1)

    persons = [b for b in doc.blocks if b.kind == "person"]
    if not persons:
        ctx.err("E001", "a `person` block is required", 1, 1)
    for extra in persons[1:]:
        ctx.err("E002", "only one `person` block is allowed", extra.line, extra.col)

    person: Person | None = None
    education: list[Education] = []
    experience: list[Experience] = []
    projects: list[Project] = []
    skills: list[SkillGroup] = []
    awards: list[Award] = []
    views: list[View] = []

    for b in doc.blocks:
        f = _check_block(b, ctx)
        if b.kind == "person" and b is persons[0] and {"name", "email"} <= f.keys():
            person = Person(name=_s(f, "name"), email=_s(f, "email"), phone=_s(f, "phone"),
                            location=_s(f, "location"), headline=_s(f, "headline"), summary=_s(f, "summary"),
                            links=f["links"].data if "links" in f else [])
        elif b.kind == "education" and b.title:
            end = _d(f, "end"); _order(_d(f, "start"), end, b, ctx)
            education.append(Education(institution=b.title, degree=_s(f, "degree"), start=_d(f, "start"),
                                       end=end, current=_cur(f), location=_s(f, "location"), notes=_s(f, "notes"), line=b.line))
        elif b.kind == "experience" and b.title and "role" in f:
            end = _d(f, "end"); _order(_d(f, "start"), end, b, ctx)
            experience.append(Experience(organisation=b.title, role=_s(f, "role"), start=_d(f, "start"), end=end,
                                         current=_cur(f), location=_s(f, "location"), stack=_list(f, "stack"),
                                         kind=_s(f, "kind") or "work", tags=_list(f, "tags"),
                                         claims=_claims(b, ctx), line=b.line))
        elif b.kind == "project" and b.title:
            end = _d(f, "end"); _order(_d(f, "start"), end, b, ctx)
            projects.append(Project(name=b.title, role=_s(f, "role"), start=_d(f, "start"), end=end, current=_cur(f),
                                    link=_s(f, "link"), stack=_list(f, "stack"), team=_s(f, "team"),
                                    group=_s(f, "group"), tags=_list(f, "tags"), claims=_claims(b, ctx), line=b.line))
        elif b.kind == "skills" and b.title and "items" in f:
            skills.append(SkillGroup(category=b.title, items=f["items"].data, tags=_list(f, "tags")))
        elif b.kind == "award" and b.title:
            end = _d(f, "end"); _order(_d(f, "date"), end, b, ctx)
            awards.append(Award(title=b.title, issuer=_s(f, "issuer"), date=_d(f, "date"), end=end, current=_cur(f),
                                detail=_s(f, "detail"), tags=_list(f, "tags"),
                                claims=_claims(b, ctx), line=b.line))
        elif b.kind == "view" and b.title and "tags" in f:
            if any(v.name == b.title for v in views):
                ctx.err("E090", f"duplicate view name {b.title!r}", b.line, b.col)
            else:
                views.append(View(name=b.title, tags=f["tags"].data, headline=_s(f, "headline"),
                                  summary=_s(f, "summary"),
                                  sections=f["sections"].data if "sections" in f else list(SECTIONS),
                                  order=_list(f, "order"), line=b.line))

    # cross-block rules
    declared = {s.lower() for g in skills for s in g.items}
    seen: dict[str, list[tuple[Claim, list[str]]]] = {}
    for block in (*experience, *projects, *awards):
        for c in block.claims:
            key = re.sub(r"\s+", " ", c.text).strip().lower()
            for earlier, earlier_item_tags in seen.get(key, []):
                # a claim is visible only if its item AND the claim itself apply to the view
                if _together(earlier.tags, c.tags) and _together(earlier_item_tags, block.tags):
                    ctx.err("E020", f"duplicate claim (first at line {earlier.line}); give the copies "
                                    "different `tagged(...)` audiences if both are intended", c.line, 1)
                    break
            seen.setdefault(key, []).append((c, block.tags))
            for u in c.uses:
                if u.lower() not in declared:
                    ctx.err("E040", f"claim uses skill {u!r} which is not declared in any `skills` block", c.line, 1)

    dated = sorted((e for e in experience if e.kind == "work" and e.start), key=lambda e: e.start.start_of())
    for i, a in enumerate(dated):
        a_end = a.end.end_of() if a.end and not a.current else FAR_FUTURE
        for b in dated[i + 1:]:
            if b.start.start_of() <= a_end and _together(a.tags, b.tags):
                ctx.warn("W012", f"experience periods overlap: {a.organisation!r} and {b.organisation!r}", b.line, 1)

    if views:
        view_tags = {t for v in views for t in v.tags}
        used: set[str] = set()
        tagged: list[tuple[list[str], int, str]] = []  # (tags, line, label)
        for kind, items in (("experience", experience), ("project", projects), ("award", awards)):
            for it in items:
                name = getattr(it, "organisation", None) or getattr(it, "name", None) or it.title
                if it.tags:
                    tagged.append((it.tags, it.line, f"{kind} {name!r}"))
                tagged += [(c.tags, c.line, f"claim {c.text[:40]!r}") for c in it.claims if c.tags]
        tagged += [(g.tags, 1, f"skills {g.category!r}") for g in skills if g.tags]
        for tags, line, label in tagged:
            used.update(tags)
            if not set(tags) & view_tags:
                ctx.warn("W094", f"{label} is tagged {tags} but no view includes any of those tags, "
                                 "so it never appears", line, 1)
        names = [getattr(i, "organisation", None) or getattr(i, "name", None) or i.title
                 for i in (*experience, *projects, *awards)]
        for v in views:
            for entry in v.order:
                if not any(n.startswith(entry) for n in names):
                    ctx.warn("W095", f"view {v.name!r} order entry {entry!r} matches no experience, project or award",
                             v.line, 1)
            for t in v.tags:
                if t not in used:
                    ctx.warn("W093", f"view {v.name!r} tag {t!r} matches no tagged content", v.line, 1)

    has_errors = any(d.severity == "error" for d in ctx.diags)
    if has_errors or person is None:
        return None, ctx.diags
    profile = Profile(person=person, education=education, experience=experience, projects=projects,
                      skills=skills, awards=awards, views=views)
    if lint:
        from .lint import lint_profile
        ctx.diags.extend(lint_profile(profile))
    return profile, ctx.diags

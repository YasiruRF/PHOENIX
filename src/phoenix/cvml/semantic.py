"""Semantic analysis: raw block tree -> typed Profile + diagnostics.

Rules (codes are stable; tests assert on them):
  E001/E002  exactly one `person` block
  E060       required field missing        E061  block needs a title
  E070       unknown field                 E071  field has the wrong type
  E072       duplicate field               E080  claims not allowed in this block
  E010       start after end               E011  impossible month
  W012       overlapping experience periods
  E020       duplicate claim text
  E031       `verified` claim without evidence
  W032       quantified (numeric) claim without evidence
  E040       claim `uses` a skill that is not declared in a `skills` block

A claim's status is copied from the source and never changed.
"""
from __future__ import annotations

import re
from datetime import date

from .ir import (
    Award, Claim, Diagnostic, Education, Experience, PartialDate, Person, Profile, Project, SkillGroup, Status,
)
from .parser import RawBlock, RawDocument, RawValue

# kind -> {field: (type, required)}   types: string | date | enddate | list
SPEC: dict[str, dict[str, tuple[str, bool]]] = {
    "person": {"name": ("string", True), "email": ("string", True), "phone": ("string", False),
               "location": ("string", False), "headline": ("string", False), "summary": ("string", False),
               "links": ("list", False)},
    "education": {"degree": ("string", False), "start": ("date", True), "end": ("enddate", False),
                  "location": ("string", False), "notes": ("string", False)},
    "experience": {"role": ("string", True), "start": ("date", True), "end": ("enddate", False),
                   "location": ("string", False), "stack": ("list", False)},
    "project": {"role": ("string", False), "start": ("date", False), "end": ("enddate", False),
                "link": ("string", False), "stack": ("list", False), "team": ("string", False)},
    "skills": {"items": ("list", True)},
    "award": {"issuer": ("string", False), "date": ("date", False), "end": ("enddate", False),
              "detail": ("string", False)},
}
TITLE_REQUIRED = {"education", "experience", "project", "skills", "award"}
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
        ok[name] = v
    for name, (_, required) in spec.items():
        if required and name not in b.fields:
            ctx.err("E060", f"`{b.kind}` block is missing required field `{name}`", b.line, b.col)
    return ok


def _s(f: dict[str, RawValue], k: str) -> str | None:
    return f[k].data if k in f and f[k].kind == "string" else None


def _d(f: dict[str, RawValue], k: str) -> PartialDate | None:
    return f[k].data if k in f and f[k].kind == "date" else None


def _list(f: dict[str, RawValue], k: str) -> list[str]:
    return f[k].data if k in f and f[k].kind == "list" else []


def _claims(b: RawBlock, ctx: _Ctx) -> list[Claim]:
    out = []
    for c in b.claims:
        if c.status is Status.VERIFIED and not c.evidence:
            ctx.err("E031", "claim is marked `verified` but has no evidence(...)", c.line, c.col)
        if re.search(r"\d", c.text) and not c.evidence:
            ctx.warn("W032", "quantified claim has no evidence(...)", c.line, c.col)
        out.append(Claim(text=c.text, status=c.status, evidence=c.evidence, uses=c.uses, line=c.line))
    return out


def _order(start: PartialDate | None, end: PartialDate | None, b: RawBlock, ctx: _Ctx) -> None:
    if start and end and start.start_of() > end.end_of():
        ctx.err("E010", f"start {start} is after end {end}", b.line, b.col)


def analyse(doc: RawDocument) -> tuple[Profile | None, list[Diagnostic]]:
    ctx = _Ctx()
    if doc.version is not None and doc.version != "0.1":
        ctx.err("E003", f"unsupported CVML version {doc.version} (this tool reads 0.1)", doc.version_line, 1)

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

    for b in doc.blocks:
        f = _check_block(b, ctx)
        if b.kind == "person" and b is persons[0] and {"name", "email"} <= f.keys():
            person = Person(name=_s(f, "name"), email=_s(f, "email"), phone=_s(f, "phone"),
                            location=_s(f, "location"), headline=_s(f, "headline"), summary=_s(f, "summary"),
                            links=f["links"].data if "links" in f else [])
        elif b.kind == "education" and b.title and "start" in f:
            end = _d(f, "end"); _order(_d(f, "start"), end, b, ctx)
            education.append(Education(institution=b.title, degree=_s(f, "degree"), start=_d(f, "start"),
                                       end=end, location=_s(f, "location"), notes=_s(f, "notes"), line=b.line))
        elif b.kind == "experience" and b.title and {"role", "start"} <= f.keys():
            end = _d(f, "end"); _order(_d(f, "start"), end, b, ctx)
            experience.append(Experience(organisation=b.title, role=_s(f, "role"), start=_d(f, "start"), end=end,
                                         location=_s(f, "location"), stack=_list(f, "stack"),
                                         claims=_claims(b, ctx), line=b.line))
        elif b.kind == "project" and b.title:
            end = _d(f, "end"); _order(_d(f, "start"), end, b, ctx)
            projects.append(Project(name=b.title, role=_s(f, "role"), start=_d(f, "start"), end=end,
                                    link=_s(f, "link"), stack=_list(f, "stack"), team=_s(f, "team"),
                                    claims=_claims(b, ctx), line=b.line))
        elif b.kind == "skills" and b.title and "items" in f:
            skills.append(SkillGroup(category=b.title, items=f["items"].data))
        elif b.kind == "award" and b.title:
            end = _d(f, "end"); _order(_d(f, "date"), end, b, ctx)
            awards.append(Award(title=b.title, issuer=_s(f, "issuer"), date=_d(f, "date"), end=end,
                                detail=_s(f, "detail"), claims=_claims(b, ctx), line=b.line))

    # cross-block rules
    declared = {s.lower() for g in skills for s in g.items}
    seen: dict[str, int] = {}
    for block in (*experience, *projects, *awards):
        for c in block.claims:
            key = re.sub(r"\s+", " ", c.text).strip().lower()
            if key in seen:
                ctx.err("E020", f"duplicate claim (first at line {seen[key]})", c.line, 1)
            seen.setdefault(key, c.line)
            for u in c.uses:
                if u.lower() not in declared:
                    ctx.err("E040", f"claim uses skill {u!r} which is not declared in any `skills` block", c.line, 1)

    dated = sorted(experience, key=lambda e: e.start.start_of())
    for i, a in enumerate(dated):
        a_end = a.end.end_of() if a.end else FAR_FUTURE
        for b in dated[i + 1:]:
            if b.start.start_of() <= a_end:
                ctx.warn("W012", f"experience periods overlap: {a.organisation!r} and {b.organisation!r}", b.line, 1)

    has_errors = any(d.severity == "error" for d in ctx.diags)
    if has_errors or person is None:
        return None, ctx.diags
    return Profile(person=person, education=education, experience=experience, projects=projects,
                   skills=skills, awards=awards), ctx.diags

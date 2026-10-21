"""ImportedCV -> CVML source text. Everything imported is `claimed`; nothing is marked verified."""
from __future__ import annotations

import json
import re

from .parse import ROLE_WORDS, TEAM_RE, Dates, Entry, ImportedCV, parse_meta, split_degree_inst, split_role_org


def q(s: str) -> str:
    """A CVML string literal (control characters removed so JSON escaping stays within what CVML reads)."""
    return json.dumps(re.sub(r"[\x00-\x1f\x7f  ]", " ", s).strip(), ensure_ascii=False)


def ql(items: list[str]) -> str:
    return "[" + ", ".join(q(i) for i in items) + "]"


def _d(t: tuple[int, int | None] | None) -> str:
    return "" if t is None else (f"{t[0]:04d}-{t[1]:02d}" if t[1] else f"{t[0]:04d}")


def _dates(d: Dates, start_key: str = "start", end_key: str = "end") -> list[str]:
    out = []
    if d.start:
        out.append(f"{start_key}: {_d(d.start)};")
    if d.current:
        out.append(f"{end_key}: present;")
    elif d.end:
        out.append(f"{end_key}: {_d(d.end)};")
    return out


def _comment(s: str) -> str:
    return "// " + re.sub(r"[\r\n]+", " ", s)


def _claims(bullets: list[str], seen: set[str], notes: list[str]) -> list[str]:
    out = []
    for b in bullets:
        key = re.sub(r"\s+", " ", b).strip().lower()
        if not key:
            continue
        if key in seen:
            notes.append(f"Duplicate line skipped: “{b[:60]}”")
            continue
        seen.add(key)
        out.append(f"  claim {q(b)};")
    return out


def emit(cv: ImportedCV, source_name: str = "") -> tuple[str, list[str]]:
    """Returns (cvml text, extra review notes)."""
    notes: list[str] = []
    seen: set[str] = set()
    L: list[str] = []
    L += [f"// Imported from {source_name or 'an uploaded file'} by PHOENIX. Every claim is `claimed`; nothing here is verified.",
          "// Lines marked REVIEW were guessed from layout: check them, then fix or delete the comment.",
          "cvml 0.3;", ""]

    L += ["person {"]
    L += [f"  name: {q(cv.name)};"]
    if not cv.name:
        L.insert(-1, "  // REVIEW: no name was detected")
    L += [f"  email: {q(cv.email)};"]
    if cv.phone:
        L += [f"  phone: {q(cv.phone)};"]
    if cv.location:
        L += [f"  location: {q(cv.location)};"]
    if cv.headline:
        L += [f"  headline: {q(cv.headline)};"]
    if cv.summary:
        L += [f"  summary: {q(cv.summary)};"]
    if cv.links:
        L += [f"  links: {ql(cv.links)};"]
    L += ["}", ""]
    L += ["// One view that shows everything. Add views with tags to make audience-specific versions (docs/TAILORING.md).",
          'view "main" { tags: []; }', ""]

    for cat, items in cv.skills:
        L += [f"skills {q(cat)} {{ items: {ql(items)}; }}"]
    if cv.skills:
        L += [""]

    groups_seen: dict[str, str] = {}
    for e in cv.entries:
        block = _entry(e, seen, notes)
        L += block + [""]

    for heading, lines in cv.other:
        L += [_comment(f"NOT IMPORTED (section “{heading}”): no CVML equivalent yet.")]
        L += [_comment(x) for x in lines[:40]]
        L += [""]
    return "\n".join(L).rstrip() + "\n", notes


def _entry(e: Entry, seen: set[str], notes: list[str]) -> list[str]:
    out: list[str] = []
    meta = list(e.meta)
    role = ""
    if e.kind == "project":
        for line in list(meta):
            if "," not in line and len(line.split()) <= 5 and any(w.lower().strip(".") in ROLE_WORDS for w in line.split()):
                role = line
                meta.remove(line)
                break
    loc, stack, extra = parse_meta(meta)
    claims = _claims(e.bullets, seen, notes)
    if e.kind in ("experience", "leadership", "volunteer"):
        role, org, ambiguous = split_role_org(e.title)
        if not role or ambiguous:
            out.append(_comment(f"REVIEW: role/organisation split from “{e.title}”" + ("" if role else " (no role found)")))
        out.append(f"experience {q(org)} {{")
        out.append(f"  role: {q(role)};")
        out += [f"  {x}" for x in _dates(e.dates)]
        if not (e.dates.start or e.dates.current or e.dates.end):
            out.append("  // REVIEW: no dates found")
        if e.kind != "experience":
            out.append(f'  kind: {q(e.kind)};')
        if loc:
            out.append(f"  location: {q(loc)};")
        if stack:
            out.append(f"  stack: {ql(stack)};")
        for x in extra:
            out.append(_comment(f"REVIEW: text not placed: {x}"))
        out += claims
        out.append("}")
    elif e.kind == "project":
        name = TEAM_RE.sub("", e.title).strip() or e.title
        team = TEAM_RE.search(e.title)
        out.append(f"project {q(name)} {{")
        if role:
            out.append(f"  role: {q(role)};")
        if team:
            out.append(f"  team: {q(team.group(1))};")
        out += [f"  {x}" for x in _dates(e.dates)]
        head = (e.group or e.heading).strip()
        if head and re.sub(r"[^a-z]", "", head.lower()) not in ("projects", "project"):
            out.append(f"  group: {q(head.title() if head.isupper() else head)};")
        if stack or loc:
            out.append(f"  stack: {ql(stack or [loc])};")
        for x in extra:
            out.append(_comment(f"REVIEW: text not placed: {x}"))
        out += claims
        out.append("}")
    elif e.kind == "education":
        degree, inst = split_degree_inst(e.title)
        out.append(f"education {q(inst or e.title)} {{")
        if degree:
            out.append(f"  degree: {q(degree)};")
        out += [f"  {x}" for x in _dates(e.dates)]
        if loc:
            out.append(f"  location: {q(loc)};")
        parts = [x.strip().rstrip(".;") for x in [*([e.dates.note.capitalize()] if e.dates.note else []), *extra] if x]
        note = ". ".join(p for p in parts if p) + ("." if parts else "")
        if note:
            out.append(f"  notes: {q(note)};")
        for b in e.bullets:
            out.append(_comment(f"REVIEW: education detail not placed: {b}"))
        out.append("}")
    elif e.kind == "award":
        out.append(f"award {q(e.title)} {{")
        d = e.dates
        if d.start:
            out.append(f"  date: {_d(d.start)};")
        if d.current:
            out.append("  end: present;")
        elif d.end:
            out.append(f"  end: {_d(d.end)};")
        detail = " ".join(e.meta)
        if detail:
            out.append(f"  detail: {q(detail)};")
        out += claims
        out.append("}")
    return out

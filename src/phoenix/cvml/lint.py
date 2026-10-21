"""Writing lints (warnings only): style problems that make a CV weaker, never changes to your text.

  W201  weak opening ("Responsible for", "Worked on", ...)
  W202  opens with the same word as an earlier claim in the same item
  W203  tense does not match the role (present role with a past-tense verb, finished role with a base-form verb)
  W204  very long claim
  W205  inconsistent ending punctuation within one item
  W013  experience or education entry with no start date (dates help readers and parsers)
  W210  ownership verb (led, managed, owned...) with no scope (team size, scale) and no evidence
"""
from __future__ import annotations

import re

from .compose import LEXICON
from .ir import Diagnostic, Profile

WEAK_OPENINGS = re.compile(
    r"^\s*(responsible for|worked on|worked with|helped|participated in|involved in|duties included|tasked with|"
    r"in charge of|assisted with)\b", re.IGNORECASE)
MAX_WORDS = 40


def _first_word(text: str) -> str:
    m = re.match(r"\s*([A-Za-z][A-Za-z'-]*)", text)
    return m.group(1) if m else ""


def _warn(code: str, msg: str, line: int) -> Diagnostic:
    return Diagnostic(severity="warning", code=code, message=msg, line=line, col=1)


def lint_profile(p: Profile) -> list[Diagnostic]:
    out: list[Diagnostic] = []
    for e in (*p.experience, *p.education):
        if e.start is None:
            name = getattr(e, "organisation", None) or e.institution
            out.append(_warn("W013", f"{name!r} has no start date", e.line))
    groups = [("experience", x, x.current, x.end is not None) for x in p.experience] + \
             [("project", x, x.current, x.end is not None) for x in p.projects] + \
             [("award", x, False, False) for x in p.awards]
    for kind, item, current, ended in groups:
        seen: dict[str, int] = {}
        for c in item.claims:
            word = _first_word(c.text).lower()
            if WEAK_OPENINGS.match(c.text):
                out.append(_warn("W201", f"weak opening {c.text.split()[0:2]!r}: start with what you did "
                                          "(Built, Reduced, Led...)", c.line))
            if word and word in seen:
                out.append(_warn("W202", f"opens with {word!r} like the claim at line {seen[word]} in this item", c.line))
            if word:
                seen.setdefault(word, c.line)
            verb = LEXICON.get(word)
            if verb and kind in ("experience", "project"):
                if current and word == verb.past and word != verb.lemma:
                    out.append(_warn("W203", f"{word!r} is past tense but this {kind} is ongoing (`end: present`); "
                                             f"use {verb.lemma.capitalize()!r}", c.line))
                elif ended and not current and word == verb.lemma and word != verb.past:
                    out.append(_warn("W203", f"{word!r} is present tense but this {kind} has ended; "
                                             f"use {verb.past.capitalize()!r}", c.line))
            if len(c.text.split()) > MAX_WORDS:
                out.append(_warn("W204", f"claim is {len(c.text.split())} words; consider splitting (over {MAX_WORDS})", c.line))
            if verb and verb.kind == "ownership" and not c.evidence:
                scoped = bool(c.slots.get("with") or c.slots.get("scale")) if c.verb else bool(re.search(r"\d", c.text))
                if not scoped:
                    out.append(_warn("W210", f"ownership verb {word!r} with no scope (team size, scale) or evidence; "
                                             "stronger verbs need support", c.line))
        ends = {c.text.rstrip()[-1:] == "." for c in item.claims}
        if len(item.claims) >= 2 and len(ends) == 2:
            out.append(_warn("W205", "some claims end with a full stop and others do not", item.claims[0].line))
    return out

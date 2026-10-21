"""CVML Profile -> lab CandidateProfile.

Lossy by design for now: the lab model has no projects, awards or per-claim status, so those are
not carried. `dropped_items` reports exactly what was left out so nothing disappears silently.
"""
from __future__ import annotations

from phoenix.generator.profile import CandidateProfile, Education, Experience

from .ir import Profile


def to_candidate_profile(p: Profile) -> CandidateProfile:
    skills: list[str] = []
    for s in (s for g in p.skills for s in g.items):
        if s not in skills:
            skills.append(s)
    return CandidateProfile(
        name=p.person.name,
        email=p.person.email,
        phone=p.person.phone or "",
        summary=p.person.summary or "",
        skills=skills,
        experience=[
            Experience(title=e.role, company=e.organisation, start=str(e.start) if e.start else "",
                       end=str(e.end) if e.end else "Present", bullets=[c.text for c in e.claims])
            for e in p.experience
        ],
        education=[
            Education(degree=e.degree or "", school=e.institution, year=str((e.end or e.start).year) if (e.end or e.start) else "")
            for e in p.education
        ],
    )


def dropped_items(p: Profile) -> list[str]:
    out = [f"project: {x.name}" for x in p.projects] + [f"award: {x.title}" for x in p.awards]
    if p.person.headline:
        out.append("person.headline")
    if p.person.links:
        out.append("person.links")
    return out

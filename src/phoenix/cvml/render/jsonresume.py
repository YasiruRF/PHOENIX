"""Export to the JSON Resume format (https://jsonresume.org), an open schema many tools read.

The mapping uses only visible content (no claim status, evidence or tags). The test suite validates the output against
the official JSON Schema (vendored in tests/data/). Mapping choices where CVML and JSON Resume differ:
  * free-text `location` goes to `basics.location.address` (CVML does not split city/country);
  * a CVML `degree` string goes whole into `education.studyType` (it is not split into area/level);
  * `leadership` and `volunteer` experiences become `volunteer` entries; `work` becomes `work`;
  * award claims are joined into `awards.summary` (JSON Resume awards have no highlights list);
  * `meta` is omitted so output is deterministic.
"""
from __future__ import annotations

import re

from phoenix.cvml.ir import PartialDate
from phoenix.cvml.tailor import Tailored

from .model import clean_text

_NETWORKS = {"linkedin.com": "LinkedIn", "github.com": "GitHub", "gitlab.com": "GitLab", "x.com": "X",
             "twitter.com": "Twitter"}


def _iso(d: PartialDate | None) -> str | None:
    return str(d) if d else None


def _url(link: str) -> str:
    return link if re.match(r"^https?://", link) else f"https://{link}"


def _drop_empty(d: dict) -> dict:
    return {k: v for k, v in d.items() if v not in (None, "", [], {})}


def to_jsonresume(t: Tailored) -> dict:
    p = t.profile
    c = clean_text
    profiles, site = [], None
    for link in p.person.links:
        host = re.sub(r"^https?://", "", link).split("/")[0].removeprefix("www.")
        net = _NETWORKS.get(host)
        if net:
            parts = [x for x in re.sub(r"^https?://", "", link).split("/") if x]
            profiles.append(_drop_empty({"network": net, "username": parts[-1] if len(parts) > 1 else None,
                                         "url": _url(link)}))
        elif site is None:
            site = _url(link)
    basics = _drop_empty({
        "name": c(p.person.name), "label": c(p.person.headline or ""), "email": p.person.email,
        "phone": p.person.phone, "url": site, "summary": c(p.person.summary or ""),
        "location": _drop_empty({"address": c(p.person.location or "")}), "profiles": profiles,
    })
    work, volunteer = [], []
    for e in p.experience:
        end = None if e.current else _iso(e.end)
        if e.kind == "work":
            work.append(_drop_empty({"name": c(e.organisation), "position": c(e.role), "location": c(e.location or ""),
                                     "description": c(", ".join(e.stack)), "startDate": _iso(e.start),
                                     "endDate": end, "highlights": [c(x.text) for x in e.claims]}))
        else:
            volunteer.append(_drop_empty({"organization": c(e.organisation), "position": c(e.role),
                                          "startDate": _iso(e.start), "endDate": end,
                                          "highlights": [c(x.text) for x in e.claims]}))
    education = [_drop_empty({"institution": c(x.institution), "studyType": c(x.degree or ""),
                              "startDate": _iso(x.start), "endDate": None if x.current else _iso(x.end)})
                 for x in p.education]
    awards = [_drop_empty({"title": c(a.title), "date": _iso(a.date), "awarder": c(a.issuer or ""),
                           "summary": c(" ".join(x for x in (a.detail or "", *[k.text for k in a.claims]) if x))})
              for a in p.awards]
    skills = [{"name": c(g.category), "keywords": [c(i) for i in g.items]} for g in p.skills]
    projects = [_drop_empty({"name": c(x.name), "highlights": [c(k.text) for k in x.claims],
                             "keywords": [c(s) for s in x.stack], "startDate": _iso(x.start),
                             "endDate": None if x.current else _iso(x.end), "url": _url(x.link) if x.link else None,
                             "roles": [c(x.role)] if x.role else []}) for x in p.projects]
    return _drop_empty({"basics": basics, "work": work, "volunteer": volunteer, "education": education,
                        "awards": awards, "skills": skills, "projects": projects})

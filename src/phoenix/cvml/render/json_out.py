"""JSON back ends.

* `profile_json` -- full-fidelity export of the tailored profile, including claim status, evidence and tags, plus
  provenance (source hash, view). For people and tools; it is a separate file and is never placed inside a PDF.
* `visible_json` -- exactly the strings the rendered document shows, nothing more. This is the only JSON that may be
  embedded in a PDF (see embed.py).
"""
from __future__ import annotations

import hashlib

from phoenix.cvml.tailor import Tailored

from .model import Document

SCHEMA = "phoenix-cvml/profile/1"
VISIBLE_SCHEMA = "phoenix-cvml/visible/1"


def profile_json(t: Tailored, source_text: str | None = None) -> dict:
    p = t.profile
    claims = p.all_claims()
    return {
        "schema": SCHEMA,
        "cvml_version": p.version,
        "view": t.view,
        "source_sha256": hashlib.sha256(source_text.encode("utf-8")).hexdigest() if source_text else None,
        "sections": t.sections,
        "claims_total": len(claims),
        "claims_verified": sum(c.status.value == "verified" for c in claims),
        "profile": p.model_dump(mode="json", exclude={"views"}, exclude_none=True),
    }


def visible_json(doc: Document) -> dict:
    return {
        "schema": VISIBLE_SCHEMA,
        "name": doc.name,
        "headline": doc.headline,
        "contact": doc.contact,
        "sections": [
            {
                "heading": s.heading,
                "paragraphs": s.paragraphs,
                "skills": [{"category": c, "items": v} for c, v in s.skill_lines],
                "entries": [{"group": e.group, "title": e.title, "dates": e.dates, "meta": e.meta,
                             "bullets": e.bullets} for e in s.entries],
            }
            for s in doc.sections
        ],
    }

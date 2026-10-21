"""Authorisation gate for testing any system other than the local reference ATS (Milestone 5).

No request may be sent to an external target unless a signed-off authorisation
record exists for it and has not expired. Records live in `authorisations/*.json`
and are created by a human who actually holds the permission; this code never
creates them. See docs/scope-and-ethics.md.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from pydantic import BaseModel

DEFAULT_DIR = Path(__file__).resolve().parents[3] / "authorisations"


class NotAuthorised(PermissionError):
    pass


class Authorisation(BaseModel):
    target: str  # e.g. "acme-sandbox"
    granted_by: str  # person/organisation that owns the system and gave permission
    evidence: str  # reference to the written permission (ticket, email thread id, contract clause)
    scope: str  # what may be tested, e.g. "sandbox tenant only, <=50 synthetic submissions"
    granted_on: date
    expires_on: date
    max_submissions: int = 50


def load_authorisations(directory: Path | str = DEFAULT_DIR) -> list[Authorisation]:
    d = Path(directory)
    if not d.exists():
        return []
    return [Authorisation.model_validate(json.loads(p.read_text())) for p in sorted(d.glob("*.json"))]


def require_authorisation(target: str, directory: Path | str = DEFAULT_DIR, today: date | None = None) -> Authorisation:
    today = today or date.today()
    for auth in load_authorisations(directory):
        if auth.target == target:
            if not (auth.granted_on <= today <= auth.expires_on):
                raise NotAuthorised(f"authorisation for {target!r} is not valid on {today} "
                                    f"({auth.granted_on}..{auth.expires_on})")
            return auth
    raise NotAuthorised(f"no authorisation record for target {target!r}; refusing to contact it")

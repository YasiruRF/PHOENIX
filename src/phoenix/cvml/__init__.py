"""CVML: Candidate Capability Language. See docs/cvml.md."""
from __future__ import annotations

from .ir import Diagnostic, Profile
from .parser import parse_source
from .semantic import analyse


def load(text: str) -> tuple[Profile | None, list[Diagnostic]]:
    """Parse and analyse CVML source. Returns (profile or None, diagnostics)."""
    doc, syntax = parse_source(text)
    if doc is None:
        return None, syntax
    return analyse(doc)


__all__ = ["load", "Profile", "Diagnostic"]

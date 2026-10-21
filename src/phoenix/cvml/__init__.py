"""CVML: Candidate Capability Language. See docs/cvml.md."""
from __future__ import annotations

from .ir import Diagnostic, Profile
from .parser import parse_source
from .semantic import analyse


def load(text: str, lint: bool = True) -> tuple[Profile | None, list[Diagnostic]]:
    """Parse and analyse CVML source. Returns (profile or None, diagnostics). `lint=False` skips writing-style warnings."""
    doc, syntax = parse_source(text)
    if doc is None:
        return None, syntax
    return analyse(doc, lint=lint)


__all__ = ["load", "Profile", "Diagnostic"]

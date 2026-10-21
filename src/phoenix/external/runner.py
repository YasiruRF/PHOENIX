"""Gated runner for external (non-reference) targets.

Safeguards, all enforced before anything is sent:
  1. a valid authorisation record for the target (see authorisation.py);
  2. only PDFs carrying the PHOENIX synthetic marker -- real CVs are refused;
  3. a hard cap on submissions taken from the authorisation record.

No adapter for any real ATS ships with this project. Adding one is a deliberate,
reviewed act that requires a matching authorisation record first.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import pypdf

from phoenix.generator.render import SYNTHETIC_MARKER

from .authorisation import DEFAULT_DIR, require_authorisation


class NotSynthetic(ValueError):
    pass


class ExternalAdapter(ABC):
    """Interface to one authorised target. `name` must equal the authorisation record's `target`."""

    name: str

    @abstractmethod
    def submit(self, pdf_path: str) -> dict:
        """Submit one synthetic document; return whatever the target exposes (extracted fields, scores)."""


def assert_synthetic(pdf_path: str) -> None:
    subject = (pypdf.PdfReader(pdf_path).metadata or {}).get("/Subject")
    if subject != SYNTHETIC_MARKER:
        raise NotSynthetic(f"{pdf_path} is not a PHOENIX synthetic document; refusing to submit it")


def run_external(adapter: ExternalAdapter, pdf_paths: list[str], directory: Path | str = DEFAULT_DIR) -> list[dict]:
    auth = require_authorisation(adapter.name, directory)
    if len(pdf_paths) > auth.max_submissions:
        raise ValueError(f"{len(pdf_paths)} submissions exceeds authorised maximum of {auth.max_submissions}")
    for p in pdf_paths:  # validate everything before sending anything
        assert_synthetic(p)
    return [{"document": p, "response": adapter.submit(p)} for p in pdf_paths]

"""Versioned ATS behaviour profiles (ATS Intelligence Engine).

A profile separates what a source *documents* from what we *verified by experiment*,
so a claim is never presented as stronger than its evidence.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

PROFILES_DIR = Path(__file__).resolve().parents[3] / "profiles"


class Claim(BaseModel):
    statement: str
    status: Literal["documented", "verified", "refuted", "unknown"]
    source: str  # URL / doc reference for 'documented'; experiment ids for 'verified'/'refuted'


class ATSProfile(BaseModel):
    system: str
    version: str
    authorised: bool
    supported_formats: list[str]
    observable_outputs: list[str]
    workflow: list[str]
    claims: list[Claim]


def load_profile(name: str, directory: Path = PROFILES_DIR) -> ATSProfile:
    return ATSProfile.model_validate(json.loads((directory / f"{name}.json").read_text()))

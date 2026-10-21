"""Experiment record schema (see docs/data-model.md). Pydantic is the source of truth."""
from __future__ import annotations

from pydantic import BaseModel


class TargetInfo(BaseModel):
    system: str
    version: str


class DocumentInfo(BaseModel):
    baseline_id: str
    variant_id: str
    content_equivalent: bool


class Observations(BaseModel):
    text_extraction_consistent: bool
    fields_extracted: list[str]
    evaluation_changed: bool


class Reproducibility(BaseModel):
    runs: int
    consistent_result: bool


class ExperimentRecord(BaseModel):
    experiment_id: str
    target: TargetInfo
    document: DocumentInfo
    observations: Observations
    reproducibility: Reproducibility

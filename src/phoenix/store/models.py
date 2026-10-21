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


class Metrics(BaseModel):
    """Everything measured from one document run through one configured ATS."""

    pdf_sha256: str
    text_sha256: str
    words_sha256: str  # hash of the sorted, NFKC-normalised word multiset (order-insensitive)
    word_count: int
    parse_recall: float
    classify_recall: float
    skills_recall: float
    contact_ok: bool
    score: float
    required_missing: list[str]
    preferred_missing: list[str]
    missing_sections: list[str]
    bullet_count: int
    parse_missing: list[str]
    interleaved_sections: list[tuple[str, str]]


class Failure(BaseModel):
    failure_class: str  # PARSE_OMISSION | PARSE_CORRUPTION | PARSE_REORDER | CLASSIFY_MISLABEL | EVAL_INCONSISTENT | NONDETERMINISTIC
    stage: str  # parse | classify | evaluate | all
    severity: str  # low | medium | high
    explanation: str


class ExperimentResult(BaseModel):
    record: ExperimentRecord
    family: str
    changed_field: str
    changed_to: str
    extractor: str
    normalise: bool
    baseline: Metrics
    variant: Metrics
    score_delta: float
    failures: list[Failure]
    environment: dict[str, str]

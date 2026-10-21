"""Differential experiment runner (Milestone 3).

For each (baseline, variant) pair, extractor and ATS configuration:
render both documents N times, run each through the reference ATS, check
ground truth, and record whether the results are reproducible and how they
differ. One variable changes at a time (enforced by VariantSpec.changed_field).
"""
from __future__ import annotations

import hashlib
import platform
import tempfile
from importlib import metadata
from pathlib import Path

from phoenix.analysis.failures import classify_failures
from phoenix.evaluation.ground_truth import score_against_truth
from phoenix.evaluation.reference_ats import JobSpec, ReferenceATS, normalise_text
from phoenix.generator.profile import SAMPLE_PROFILE, CandidateProfile
from phoenix.generator.render import render
from phoenix.generator.variants import VariantSpec
from phoenix.store.models import (
    DocumentInfo, ExperimentRecord, ExperimentResult, Metrics, Observations, Reproducibility, TargetInfo,
)

BATTERY_JOB = JobSpec(
    title="Backend Engineer (synthetic battery job)",
    required=["Python", "Go", "Kafka"],
    preferred=["Terraform", "Confluent", "Kubernetes"],
)


def environment() -> dict[str, str]:
    versions = {p: metadata.version(p) for p in ("pymupdf", "pypdf", "pdfminer.six", "reportlab")}
    return {"python": platform.python_version(), **versions, "reference_ats": ReferenceATS.VERSION}


def measure(pdf_path: str, ats: ReferenceATS, profile: CandidateProfile, job: JobSpec) -> Metrics:
    trace = ats.run(pdf_path, job)
    gt = score_against_truth(trace, profile)
    words = sorted(normalise_text(trace.parse.text).lower().split())
    return Metrics(
        pdf_sha256=trace.pdf_sha256,
        text_sha256=trace.parse.text_sha256,
        words_sha256=hashlib.sha256(" ".join(words).encode()).hexdigest(),
        word_count=trace.parse.word_count,
        parse_recall=round(gt.parse_recall, 4),
        classify_recall=round(gt.classify_recall, 4),
        skills_recall=round(gt.skills_recall, 4),
        contact_ok=gt.email_ok and gt.phone_ok,
        score=round(trace.evaluate.score, 4),
        required_missing=trace.evaluate.required_missing,
        preferred_missing=trace.evaluate.preferred_missing,
        missing_sections=trace.classify.classification.missing_sections,
        bullet_count=trace.classify.fields.bullet_count,
        parse_missing=gt.parse_missing,
        interleaved_sections=gt.interleaved,
    )


def _runs(spec: VariantSpec, ats: ReferenceATS, profile: CandidateProfile, job: JobSpec,
          runs: int, workdir: Path, tag: str) -> list[Metrics]:
    out = []
    for i in range(runs):
        path = render(profile, str(workdir / f"{tag}-{i}.pdf"), spec)
        out.append(measure(path, ats, profile, job))
    return out


def run_pair(
    experiment_id: str,
    family: str,
    baseline: VariantSpec,
    variant: VariantSpec,
    extractor: str,
    normalise: bool,
    baseline_id: str = "CV-001",
    variant_id: str | None = None,
    profile: CandidateProfile = SAMPLE_PROFILE,
    job: JobSpec = BATTERY_JOB,
    runs: int = 3,
) -> ExperimentResult:
    field = variant.changed_field(baseline)
    ats = ReferenceATS(extractor, normalise=normalise)
    with tempfile.TemporaryDirectory() as td:
        wd = Path(td)
        base_runs = _runs(baseline, ats, profile, job, runs, wd, "base")
        var_runs = _runs(variant, ats, profile, job, runs, wd, "var")
    reproducible = all(m == base_runs[0] for m in base_runs) and all(m == var_runs[0] for m in var_runs)
    base, var = base_runs[0], var_runs[0]
    failures = classify_failures(base, var, reproducible)
    delta = round(var.score - base.score, 4)
    return ExperimentResult(
        record=ExperimentRecord(
            experiment_id=experiment_id,
            target=TargetInfo(system=ats.name, version=ReferenceATS.VERSION),
            document=DocumentInfo(baseline_id=baseline_id, variant_id=variant_id or f"{baseline_id}-{field}={getattr(variant, field)}",
                                  content_equivalent=True),
            observations=Observations(
                text_extraction_consistent=base.words_sha256 == var.words_sha256,
                fields_extracted=sorted(
                    (["skills"] if var.skills_recall else []) + (["contact"] if var.contact_ok else [])),
                evaluation_changed=abs(delta) > 1e-9,
            ),
            reproducibility=Reproducibility(runs=runs, consistent_result=reproducible),
        ),
        family=family,
        changed_field=field,
        changed_to=str(getattr(variant, field)),
        extractor=extractor,
        normalise=normalise,
        baseline=base,
        variant=var,
        score_delta=delta,
        failures=failures,
        environment=environment(),
    )

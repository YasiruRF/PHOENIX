"""Run the standard battery, store results, write the report and frozen repro cases.

    python -m phoenix.experiments.battery            # full run
    python -m phoenix.experiments.battery --runs 5
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from phoenix.analysis.report import render_report
from phoenix.evaluation.reference_ats import EXTRACTORS
from phoenix.experiments.runner import BATTERY_JOB, run_pair
from phoenix.generator.profile import SAMPLE_PROFILE
from phoenix.generator.render import dejavu_available, render
from phoenix.generator.variants import VariantSpec, standard_battery
from phoenix.store.db import ExperimentStore
from phoenix.store.models import ExperimentResult

ROOT = Path(__file__).resolve().parents[3]


def run_battery(runs: int = 3, store_path: Path | None = None) -> list[ExperimentResult]:
    store = ExperimentStore(store_path or ROOT / "experiments" / "results.sqlite")
    store.reset()
    results: list[ExperimentResult] = []
    n = 0
    for family, base, var in standard_battery():
        if (base.font == "dejavu" or var.font == "dejavu") and not dejavu_available():
            continue
        for extractor in sorted(EXTRACTORS):
            for normalise in (False, True):
                n += 1
                r = run_pair(f"PHX-{n:04d}", family, base, var, extractor, normalise, runs=runs)
                store.save(r)
                results.append(r)
    return results


def write_dataset(results: list[ExperimentResult], out: Path) -> None:
    """Synthetic documents + manifest with hashes, so anyone can verify they regenerate identically."""
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    manifest = {}
    seen: set[str] = set()
    for family, base, var in standard_battery():
        if (base.font == "dejavu" or var.font == "dejavu") and not dejavu_available():
            continue
        for tag, spec in (("base", base), ("var", var)):
            key = json.dumps(spec.model_dump(), sort_keys=True)
            name = f"{family}-{len(seen):02d}-{tag}.pdf"
            if key in seen:
                continue
            seen.add(key)
            path = render(SAMPLE_PROFILE, str(out / name), spec)
            h = hashlib.sha256(Path(path).read_bytes()).hexdigest()
            manifest[name] = {"family": family, "spec": spec.model_dump(), "sha256": h}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))


def write_repro_cases(results: list[ExperimentResult], out: Path) -> int:
    """Freeze every failing experiment, and every experiment where normalisation fixed a failure."""
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    by_key = {(r.record.document.variant_id, r.extractor, r.normalise): r for r in results}
    count = 0
    for r in results:
        failing = bool(r.failures)
        fixed = (r.normalise and not failing and
                 bool(by_key[(r.record.document.variant_id, r.extractor, False)].failures))
        if not (failing or fixed):
            continue
        count += 1
        case = {
            "id": r.record.experiment_id,
            "kind": "failure" if failing else "fix_verified",
            "family": r.family,
            "changed_field": r.changed_field,
            "changed_to": r.changed_to,
            "extractor": r.extractor,
            "normalise": r.normalise,
            "expected_failure_classes": sorted(f.failure_class for f in r.failures),
            "expected": {"parse_recall": r.variant.parse_recall, "classify_recall": r.variant.classify_recall,
                         "score": r.variant.score},
            "baseline_score": r.baseline.score,
            "environment": r.environment,
        }
        (out / f"{r.record.experiment_id}.json").write_text(json.dumps(case, indent=2, sort_keys=True))
    return count


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args(argv)
    results = run_battery(args.runs)
    (ROOT / "docs" / "RESULTS.md").write_text(render_report(results, BATTERY_JOB))
    write_dataset(results, ROOT / "datasets" / "synthetic")
    n = write_repro_cases(results, ROOT / "datasets" / "repro")
    print(f"{len(results)} experiments, {n} repro cases, report at docs/RESULTS.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

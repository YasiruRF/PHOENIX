"""CLI: run a PDF through the instrumented reference ATS and print every stage.

Usage:
    python -m phoenix.run_ats cv.pdf --job examples/jobs/software_engineer.json
    python -m phoenix.run_ats cv.pdf --job job.json --extractor pdfminer --json
    python -m phoenix.run_ats cv.pdf --job job.json --all-extractors
"""
from __future__ import annotations

import argparse
import json
import sys

from phoenix.evaluation.reference_ats import EXTRACTORS, JobSpec, PipelineTrace, ReferenceATS


def load_job(path: str) -> JobSpec:
    with open(path) as fh:
        data = json.load(fh)
    return JobSpec(title=data["title"], required=data["required"], preferred=data.get("preferred", []))


def print_trace(t: PipelineTrace) -> None:
    c = t.classify.classification
    f = t.classify.fields
    e = t.evaluate
    print(f"=== {t.pdf_path}  [{t.parse.extractor}] ===")
    print(f"STAGE 1 parse     {t.parse.word_count} words, {t.parse.page_count} pages, sha256 {t.parse.text_sha256[:12]}")
    print(f"STAGE 2 classify  sections: {', '.join(c.sections) or 'none'}")
    if c.missing_sections:
        print(f"                  missing core sections: {c.missing_sections}")
    print(f"                  email={f.email} phone={f.phone}")
    print(f"                  {len(f.skills)} skills, {len(f.date_ranges)} date ranges, {f.bullet_count} bullets")
    print(f"STAGE 3 evaluate  job: {t.job.title}")
    print(f"                  score {e.score:.0%} (required {len(e.required_matched)}/{len(t.job.required)}, "
          f"preferred {len(e.preferred_matched)}/{len(t.job.preferred)}), section completeness {e.section_completeness:.0%}")
    if e.required_missing:
        print(f"                  required keywords not in your CV text: {e.required_missing}")
    if e.preferred_missing:
        print(f"                  preferred keywords not in your CV text: {e.preferred_missing}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run a PDF through the instrumented reference ATS.")
    ap.add_argument("pdf_path")
    ap.add_argument("--job", required=True, help="JSON job spec: {title, required[], preferred[]}")
    ap.add_argument("--extractor", default="pymupdf", choices=sorted(EXTRACTORS))
    ap.add_argument("--all-extractors", action="store_true", help="Run once per extractor and compare scores.")
    ap.add_argument("--json", action="store_true", help="Emit machine-readable traces.")
    args = ap.parse_args(argv)

    job = load_job(args.job)
    names = sorted(EXTRACTORS) if args.all_extractors else [args.extractor]
    traces = [ReferenceATS(n).run(args.pdf_path, job) for n in names]

    if args.json:
        print(json.dumps([t.to_dict() for t in traces], indent=2, default=str))
    else:
        for t in traces:
            print_trace(t)
            print()
        if len(traces) > 1:
            scores = {t.parse.extractor: round(t.evaluate.score, 3) for t in traces}
            print(f"Scores by extractor: {scores}")
            if len(set(scores.values())) > 1:
                print("Scores differ by extractor: extraction, not content, is moving the result.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

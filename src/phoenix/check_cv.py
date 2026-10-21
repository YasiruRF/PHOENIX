"""CLI: check a real CV's ATS-readiness and truthful keyword coverage against a job posting.

Usage:
    python -m phoenix.check_cv path/to/cv.pdf --keywords "Python,Kubernetes,Terraform"

This is the practical tool for "will my real CV parse and match correctly" --
not a bypass mechanism. It only reports on content already in the document.
"""
from __future__ import annotations

import argparse
import sys

from phoenix.pdfinspect.compare import inspect
from phoenix.pdfinspect.extractors import extract_with_pymupdf
from phoenix.evaluation.reference_ats import classify, evaluate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a CV's ATS parse-reliability and keyword match.")
    parser.add_argument("pdf_path")
    parser.add_argument("--keywords", default="", help="Comma-separated keywords from the job posting.")
    args = parser.parse_args(argv)

    report = inspect(args.pdf_path)
    print(f"== Structural inspection: {args.pdf_path} ==")
    print(f"Reliable for ATS parsing: {report.is_reliable}")
    for finding in report.findings:
        print(f"  [{finding.severity.upper()}] {finding.code}: {finding.message}")
    print(f"Extractor agreement: {report.extraction_similarity}")

    if args.keywords.strip():
        job_keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
        raw_text = extract_with_pymupdf(args.pdf_path).text
        classification = classify(raw_text)
        if classification.missing_sections:
            print(f"  [WARNING] Section headers not detected: {classification.missing_sections}")
        result = evaluate(classification, job_keywords)
        print(f"\n== Keyword coverage ({result.score:.0%}) ==")
        print(f"  Matched: {result.matched_keywords}")
        print(f"  Missing from your CV's own text: {result.missing_keywords}")
        if result.missing_keywords:
            print(
                "  -> If you genuinely have this experience, add the exact wording "
                "the posting uses. Do not add terms you can't speak to in an interview."
            )

    return 0 if report.is_reliable else 1


if __name__ == "__main__":
    sys.exit(main())

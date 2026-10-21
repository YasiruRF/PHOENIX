"""cvml command line.

    cvml check file.cvml          validate; exit 1 on errors
    cvml dump  file.cvml          print the validated IR as JSON
    cvml coverage file.cvml cv.pdf   words in the PDF missing from the CVML, and the reverse
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import load
from .bridge import dropped_items


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cvml", description="CVML tools")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "dump"):
        sp = sub.add_parser(name)
        sp.add_argument("path")
    cov = sub.add_parser("coverage")
    cov.add_argument("path")
    cov.add_argument("pdf")
    args = ap.parse_args(argv)

    profile, diags = load(Path(args.path).read_text(encoding="utf-8"))
    for d in diags:
        print(d.format(args.path), file=sys.stderr)
    errors = sum(d.severity == "error" for d in diags)
    if profile is None:
        print(f"{args.path}: {errors} error(s)", file=sys.stderr)
        return 1
    if args.cmd == "coverage":
        from phoenix.pdfinspect.extractors import extract_with_pymupdf
        from .coverage import compare
        only_pdf, only_src = compare(profile, extract_with_pymupdf(args.pdf).text)
        print(f"in PDF, not in CVML ({len(only_pdf)}): {sorted(only_pdf)}")
        print(f"in CVML, not in PDF ({len(only_src)}): {sorted(only_src)}")
        return 0
    if args.cmd == "dump":
        print(profile.model_dump_json(indent=2))
        return 0
    claims = profile.all_claims()
    verified = sum(c.status.value == "verified" for c in claims)
    print(f"{args.path}: ok ({len(diags)} warning(s)); {len(claims)} claims, {verified} verified, "
          f"{len(claims) - verified} claimed-only")
    carried = dropped_items(profile)
    if carried:
        kinds = {}
        for item in carried:
            kinds[item.split(":")[0]] = kinds.get(item.split(":")[0], 0) + 1
        print(f"note: not yet carried into the lab/PDF pipeline: {kinds}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

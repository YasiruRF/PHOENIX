"""cvml command line.

    cvml check file.cvml          validate; exit 1 on errors
    cvml dump  file.cvml          print the validated IR as JSON
    cvml coverage file.cvml cv.pdf   words in the PDF missing from the CVML, and the reverse
    cvml views file.cvml          list the audiences defined in the file
    cvml tailor file.cvml --view NAME [--job job.json] [--explain] [--json]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import load
from .bridge import dropped_items


def _tailor(profile, args) -> int:
    import json

    from .tailor import job_report, tailor

    try:
        result = tailor(profile, args.view)
    except KeyError as e:
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 2
    if args.json:
        print(result.profile.model_dump_json(indent=2))
        return 0
    p = result.profile
    claims = p.all_claims()
    print(f"view {result.view!r}: {len(p.experience)} experience, {len(p.projects)} projects, {len(p.awards)} awards, "
          f"{len(p.skills)} skill groups, {len(claims)} claims")
    print(f"sections: {', '.join(result.sections)}")
    omitted = [d for d in result.decisions if d.action == "omit"]
    print(f"omitted for this view: {len(omitted)} (use --explain for reasons)")
    if args.explain:
        for d in result.decisions:
            print(f"  {d.action:8} {d.item} -- {d.reason}")
    if args.job:
        data = json.loads(Path(args.job).read_text())
        from phoenix.evaluation.reference_ats import JobSpec
        rep = job_report(profile, result, JobSpec(data["title"], data["required"], data.get("preferred", [])))
        print(f"\njob {data['title']!r}")
        print(f"  covered by this view: {rep.covered}")
        for s in rep.available:
            print(f"  available but omitted: {s.keywords} in {s.item}\n      {s.hint}")
        print(f"  not in your history at all (do not add unless true and evidenced): {rep.absent}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cvml", description="CVML tools")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "dump"):
        sp = sub.add_parser(name)
        sp.add_argument("path")
    sub.add_parser("views").add_argument("path")
    t = sub.add_parser("tailor")
    t.add_argument("path")
    t.add_argument("--view", required=True)
    t.add_argument("--job", help="JSON job spec; adds a keyword coverage report")
    t.add_argument("--explain", action="store_true", help="print every include/omit decision with its reason")
    t.add_argument("--json", action="store_true", help="print the tailored profile as JSON")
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
    if args.cmd == "views":
        for v in profile.views:
            print(f"{v.name}: tags {v.tags}, sections {v.sections}")
        if not profile.views:
            print("no views defined")
        return 0
    if args.cmd == "tailor":
        return _tailor(profile, args)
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
          f"{len(claims) - verified} claimed-only, {len(profile.views)} view(s)")
    carried = dropped_items(profile)
    if carried:
        kinds = {}
        for item in carried:
            kinds[item.split(":")[0]] = kinds.get(item.split(":")[0], 0) + 1
        print(f"note: not yet carried into the lab/PDF pipeline: {kinds}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

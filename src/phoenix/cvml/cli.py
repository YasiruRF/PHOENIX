"""cvml command line.

    cvml check file.cvml          validate; exit 1 on errors
    cvml dump  file.cvml          print the validated IR as JSON
    cvml coverage file.cvml cv.pdf   words in the PDF missing from the CVML, and the reverse
    cvml views file.cvml          list the audiences defined in the file
    cvml tailor file.cvml --view NAME [--job job.json] [--explain] [--json]
    cvml build  file.cvml --view NAME [--out DIR] [--formats pdf,docx,json] [--embed-json] [--page letter|a4]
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


def _build(profile, args) -> int:
    import json

    from .render import build_document, fit_pdf, profile_json, render_docx, render_pdf
    from .render.embed import MirrorError, embed_visible_json
    from .render.pdf import UnsupportedCharacters
    from .tailor import tailor

    formats = [f.strip() for f in args.formats.split(",") if f.strip()]
    unknown = [f for f in formats if f not in ("pdf", "docx", "json")]
    if unknown:
        print(f"error: unknown format(s) {unknown}", file=sys.stderr)
        return 2
    try:
        result = tailor(profile, args.view)
    except KeyError as e:
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 2
    doc = build_document(result)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{Path(args.path).stem}-{args.view}"
    status = 0
    try:
        if "pdf" in formats:
            pdf = str(out / f"{stem}.pdf")
            if args.max_pages:
                fit = fit_pdf(doc, pdf, args.max_pages, page=args.page)
                note = f"{fit.pages} page(s) at {fit.font_size}pt"
                if not fit.fits:
                    note += f"; DOES NOT FIT {args.max_pages} page(s) at the minimum size, so shorten the content"
                    status = 1
                print(f"  fit: {note}")
            else:
                render_pdf(doc, pdf, page=args.page)
            if args.embed_json:
                embed_visible_json(doc, pdf)
            print(f"wrote {pdf}" + (" (with visible-content JSON attached)" if args.embed_json else ""))
            from phoenix.pdfinspect.compare import inspect
            report = inspect(pdf)
            for f in report.findings:
                print(f"  [{f.severity.upper()}] {f.code}: {f.message}")
            print(f"  structural check: {'clean' if not report.findings else 'findings above'}; "
                  f"extractor agreement min {min(report.extraction_similarity.values()):.2f}")
            if any(f.severity == "blocker" for f in report.findings):
                status = 1
        if "docx" in formats:
            path = str(out / f"{stem}.docx")
            render_docx(doc, path)
            print(f"wrote {path}")
        if "json" in formats:
            path = out / f"{stem}.json"
            path.write_text(json.dumps(profile_json(result, Path(args.path).read_text(encoding="utf-8")),
                                       indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"wrote {path}")
    except (UnsupportedCharacters, MirrorError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return status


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
    b = sub.add_parser("build")
    b.add_argument("path")
    b.add_argument("--view", required=True)
    b.add_argument("--out", default="build")
    b.add_argument("--formats", default="pdf,docx,json", help="comma-separated: pdf, docx, json")
    b.add_argument("--embed-json", action="store_true",
                   help="attach the visible content as JSON to the PDF (refused unless it mirrors the page)")
    b.add_argument("--page", choices=["letter", "a4"], default="letter")
    b.add_argument("--max-pages", type=int, default=None,
                   help="shrink the PDF font (never below 8.2pt) until it fits this many pages")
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
    if args.cmd == "build":
        return _build(profile, args)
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

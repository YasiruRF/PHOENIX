"""cvml command line.

    cvml check file.cvml          validate; exit 1 on errors
    cvml dump  file.cvml          print the validated IR as JSON
    cvml coverage file.cvml cv.pdf   words in the PDF missing from the CVML, and the reverse
    cvml views file.cvml          list the audiences defined in the file
    cvml tailor file.cvml --view NAME [--job job.json] [--explain] [--json]
    cvml build  file.cvml --view NAME [--out DIR] [--formats ...] [--style S] [--headings H] [--max-pages N] [--embed-json]
    cvml formats                  list output formats, styles and heading sets
    cvml import cv.pdf [--out me.cvml] [--force]   turn an existing CV (PDF/DOCX/text/Markdown) into CVML, scan it, compare
    cvml compose file.cvml        show the sentence each structured claim produces, plus writing lints
    cvml draft --verb build --what "..." [--using a,b] [--scale ..] [--result ..] [-i]   build one claim line
    cvml score    file.cvml --view NAME [--job job.json] [--representations pdf,docx,...] [--normalise] [--json]
    cvml optimise file.cvml --view NAME --job job.json [--target 99] [--budget 60] [--mode climb|grid] [--max-pages N]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import load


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
    from .render.embed import MirrorError
    from .render.engine import BuildOptions, build_all
    from .render.pdf import UnsupportedCharacters
    from .tailor import tailor

    formats = [f.strip() for f in args.formats.split(",") if f.strip()]
    try:
        result = tailor(profile, args.view)
        opts = BuildOptions(style=args.style, headings=args.headings, page=args.page, max_pages=args.max_pages,
                            embed_json=args.embed_json, source_text=Path(args.path).read_text(encoding="utf-8"))
        built = build_all(result, formats, args.out, f"{Path(args.path).stem}-{args.view}", opts)
    except KeyError as e:
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 2
    except (UnsupportedCharacters, MirrorError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    status = 0
    for r in built:
        print(f"wrote {r.path}" + (f"  ({'; '.join(r.notes)})" if r.notes else ""))
        status |= 0 if r.ok else 1
        if r.format == "pdf":
            from phoenix.pdfinspect.compare import inspect
            report = inspect(r.path)
            for f in report.findings:
                print(f"  [{f.severity.upper()}] {f.code}: {f.message}")
            print(f"  structural check: {'clean' if not report.findings else 'findings above'}; "
                  f"extractor agreement min {min(report.extraction_similarity.values()):.2f}")
            if any(f.severity == "blocker" for f in report.findings):
                status = 1
    return status


def _import(args) -> int:
    from phoenix.importer import ImportError_, import_document

    src = Path(args.path)
    try:
        data = src.read_bytes()
    except OSError as e:
        print(f"error: cannot read {src}: {e.strerror}", file=sys.stderr)
        return 2
    try:
        r = import_document(data, src.name, rebuild=not args.no_rebuild)
    except ImportError_ as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else Path(src.stem + ".cvml")
    if out.exists() and not args.force:
        print(f"error: {out} already exists (use --force to overwrite, or --out to choose another file)", file=sys.stderr)
        return 1
    out.write_text(r.cvml, encoding="utf-8")
    s = r.stats
    print(f"read {src.name} ({r.kind}, {r.pages} page(s))")
    if r.ok:
        print(f"found {s['claims']} claims, {s['experience']} experience, {s['projects']} projects, {s['awards']} awards, "
              f"{s['education']} education, {s['skill_groups']} skill groups")
        print(f"text placed in the CVML: {r.coverage['ratio']:.0%}"
              + (f"  (not placed: {', '.join(r.coverage['words_not_placed'][:12])})" if r.coverage["words_not_placed"] else ""))
    else:
        for d in r.diagnostics:
            if d["severity"] == "error":
                print(f"error {d['code']} line {d['line']}: {d['message']}", file=sys.stderr)
    for n in r.notes:
        print(f"  [{n['level']}] {n['message']}")
    for item in r.review:
        print(f"  [review] {item}")
    if r.scan.get("issues"):
        print("what machines make of your original file:")
        for i in r.scan["issues"]:
            print(f"  - {i}")
    before = (r.scan.get("readability") or {}).get("score")
    after = (r.rebuilt or {}).get("readability")
    if before is not None and after is not None:
        print(f"readability: before (your file) {before:.1f}  ->  after (rebuilt from CVML) {after:.1f}")
        print(f"  ({r.scan['caveat']})")
    print(f"wrote {out}. All claims are `claimed`; review the CVML, then: cvml check {out}")
    return 0 if r.ok else 1


def _compose(profile) -> int:
    n = 0
    for kind, items in (("experience", profile.experience), ("project", profile.projects), ("award", profile.awards)):
        for it in items:
            name = getattr(it, "organisation", None) or getattr(it, "name", None) or it.title
            for c in it.claims:
                if c.verb:
                    n += 1
                    print(f"{kind} {name!r} (line {c.line}): {c.verb}(...)\n    -> {c.text}")
    print(f"{n} structured claim(s)")
    return 0


def _draft(args) -> int:
    from .compose import LEXICON, SLOTS, ComposeError, compose, to_cvml
    if args.list_verbs:
        by: dict[str, list[str]] = {}
        for v in {v.lemma: v for v in LEXICON.values()}.values():
            by.setdefault(v.kind, []).append(f"{v.lemma}/{v.past}")
        for kind, verbs in by.items():
            print(f"{kind:13} {', '.join(sorted(verbs))}")
        return 0
    slots: dict = {}
    for name in ("what", "for", "with", "scale", "result", "tail"):
        if getattr(args, name):
            slots[name] = getattr(args, name)
    if args.using:
        slots["using"] = [x.strip() for x in args.using.split(",") if x.strip()]
    verb = args.verb
    if args.interactive:
        verb = verb or input("verb (e.g. build, reduce, led; `cvml draft --list-verbs`): ").strip()
        hints = {"what": "what you did, as an object phrase (e.g. 'an ingestion pipeline')",
                 "using": "tools, comma-separated", "for": "who it was for", "with": "who you worked with",
                 "scale": "size or volume", "result": "outcome as a noun phrase (e.g. 'a 60% drop in latency')",
                 "tail": "your own words appended verbatim"}
        for name in ("what", "using", "for", "with", "scale", "result", "tail"):
            if name in slots:
                continue
            ans = input(f"{name} [{hints[name]}] (Enter to skip): ").strip()
            if ans:
                slots[name] = [x.strip() for x in ans.split(",") if x.strip()] if name == "using" else ans
    if not verb:
        print("error: give --verb (or use -i)", file=sys.stderr)
        return 2
    try:
        past = compose(verb, slots, "past")
        present = compose(verb, slots, "present")
        line = to_cvml(verb, slots)
    except ComposeError as e:
        print(f"error {e.code}: {e.message}", file=sys.stderr)
        return 1
    print(f"past tense:    {past}")
    print(f"present tense: {present}")
    print(f"\nCVML line (tense follows the role it sits in):\n  {line}")
    return 0


def _load_job(path: str):
    import json

    from phoenix.evaluation.reference_ats import JobSpec
    data = json.loads(Path(path).read_text())
    return JobSpec(data["title"], data["required"], data.get("preferred", []))


def _score(profile, args) -> int:
    import json
    import tempfile

    from phoenix.pdfinspect.compare import inspect
    from phoenix.scoring.representations import REPRESENTATIONS, extract_texts, materialise
    from phoenix.scoring.scorecard import format_card, score_document

    from .render.model import build_document
    from .tailor import tailor

    reps = REPRESENTATIONS if args.representations == "all" else [r.strip() for r in args.representations.split(",")]
    try:
        doc = build_document(tailor(profile, args.view), args.headings)
    except KeyError as e:
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 2
    job = _load_job(args.job) if args.job else None
    cards = []
    for rep in reps:
        try:
            with tempfile.TemporaryDirectory() as td:
                path, kind = materialise(doc, rep, Path(td), style=args.style, max_pages=args.max_pages)
                card = score_document(doc, extract_texts(path, kind), inspection=inspect(path) if kind == "pdf" else None,
                                      normalise=args.normalise, job=job, source=profile)
        except (KeyError, RuntimeError) as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        cards.append((rep, card))
    if args.json:
        print(json.dumps({rep: c.to_dict() for rep, c in cards}, indent=2))
    else:
        for rep, card in cards:
            print(format_card(card, f"[{rep}]"))
            print()
    return 0


def _optimise(profile, args) -> int:
    import json

    from .optimise import Config, optimise_presentation, suggest_content
    from .render.model import build_document
    from .render.pdf import render_pdf
    from .render.styles import STYLES
    from .tailor import tailor

    job = _load_job(args.job)
    try:
        t = tailor(profile, args.view)
    except KeyError as e:
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 2
    res = optimise_presentation(t, profile, job, target=args.target, budget=args.budget, max_pages=args.max_pages,
                                mode=args.mode)
    print(f"PRESENTATION SEARCH ({args.mode}, {len(res.trials)} trials, budget {args.budget}, "
          f"max {args.max_pages} pages)")
    for i, tr in enumerate(res.trials, 1):
        mark = "*" if tr.config == res.best else " "
        print(f" {mark}{i:3}. readability {tr.readability:6.2f}  pages {tr.pages}  {tr.config.describe()}"
              + ("" if tr.feasible else f"   [infeasible: {tr.note}]"))
    print(f"  stopped: {res.stop_reason}")
    print(f"  best: {res.best.describe()}  readability {res.best_card.readability:.2f} "
          f"(start {res.baseline_readability:.2f})")
    if res.best_card.readability - res.baseline_readability < 0.05:
        if res.trials[0].feasible:
            print("  the default presentation was already at the best this search can find; "
                  "remaining headroom is not a presentation problem")
        else:
            print("  every feasible presentation reads equally well; the change from the defaults is only what the "
                  "page budget requires")

    additions = []
    if not args.no_content:
        additions, reason, before, after = suggest_content(
            profile, args.view, job, res.best, target=args.content_target, max_pages=args.max_pages,
            max_additions=args.max_additions)
        print("\nCONTENT SELECTION (suggestions only; your source is never edited)")
        print(f"  job coverage now {before:.0%}; ceiling from your whole history {res.best_card.ceiling:.0%}")
        for i, a in enumerate(additions, 1):
            print(f"  {i}. show {a.what}\n       brings in {a.keywords or 'no new keyword'}; coverage -> {a.match_after:.0%}; "
                  f"{a.pages} page(s)")
        print(f"  stopped: {reason}")
        if additions:
            print("  to apply one, add the view's tag to that item/claim in your CVML file (you decide whether it belongs).")
        if res.best_card.absent:
            print(f"  not in your history at all (do not add unless true and evidenced): {res.best_card.absent}")
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        render_pdf(build_document(t, res.best.headings), str(out / f"{Path(args.path).stem}-{args.view}-best.pdf"),
                   style=STYLES[res.best.style],
                   font_size=round(STYLES[res.best.style].base_size - res.best.font_delta, 2))
        (out / "suggestions.json").write_text(json.dumps(
            {"best": res.best.__dict__, "readability": res.best_card.readability,
             "additions": [a.__dict__ for a in additions]}, indent=2))
        print(f"\nwrote {out}")
    return 0


def _formats() -> int:
    from .render.engine import FORMATS
    from .render.styles import HEADING_SETS, STYLES
    print("formats:")
    for f in FORMATS.values():
        print(f"  {f.name:11} {f.extension:13} {f.description}")
    print("styles (PDF/DOCX):")
    for st in STYLES.values():
        print(f"  {st.name:11} {st.description}")
    print(f"heading sets: {', '.join(HEADING_SETS)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cvml", description="CVML tools")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "dump"):
        sp = sub.add_parser(name)
        sp.add_argument("path")
    sub.add_parser("views").add_argument("path")
    sub.add_parser("formats")
    sub.add_parser("compose").add_argument("path")
    im = sub.add_parser("import")
    im.add_argument("path", help="a CV file: PDF, DOCX, TXT or Markdown")
    im.add_argument("--out", help="where to write the CVML (default: <name>.cvml in the current directory)")
    im.add_argument("--force", action="store_true", help="overwrite an existing output file")
    im.add_argument("--no-rebuild", action="store_true", help="skip the rebuilt-CV score")
    dr = sub.add_parser("draft")
    dr.add_argument("--verb", help="a lexicon verb, e.g. build, led, reduce (see `cvml draft --list-verbs`)")
    for slot in ("what", "using", "for", "with", "scale", "result", "tail"):
        dr.add_argument(f"--{slot}", help=("comma-separated list" if slot == "using" else "text"))
    dr.add_argument("--tense", choices=["past", "present"], default=None)
    dr.add_argument("-i", "--interactive", action="store_true", help="prompt for every slot not given")
    dr.add_argument("--list-verbs", action="store_true")
    sc = sub.add_parser("score")
    sc.add_argument("path")
    sc.add_argument("--view", required=True)
    sc.add_argument("--job")
    sc.add_argument("--representations", default="pdf", help="comma list or 'all': pdf,pdf+json,docx,docx>pdf,html,md,txt")
    sc.add_argument("--style", default="classic")
    sc.add_argument("--headings", default="standard")
    sc.add_argument("--max-pages", type=int, default=None)
    sc.add_argument("--normalise", action="store_true", help="model an ATS that applies Unicode normalisation")
    sc.add_argument("--json", action="store_true")
    op = sub.add_parser("optimise")
    op.add_argument("path")
    op.add_argument("--view", required=True)
    op.add_argument("--job", required=True)
    op.add_argument("--target", type=float, default=99.0, help="readability to stop at (0-100)")
    op.add_argument("--budget", type=int, default=60, help="max presentation trials")
    op.add_argument("--mode", choices=["climb", "grid"], default="climb")
    op.add_argument("--max-pages", type=int, default=2)
    op.add_argument("--content-target", type=float, default=0.95, help="job coverage to stop suggesting at (0-1)")
    op.add_argument("--max-additions", type=int, default=10)
    op.add_argument("--no-content", action="store_true", help="skip the content-selection suggestions")
    op.add_argument("--out", help="write the best-presentation PDF and suggestions.json here")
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
    b.add_argument("--formats", default="pdf,docx,json", help="comma-separated; see `cvml formats`")
    b.add_argument("--style", default="classic", help="classic | harvard | compact | modern (PDF and DOCX)")
    b.add_argument("--headings", default="standard", help="standard | short | alias")
    b.add_argument("--embed-json", action="store_true",
                   help="attach the visible content as JSON to the PDF (refused unless it mirrors the page)")
    b.add_argument("--page", choices=["letter", "a4"], default="letter")
    b.add_argument("--max-pages", type=int, default=None,
                   help="shrink the PDF font (never below 8.2pt) until it fits this many pages")
    cov = sub.add_parser("coverage")
    cov.add_argument("path")
    cov.add_argument("pdf")
    args = ap.parse_args(argv)
    if args.cmd == "formats":
        return _formats()
    if args.cmd == "draft":
        return _draft(args)
    if args.cmd == "import":
        return _import(args)

    profile, diags = load(Path(args.path).read_text(encoding="utf-8"))
    for d in diags:
        print(d.format(args.path), file=sys.stderr)
    errors = sum(d.severity == "error" for d in diags)
    if profile is None:
        print(f"{args.path}: {errors} error(s)", file=sys.stderr)
        return 1
    if args.cmd == "compose":
        return _compose(profile)
    if args.cmd == "score":
        return _score(profile, args)
    if args.cmd == "optimise":
        return _optimise(profile, args)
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
    return 0


if __name__ == "__main__":
    sys.exit(main())

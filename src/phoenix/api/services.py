"""Pure functions between the HTTP layer and the core. Nothing here touches the network, the disk (beyond per-call
temporary directories that are always removed) or global state, so every request is independent and stateless."""
from __future__ import annotations

import io
import tempfile
import zipfile
from dataclasses import asdict
from pathlib import Path

from phoenix import __version__
from phoenix.cvml import load
from phoenix.cvml.compose import LEXICON, SLOTS, ComposeError, compose, to_cvml
from phoenix.cvml.ir import Diagnostic, Profile
from phoenix.cvml.optimise import optimise_presentation, suggest_content
from phoenix.cvml.render.engine import FORMATS, BuildOptions, build_all
from phoenix.cvml.render.json_out import visible_json
from phoenix.cvml.render.model import build_document
from phoenix.cvml.render.styles import HEADING_SETS, STYLES
from phoenix.cvml.tailor import job_report, tailor
from phoenix.evaluation.reference_ats import JobSpec
from phoenix.pdfinspect.compare import inspect
from phoenix.scoring.representations import available_representations, extract_texts, materialise
from phoenix.scoring.scorecard import format_card, score_document


class UserError(ValueError):
    """The request is well-formed but cannot be satisfied (bad view, unavailable format...). Maps to HTTP 400/422."""

    def __init__(self, message: str, diagnostics: list[dict] | None = None, status: int = 400) -> None:
        super().__init__(message)
        self.diagnostics = diagnostics or []
        self.status = status


def _diag(d: Diagnostic) -> dict:
    return d.model_dump()


def load_or_raise(source: str) -> tuple[Profile, list[dict]]:
    profile, diags = load(source)
    out = [_diag(d) for d in diags]
    if profile is None:
        raise UserError("the CVML source has errors; fix them first", out, status=422)
    return profile, out


def import_cv(data: bytes, filename: str) -> dict:
    from phoenix.importer import ImportError_, import_document
    try:
        return import_document(data, filename).to_dict()
    except ImportError_ as e:
        raise UserError(str(e), status=422) from None


def config(settings) -> dict:
    return {
        "version": __version__,
        "max_upload_mb": settings.max_upload_mb,
        "import_enabled": settings.enable_import,
        "auth_required": bool(settings.api_token),
        "max_source_kb": settings.max_source_kb,
        "formats": [{"name": f.name, "extension": f.extension, "description": f.description} for f in FORMATS.values()],
        "styles": [{"name": s.name, "description": s.description} for s in STYLES.values()],
        "headings": list(HEADING_SETS),
        "representations": available_representations(),
        "verbs": sorted({v.lemma: v for v in LEXICON.values()}),
        "slots": {k: {"type": t, "required": r} for k, (t, r) in SLOTS.items()},
    }


def check(source: str) -> dict:
    profile, diags = load(source)
    out = [_diag(d) for d in diags]
    ok = profile is not None
    result = {"ok": ok, "diagnostics": out, "errors": sum(d["severity"] == "error" for d in out),
              "warnings": sum(d["severity"] == "warning" for d in out), "views": [], "composed": [], "summary": None}
    if profile:
        claims = profile.all_claims()
        result["views"] = [v.name for v in profile.views]
        result["summary"] = {"claims": len(claims), "verified": sum(c.status.value == "verified" for c in claims),
                             "experience": len(profile.experience), "projects": len(profile.projects),
                             "awards": len(profile.awards), "skills": len(profile.skills)}
        for kind, items in (("experience", profile.experience), ("project", profile.projects), ("award", profile.awards)):
            for it in items:
                name = getattr(it, "organisation", None) or getattr(it, "name", None) or it.title
                result["composed"] += [{"item": f"{kind} {name}", "line": c.line, "verb": c.verb, "text": c.text}
                                       for c in it.claims if c.verb]
    return result


def job_from(data: dict | None) -> JobSpec | None:
    if not data:
        return None
    return JobSpec(data["title"], list(data.get("required", [])), list(data.get("preferred", [])))


def _tailored(profile: Profile, view: str):
    try:
        return tailor(profile, view)
    except KeyError as e:
        raise UserError(e.args[0]) from None


def tailor_view(source: str, view: str, job: dict | None) -> dict:
    profile, diags = load_or_raise(source)
    t = _tailored(profile, view)
    doc = build_document(t)
    out = {
        "view": view,
        "sections": t.sections,
        "counts": {"experience": len(t.profile.experience), "projects": len(t.profile.projects),
                   "awards": len(t.profile.awards), "skills": len(t.profile.skills),
                   "claims": len(t.profile.all_claims())},
        "decisions": [asdict(d) for d in t.decisions],
        "document": visible_json(doc),
        "diagnostics": diags,
        "job": None,
    }
    spec = job_from(job)
    if spec:
        rep = job_report(profile, t, spec)
        out["job"] = {"title": spec.title, "covered": rep.covered, "absent": rep.absent,
                      "available": [asdict(s) for s in rep.available]}
    return out


def draft(verb: str, slots: dict) -> dict:
    try:
        return {"past": compose(verb, slots, "past"), "present": compose(verb, slots, "present"),
                "line": to_cvml(verb, slots)}
    except ComposeError as e:
        raise UserError(f"{e.code}: {e.message}", status=422) from None


def score(source: str, view: str, job: dict | None, representations: list[str], style: str, headings: str,
          normalise: bool, max_pages: int | None) -> dict:
    profile, _ = load_or_raise(source)
    doc = build_document(_tailored(profile, view), _known(headings, HEADING_SETS, "heading set"))
    _known(style, STYLES, "style")
    spec = job_from(job)
    available = available_representations()
    out = {}
    for rep in representations:
        if rep not in available:
            raise UserError(f"representation {rep!r} is not available here (available: {available})")
        with tempfile.TemporaryDirectory() as td:
            path, kind = materialise(doc, rep, Path(td), style=style, max_pages=max_pages)
            card = score_document(doc, extract_texts(path, kind), inspection=inspect(path) if kind == "pdf" else None,
                                  normalise=normalise, job=spec, source=profile)
        out[rep] = {"card": card.to_dict(), "text": format_card(card, f"[{rep}]")}
    return out


def _known(name: str, table: dict, what: str) -> str:
    if name not in table:
        raise UserError(f"unknown {what} {name!r}; available: {sorted(table)}")
    return name


def optimise(source: str, view: str, job: dict, target: float, budget: int, max_pages: int, mode: str,
             content: bool, content_target: float, max_additions: int, max_budget: int) -> dict:
    profile, _ = load_or_raise(source)
    t = _tailored(profile, view)
    spec = job_from(job)
    res = optimise_presentation(t, profile, spec, target=target, budget=min(budget, max_budget), max_pages=max_pages,
                                mode=mode)
    out = {
        "stop_reason": res.stop_reason,
        "baseline_readability": res.baseline_readability,
        "best": {**res.best.__dict__, "readability": res.best_card.readability, "band": res.best_card.band},
        "trials": [{"config": tr.config.__dict__, "describe": tr.config.describe(), "readability": tr.readability,
                    "pages": tr.pages, "feasible": tr.feasible} for tr in res.trials],
        "ceiling": res.best_card.ceiling, "absent": res.best_card.absent,
        "content": None,
    }
    if content:
        adds, reason, before, after = suggest_content(profile, view, spec, res.best, target=content_target,
                                                      max_pages=max_pages, max_additions=max_additions)
        out["content"] = {"stop_reason": reason, "before": before, "after": after,
                          "additions": [a.__dict__ for a in adds]}
    return out


def _build(source: str, view: str, formats: list[str], style: str, headings: str, max_pages: int | None,
           embed_json: bool, out_dir: str):
    profile, _ = load_or_raise(source)
    t = _tailored(profile, view)
    _known(style, STYLES, "style")
    _known(headings, HEADING_SETS, "heading set")
    try:
        return build_all(t, formats, out_dir, f"cv-{view}", BuildOptions(
            style=style, headings=headings, max_pages=max_pages, embed_json=embed_json, source_text=source))
    except KeyError as e:
        raise UserError(e.args[0]) from None
    except (RuntimeError, ValueError) as e:  # unsupported characters, mirror check
        raise UserError(str(e), status=422) from None


def build_zip(source: str, view: str, formats: list[str], style: str, headings: str, max_pages: int | None,
              embed_json: bool) -> bytes:
    with tempfile.TemporaryDirectory() as td:
        results = _build(source, view, formats, style, headings, max_pages, embed_json, td)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for r in results:
                z.write(r.path, arcname=Path(r.path).name)
            notes = [f"{Path(r.path).name}: {'; '.join(r.notes)}" for r in results if r.notes]
            if notes:
                z.writestr("NOTES.txt", "\n".join(notes) + "\n")
        return buf.getvalue()


def preview_pages(source: str, view: str, style: str, headings: str, max_pages: int | None, dpi: int = 100) -> dict:
    """Render the PDF to PNG pages (data URIs). Images work in every browser and need no PDF viewer or frame."""
    import base64

    import pymupdf
    with tempfile.TemporaryDirectory() as td:
        result = _build(source, view, ["pdf"], style, headings, max_pages, False, td)[0]
        report = inspect(result.path)
        pages = []
        with pymupdf.open(result.path) as pdf:
            for page in pdf:
                png = page.get_pixmap(dpi=dpi).tobytes("png")
                pages.append("data:image/png;base64," + base64.b64encode(png).decode())
        return {"pages": pages, "page_count": len(pages), "notes": result.notes, "ok": result.ok,
                "findings": [{"severity": f.severity, "code": f.code, "message": f.message} for f in report.findings]}

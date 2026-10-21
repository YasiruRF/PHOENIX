"""Import an existing CV (PDF, DOCX, text, Markdown) into CVML, scan it, and rebuild it for a before/after comparison.

    result = import_document(data, "my_cv.pdf")
    result.cvml        # CVML source to review and edit
    result.scan        # what machines make of the ORIGINAL file
    result.rebuilt     # how the CVML version reads once rebuilt

The importer is a best-effort reader. It never invents content, marks everything `claimed`, flags what it had to guess,
and reports how much of the original text it could place.
"""
from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from phoenix.cvml import load
from phoenix.cvml.coverage import compare, tokens
from phoenix.cvml.render.model import HEADINGS, build_document
from phoenix.cvml.render.pdf import fit_pdf
from phoenix.cvml.tailor import tailor
from phoenix.evaluation.reference_ats import classify, extract_fields
from phoenix.pdfinspect.compare import inspect
from phoenix.pdfinspect.extractors import EXTRACTORS
from phoenix.scoring.scorecard import score_document

from .emit import emit
from .extract import ImportError_, extract
from .parse import SECTIONS, parse

__all__ = ["import_document", "ImportResult", "ImportError_"]

_STRUCTURAL = ({w for names in SECTIONS.values() for n in names for w in n.split()} |
               {w for h in HEADINGS.values() for w in h.lower().replace("&", " ").split()} |
               {"jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec", "present", "ongoing",
                "current", "expected", "january", "february", "march", "april", "june", "july", "august", "september",
                "october", "november", "december"})


@dataclass
class ImportResult:
    ok: bool
    cvml: str
    kind: str
    pages: int
    diagnostics: list[dict] = field(default_factory=list)
    notes: list[dict] = field(default_factory=list)
    review: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    coverage: dict = field(default_factory=dict)
    scan: dict = field(default_factory=dict)
    rebuilt: dict | None = None

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def _scan_original(data: bytes, ex, doc, profile) -> dict:
    """What machines make of the uploaded file itself."""
    scan: dict = {"kind": ex.kind, "pages": ex.pages, "findings": [], "issues": [], "agreement": None,
                  "per_extractor": {}, "readability": None, "caveat": (
                      "Scored against what the importer understood the file to say, so content the importer missed is "
                      "invisible to this number. Use it to compare extractors and layouts, not as an absolute grade.")}
    texts: dict[str, str] = {}
    insp = None
    if ex.kind == "pdf":
        with tempfile.TemporaryDirectory() as td:
            path = str(Path(td) / "upload.pdf")
            Path(path).write_bytes(data)
            insp = inspect(path)
            texts = {n: fn(path).text for n, fn in EXTRACTORS.items()}
        scan["findings"] = [{"severity": f.severity, "code": f.code, "message": f.message} for f in insp.findings]
        scan["agreement"] = round(min(insp.extraction_similarity.values()), 3) if insp.extraction_similarity else None
    else:
        texts = {"text": ex.raw_text}
    core = ["SUMMARY", "SKILLS", "EXPERIENCE", "EDUCATION"]
    for name, text in texts.items():
        cls = classify(text)
        fields = extract_fields(text, cls)
        scan["per_extractor"][name] = {"sections": list(cls.sections), "missing_core": [s for s in core if s not in cls.sections],
                                       "email": fields.email, "phone": fields.phone, "words": len(text.split())}
    issues = scan["issues"]
    for f in scan["findings"]:
        issues.append(f["message"])
    if scan["agreement"] is not None and scan["agreement"] < 0.9:
        issues.append(f"Different parsers return noticeably different text from this file (agreement {scan['agreement']:.2f}); "
                      "reading order may be scrambled for some systems.")
    missing = sorted({s for p in scan["per_extractor"].values() for s in p["missing_core"]})
    if missing:
        issues.append(f"Section(s) a simple parser did not recognise: {', '.join(m.title() for m in missing)}. "
                      "Unusual heading wording is the usual cause.")
    for fld in ("email", "phone"):
        who = [n for n, p in scan["per_extractor"].items() if not p[fld]]
        if who and len(who) == len(scan["per_extractor"]) and getattr(profile.person, fld, None):
            issues.append(f"No parser extracted the {fld} as a contact field.")
        elif who:
            issues.append(f"The {fld} was not extracted by: {', '.join(who)}.")
    try:
        card = score_document(doc, texts, inspection=insp)
        scan["readability"] = {"score": card.readability, "band": card.band, "components": card.components}
    except Exception:  # scoring is advisory; never fail an import because of it
        scan["readability"] = None
    return scan


def _rebuild(profile, pages: int) -> dict | None:
    try:
        t = tailor(profile, "main")
        doc = build_document(t)
        with tempfile.TemporaryDirectory() as td:
            path = str(Path(td) / "rebuilt.pdf")
            fit = fit_pdf(doc, path, max(1, pages))
            insp = inspect(path)
            texts = {n: fn(path).text for n, fn in EXTRACTORS.items()}
        card = score_document(doc, texts, inspection=insp)
        return {"readability": card.readability, "band": card.band, "components": card.components, "pages": fit.pages,
                "font_size": fit.font_size, "fits": fit.fits,
                "findings": [{"severity": f.severity, "code": f.code, "message": f.message} for f in insp.findings]}
    except Exception:
        return None


def import_document(data: bytes, filename: str = "", rebuild: bool = True) -> ImportResult:
    ex = extract(data, filename)
    cv = parse(ex)
    cvml, extra = emit(cv, filename)
    notes = [{"level": n.level, "message": n.message} for n in cv.notes] + [{"level": "info", "message": m} for m in extra]
    profile, diags = load(cvml)
    result = ImportResult(ok=profile is not None, cvml=cvml, kind=ex.kind, pages=ex.pages,
                          diagnostics=[d.model_dump() for d in diags], notes=notes,
                          review=[ln.split("REVIEW:", 1)[1].strip() for ln in cvml.splitlines() if "REVIEW:" in ln])
    if profile is None:
        return result
    claims = profile.all_claims()
    result.stats = {"claims": len(claims), "experience": len(profile.experience), "projects": len(profile.projects),
                    "awards": len(profile.awards), "education": len(profile.education), "skill_groups": len(profile.skills),
                    "review_items": len(result.review), "not_imported_sections": [h for h, _ in cv.other]}
    raw = re.sub(r"-[ \t]*\n[ \t]*(?=[a-z])", "-", ex.raw_text)     # "real-" / "time" across a line break is one word
    only_file, only_cvml = compare(profile, raw)
    lost = sorted(t for t in only_file if t not in _STRUCTURAL and not re.fullmatch(r"\d{1,2}/\d{4}|\d{4}(-\d{2})?", t))
    total = max(1, len({t for t in tokens(raw) if t not in _STRUCTURAL}))
    result.coverage = {"ratio": round(1 - len(lost) / total, 3), "words_not_placed": lost[:60],
                       "note": "Word-level check: it finds dropped text, not misplaced text."}
    doc = build_document(tailor(profile, "main"))
    result.scan = _scan_original(data, ex, doc, profile)
    if rebuild:
        result.rebuilt = _rebuild(profile, ex.pages)
    return result

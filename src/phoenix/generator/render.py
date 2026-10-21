"""Render a CandidateProfile to PDF according to a VariantSpec.

Everything drawn is visible, ordinary text. The generator has no hidden-text,
white-on-white, metadata-stuffing or active-content mode, and PDFs are marked
as synthetic (see SYNTHETIC_MARKER) so the external-testing gate can refuse
anything else. See docs/scope-and-ethics.md.

Output is byte-deterministic (reportlab `invariant`), so a hash identifies a
document and repeated runs test the parser, not the generator.
"""
from __future__ import annotations

import os
import unicodedata

from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from .profile import CandidateProfile
from .variants import HEADINGS, VariantSpec

SYNTHETIC_MARKER = "PHOENIX-SYNTHETIC-TEST-DOCUMENT"

_DEJAVU_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/Library/Fonts"]


def dejavu_available() -> bool:
    return any(os.path.exists(os.path.join(d, "DejaVuSans.ttf")) for d in _DEJAVU_DIRS)


def _fonts(name: str) -> tuple[str, str]:
    if name == "helvetica":
        return "Helvetica", "Helvetica-Bold"
    for d in _DEJAVU_DIRS:
        regular, bold = os.path.join(d, "DejaVuSans.ttf"), os.path.join(d, "DejaVuSans-Bold.ttf")
        if os.path.exists(regular) and os.path.exists(bold):
            if "DejaVuSans" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("DejaVuSans", regular))
                pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", bold))
            return "DejaVuSans", "DejaVuSans-Bold"
    raise RuntimeError("DejaVu Sans not found; encoding experiments need it (see docs/REPRODUCING.md)")


def apply_encoding(text: str, encoding: str) -> str:
    if encoding == "none":
        return text
    if encoding == "nbsp":
        return text.replace(" ", " ")
    if encoding == "ligatures":
        return text.replace("ffi", "ﬃ").replace("fi", "ﬁ").replace("fl", "ﬂ").replace("ff", "ﬀ")
    if encoding == "hyphens":
        return text.replace("-", "‑")
    if encoding == "nfd":
        return unicodedata.normalize("NFD", text)
    raise ValueError(encoding)


class _Writer:
    """Wrap, encode and draw lines; the encoding is applied to content, not bullet markers."""

    def __init__(self, c: canvas.Canvas, spec: VariantSpec, x: float, y: float, width: float,
                 bottom: float, top: float | None = None, paginate: bool = False) -> None:
        self.c, self.spec, self.x, self.y, self.w = c, spec, x, y, width
        self.bottom, self.top, self.paginate = bottom, top, paginate
        self.regular, self.bold = _fonts(spec.font)

    def line(self, text: str, bold: bool = False, size: int = 10, gap: float | None = None,
             prefix: str = "") -> None:
        font = self.bold if bold else self.regular
        gap = size + 4 if gap is None else gap
        parts = simpleSplit(prefix + text, font, size, self.w)
        for i, part in enumerate(parts):
            if i == 0 and prefix:
                part = prefix + apply_encoding(part[len(prefix):], self.spec.encoding)
            else:
                part = apply_encoding(part, self.spec.encoding)
            if self.paginate and self.y < self.bottom:
                self.c.showPage()
                self.y = self.top
            self.c.setFont(font, size)
            self.c.drawString(self.x, self.y, part)
            self.y -= gap

    def space(self, pts: float) -> None:
        self.y -= pts


def _new_canvas(path: str) -> canvas.Canvas:
    c = canvas.Canvas(path, pagesize=LETTER, invariant=1)
    c.setSubject(SYNTHETIC_MARKER)
    c.setTitle("Synthetic test CV")
    return c


def _section(w: _Writer, profile: CandidateProfile, key: str, heading: str, compact: bool = False) -> None:
    s = 9 if compact else 10
    w.line(heading, bold=True, size=12, gap=16)
    if key == "SUMMARY":
        w.line(profile.summary, size=s, gap=s + 4 if compact else 18)
    elif key == "SKILLS":
        if compact:
            for skill in profile.skills:
                w.line(skill, size=s)
        else:
            w.line(", ".join(profile.skills), size=s, gap=18)
    elif key == "EXPERIENCE":
        bullet = w.spec.bullet_char + " "
        for exp in profile.experience:
            w.line(f"{exp.title} — {exp.company}" + ("" if compact else f" ({exp.start} to {exp.end})"),
                   bold=True, size=11 if not compact else 10, gap=14)
            if compact:
                w.line(f"{exp.start} to {exp.end}", size=s)
            for b in exp.bullets:
                w.line(b, size=s, gap=s + 4 if compact else 14, prefix=bullet)
            w.space(4)
    elif key == "EDUCATION":
        for edu in profile.education:
            if compact:
                w.line(edu.degree, size=s)
                w.line(f"{edu.school} ({edu.year})", size=s)
            else:
                w.line(f"{edu.degree}, {edu.school} ({edu.year})", size=s, gap=14)


def render(profile: CandidateProfile, path: str, spec: VariantSpec | None = None) -> str:
    spec = spec or VariantSpec()
    heads = HEADINGS[spec.heading_style]
    c = _new_canvas(path)
    width, height = LETTER

    if spec.layout == "single":
        margin = 0.75 * inch
        w = _Writer(c, spec, margin, height - margin, width - 2 * margin, margin, height - margin, paginate=True)
        w.line(profile.name, bold=True, size=16, gap=20)
        w.line(f"{profile.email}  |  {profile.phone}", gap=20)
        for key in spec.section_order:
            _section(w, profile, key, heads[key])
    else:
        # Two independent text columns. section_order is ignored: placement is fixed.
        margin = 0.6 * inch
        right_x = width * 0.62
        left = _Writer(c, spec, margin, height - margin, right_x - margin - 0.3 * inch, margin)
        right = _Writer(c, spec, right_x, height - margin, width - margin - right_x, margin)
        left.line(profile.name, bold=True, size=16)
        left.line(f"{profile.email} | {profile.phone}", size=9)
        left.space(6)
        for key in ("SUMMARY", "EXPERIENCE"):
            _section(left, profile, key, heads[key], compact=True)
            left.space(6)
        for key in ("SKILLS", "EDUCATION"):
            _section(right, profile, key, heads[key], compact=True)
            right.space(6)

    c.save()
    return path


def render_single_column(profile: CandidateProfile, path: str) -> str:
    return render(profile, path, VariantSpec())


def render_two_column(profile: CandidateProfile, path: str) -> str:
    return render(profile, path, VariantSpec(layout="two_column"))

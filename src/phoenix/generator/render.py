"""Render a CandidateProfile to PDF in layouts with known ATS-compatibility properties.

Two renderers of the SAME profile, used for differential testing (does layout
alone change extraction/scoring?) and for producing a genuinely ATS-safe CV:

- render_single_column: the layout documented best practice recommends
  (linear reading order, standard fonts, real text, no tables for content).
- render_two_column: a common "designer" layout that frequently scrambles
  reading order when linearized by a text extractor.

Neither renderer embeds hidden text, white-on-white text, metadata keyword
stuffing, or any content invisible to a human reader. That kind of trick is
out of scope for this project (see docs/scope-and-ethics.md) and is also
routinely detected and penalized by modern ATS rather than rewarded.
"""
from __future__ import annotations

from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit

from .profile import CandidateProfile

FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"


def render_single_column(profile: CandidateProfile, path: str) -> str:
    """Standard-practice ATS-safe layout: one column, top-to-bottom reading order."""
    c = canvas.Canvas(path, pagesize=LETTER)
    width, height = LETTER
    margin = 0.75 * inch
    x = margin
    y = height - margin

    max_w = width - 2 * margin

    def line(text: str, font: str = FONT, size: int = 10, gap: float = 14) -> None:
        nonlocal y
        for part in simpleSplit(text, font, size, max_w):
            if y < margin:
                c.showPage()
                y = height - margin
            c.setFont(font, size)
            c.drawString(x, y, part)
            y -= gap

    line(profile.name, FONT_BOLD, 16, 20)
    line(f"{profile.email}  |  {profile.phone}", FONT, 10, 20)

    line("SUMMARY", FONT_BOLD, 12, 16)
    line(profile.summary, FONT, 10, 18)

    line("SKILLS", FONT_BOLD, 12, 16)
    line(", ".join(profile.skills), FONT, 10, 18)

    line("EXPERIENCE", FONT_BOLD, 12, 16)
    for exp in profile.experience:
        line(f"{exp.title} — {exp.company} ({exp.start} to {exp.end})", FONT_BOLD, 11, 14)
        for bullet in exp.bullets:
            line(f"- {bullet}", FONT, 10, 14)
        y -= 4

    line("EDUCATION", FONT_BOLD, 12, 16)
    for edu in profile.education:
        line(f"{edu.degree}, {edu.school} ({edu.year})", FONT, 10, 14)

    c.save()
    return path


def render_two_column(profile: CandidateProfile, path: str) -> str:
    """A visually common layout that places skills/education in a side column.

    Text is drawn in two independent x-regions. A naive top-to-bottom text
    extractor commonly interleaves the columns, scrambling reading order even
    though every word is still present verbatim -- this is the discrepancy
    the research toolkit is built to detect, not to exploit.
    """
    c = canvas.Canvas(path, pagesize=LETTER)
    width, height = LETTER
    margin = 0.6 * inch
    left_x = margin
    right_x = width * 0.62
    y_left = height - margin
    y_right = height - margin

    left_w = right_x - left_x - 0.3 * inch
    right_w = width - margin - right_x

    def line(x: float, y: float, text: str, font: str = FONT, size: int = 10) -> float:
        max_w = left_w if x == left_x else right_w
        for part in simpleSplit(text, font, size, max_w):
            c.setFont(font, size)
            c.drawString(x, y, part)
            y -= size + 4
        return y

    y_left = line(left_x, y_left, profile.name, FONT_BOLD, 16)
    y_left = line(left_x, y_left, f"{profile.email} | {profile.phone}", FONT, 9)
    y_left -= 6
    y_left = line(left_x, y_left, "SUMMARY", FONT_BOLD, 12)
    y_left = line(left_x, y_left, profile.summary, FONT, 9)
    y_left -= 6
    y_left = line(left_x, y_left, "EXPERIENCE", FONT_BOLD, 12)
    for exp in profile.experience:
        y_left = line(left_x, y_left, f"{exp.title} — {exp.company}", FONT_BOLD, 10)
        y_left = line(left_x, y_left, f"{exp.start} to {exp.end}", FONT, 9)
        for bullet in exp.bullets:
            y_left = line(left_x, y_left, f"- {bullet}", FONT, 9)
        y_left -= 4

    y_right = line(right_x, y_right, "SKILLS", FONT_BOLD, 12)
    for skill in profile.skills:
        y_right = line(right_x, y_right, skill, FONT, 9)
    y_right -= 6
    y_right = line(right_x, y_right, "EDUCATION", FONT_BOLD, 12)
    for edu in profile.education:
        y_right = line(right_x, y_right, edu.degree, FONT, 9)
        y_right = line(right_x, y_right, f"{edu.school} ({edu.year})", FONT, 9)

    c.save()
    return path

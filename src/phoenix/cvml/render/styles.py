"""Style presets and heading vocabularies.

Every preset is a single flowing column of real text. Multi-column "designer" layouts are deliberately not offered: they
are the layouts most likely to scramble reading order in real parsers, and a style engine should not make the risky choice
the easy one.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Style:
    name: str
    description: str
    font: str = "helvetica"          # helvetica | times
    base_size: float = 9.2
    heading_case: str = "upper"      # upper | title
    heading_rule: bool = True
    centered_header: bool = False
    spacing: float = 1.0             # multiplier on vertical gaps
    name_extra: float = 9            # name size above base


STYLES: dict[str, Style] = {
    "classic": Style("classic", "Sans-serif, upper-case headings with rules (default)"),
    "harvard": Style("harvard", "Serif, title-case headings with rules, centred header", font="times", base_size=10,
                     heading_case="title", centered_header=True),
    "compact": Style("compact", "Sans-serif, tight spacing for one-page CVs", base_size=8.8, spacing=0.7),
    "modern": Style("modern", "Sans-serif, title-case headings, no rules, larger name", heading_case="title",
                    heading_rule=False, name_extra=11, spacing=1.15),
}

HEADING_SETS: dict[str, dict[str, str]] = {
    "standard": {
        "summary": "Professional Summary", "education": "Education", "skills": "Technical Skills",
        "experience": "Professional Experience", "leadership": "Leadership & Community", "projects": "Projects",
        "awards": "Competitions & Awards",
    },
    "short": {
        "summary": "Summary", "education": "Education", "skills": "Skills", "experience": "Experience",
        "leadership": "Leadership", "projects": "Projects", "awards": "Awards",
    },
    "alias": {
        "summary": "Profile", "education": "Education", "skills": "Core Skills", "experience": "Work History",
        "leadership": "Leadership", "projects": "Selected Projects", "awards": "Achievements",
    },
}


def get_style(name: str) -> Style:
    if name not in STYLES:
        raise KeyError(f"unknown style {name!r}; available: {sorted(STYLES)}")
    return STYLES[name]

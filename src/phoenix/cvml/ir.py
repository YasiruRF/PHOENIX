"""CVML intermediate representation.

Every claim carries a verification status that comes only from the source file.
Nothing in this package promotes `claimed` to `verified`.
"""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Literal

from pydantic import BaseModel


class Status(str, Enum):
    CLAIMED = "claimed"
    VERIFIED = "verified"


class PartialDate(BaseModel, frozen=True):
    year: int
    month: int | None = None

    def __str__(self) -> str:
        return f"{self.year:04d}-{self.month:02d}" if self.month else f"{self.year:04d}"

    def start_of(self) -> date:
        return date(self.year, self.month or 1, 1)

    def end_of(self) -> date:
        """Last day of the period the date denotes (a bare year means the whole year)."""
        if self.month is None:
            return date(self.year, 12, 31)
        nxt = date(self.year + (self.month == 12), self.month % 12 + 1, 1)
        return date.fromordinal(nxt.toordinal() - 1)


class Diagnostic(BaseModel):
    severity: Literal["error", "warning"]
    code: str
    message: str
    line: int
    col: int

    def format(self, path: str = "<input>") -> str:
        return f"{path}:{self.line}:{self.col}: {self.severity} {self.code}: {self.message}"


class Claim(BaseModel):
    text: str
    verb: str | None = None                      # canonical verb, if the claim was composed from slots
    slots: dict[str, str | list[str]] = {}       # the author's slot values, if composed
    status: Status = Status.CLAIMED
    evidence: list[str] = []
    uses: list[str] = []
    tags: list[str] = []
    line: int = 0


class Person(BaseModel):
    name: str
    email: str
    phone: str | None = None
    location: str | None = None
    headline: str | None = None
    summary: str | None = None
    links: list[str] = []


class Education(BaseModel):
    institution: str
    degree: str | None = None
    start: PartialDate | None = None
    end: PartialDate | None = None
    current: bool = False  # `end: present` was written
    location: str | None = None
    notes: str | None = None
    line: int = 0


class Experience(BaseModel):
    organisation: str
    role: str
    kind: Literal["work", "volunteer", "leadership"] = "work"
    tags: list[str] = []
    start: PartialDate | None = None
    end: PartialDate | None = None
    current: bool = False  # `end: present` was written
    location: str | None = None
    stack: list[str] = []
    claims: list[Claim] = []
    line: int = 0


class Project(BaseModel):
    name: str
    group: str | None = None
    tags: list[str] = []
    role: str | None = None
    start: PartialDate | None = None
    end: PartialDate | None = None
    current: bool = False
    link: str | None = None
    stack: list[str] = []
    team: str | None = None
    claims: list[Claim] = []
    line: int = 0


class SkillGroup(BaseModel):
    category: str
    items: list[str]
    tags: list[str] = []


class Award(BaseModel):
    title: str
    tags: list[str] = []
    issuer: str | None = None
    date: PartialDate | None = None
    end: PartialDate | None = None
    current: bool = False
    detail: str | None = None
    claims: list[Claim] = []
    line: int = 0


SECTIONS = ("summary", "education", "skills", "experience", "leadership", "projects", "awards")


class View(BaseModel):
    """An authored audience: which tagged content applies, plus its own headline/summary text."""

    name: str
    tags: list[str]
    headline: str | None = None
    summary: str | None = None
    sections: list[str] = list(SECTIONS)
    order: list[str] = []  # item names (prefixes) to list first, in this order
    line: int = 0


class Profile(BaseModel):
    version: str = "0.3"
    person: Person
    education: list[Education] = []
    experience: list[Experience] = []
    projects: list[Project] = []
    skills: list[SkillGroup] = []
    awards: list[Award] = []
    views: list[View] = []

    def all_claims(self) -> list[Claim]:
        out: list[Claim] = []
        for group in (*self.experience, *self.projects, *self.awards):
            out.extend(group.claims)
        return out

    def declared_skills(self) -> list[str]:
        seen: dict[str, str] = {}
        for g in self.skills:
            for s in g.items:
                seen.setdefault(s.lower(), s)
        return list(seen.values())

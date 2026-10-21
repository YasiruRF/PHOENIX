"""Synthetic candidate profile — the single source of truth for a generated CV.

Every rendering (single-column, two-column, etc.) of one profile must contain
exactly the same claims. This is what lets differential testing attribute a
scoring change to layout rather than content.
"""
from __future__ import annotations

from pydantic import BaseModel


class Experience(BaseModel):
    title: str
    company: str
    start: str
    end: str
    bullets: list[str]


class Education(BaseModel):
    degree: str
    school: str
    year: str


class CandidateProfile(BaseModel):
    name: str
    email: str
    phone: str
    summary: str
    skills: list[str]
    experience: list[Experience]
    education: list[Education]

    def all_text(self) -> str:
        """Flatten every claim in the profile into one string, for equivalence checks."""
        parts = [self.name, self.summary, *self.skills]
        for exp in self.experience:
            parts += [exp.title, exp.company, exp.start, exp.end, *exp.bullets]
        for edu in self.education:
            parts += [edu.degree, edu.school, edu.year]
        return "\n".join(parts)


SAMPLE_PROFILE = CandidateProfile(
    name="Jordan Avery",
    email="jordan.avery@example.com",
    phone="+1-555-0100",
    summary=(
        "Backend engineer with 5 years building distributed data pipelines in "
        "Python and Go, focused on reliability and observability."
    ),
    skills=["Python", "Go", "Kubernetes", "PostgreSQL", "Kafka", "Confluent", "Terraform", "AWS"],
    experience=[
        Experience(
            title="Senior Backend Engineer",
            company="Riverline Data",
            start="2022-03",
            end="Present",
            bullets=[
                "Designed a Kafka-based ingestion pipeline processing 40M events/day.",
                "Migrated a monolith's billing module to a Go microservice, cutting p99 latency by 60%.",
                "Introduced Terraform-managed infrastructure across 3 AWS accounts.",
            ],
        ),
        Experience(
            title="Backend Engineer",
            company="Lattice Works",
            start="2019-06",
            end="2022-02",
            bullets=[
                "Built REST and gRPC APIs in Python for an internal analytics platform.",
                "Owned on-call rotation for a PostgreSQL-backed service with 99.95% uptime.",
            ],
        ),
    ],
    education=[Education(degree="B.Sc. Computer Science", school="Universit\u00e9 de Montr\u00e9al", year="2019")],
)

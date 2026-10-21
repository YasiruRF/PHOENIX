"""Failure classification (Milestone 4).

Rules are explicit and stage-ordered so a failure is attributed to the
earliest stage that lost information; downstream score changes are then
consequences, not separate findings -- unless the score moves with no
upstream loss, which is an evaluation inconsistency.
"""
from __future__ import annotations

from phoenix.store.models import Failure, Metrics


def severity(score_delta: float) -> str:
    d = abs(score_delta)
    return "high" if d >= 0.25 else "medium" if d >= 0.10 else "low"


def classify_failures(base: Metrics, var: Metrics, reproducible: bool) -> list[Failure]:
    delta = var.score - base.score
    sev = severity(delta)
    out: list[Failure] = []

    if not reproducible:
        out.append(Failure(failure_class="NONDETERMINISTIC", stage="all", severity="high",
                           explanation="Repeated runs of the identical document gave different results."))

    if var.parse_recall < base.parse_recall:
        if var.words_sha256 == base.words_sha256:
            out.append(Failure(
                failure_class="PARSE_CORRUPTION", stage="parse", severity=sev,
                explanation=f"{len(var.parse_missing)} claim(s) are present but extracted under different "
                            f"code points than the source text, so exact matching fails: {var.parse_missing[:3]}"))
        else:
            out.append(Failure(
                failure_class="PARSE_OMISSION", stage="parse", severity=sev,
                explanation=f"{len(var.parse_missing)} claim(s) are missing from extracted text: {var.parse_missing[:3]}"))

    if var.interleaved_sections and not base.interleaved_sections:
        out.append(Failure(
            failure_class="PARSE_REORDER", stage="parse", severity=sev,
            explanation=f"Reading order interleaves content of different sections: {var.interleaved_sections}"))

    upstream_parse = var.parse_recall < base.parse_recall
    if var.classify_recall < base.classify_recall and not upstream_parse:
        extra = f" Sections no longer found: {sorted(set(var.missing_sections) - set(base.missing_sections))}." \
            if var.missing_sections != base.missing_sections else ""
        out.append(Failure(
            failure_class="CLASSIFY_MISLABEL", stage="classify", severity=sev,
            explanation=f"Content was extracted but filed under the wrong section "
                        f"(classify recall {base.classify_recall:.2f} -> {var.classify_recall:.2f}).{extra}"))
    elif (var.skills_recall < base.skills_recall or (base.contact_ok and not var.contact_ok)) and not upstream_parse:
        out.append(Failure(
            failure_class="CLASSIFY_MISLABEL", stage="classify", severity=sev,
            explanation=f"Structured fields degraded (skills recall {base.skills_recall:.2f} -> "
                        f"{var.skills_recall:.2f}, contact ok {base.contact_ok} -> {var.contact_ok})."))

    upstream_loss = bool(out) and any(f.stage in ("parse", "classify") for f in out)
    if abs(delta) > 1e-9 and not upstream_loss and reproducible:
        out.append(Failure(
            failure_class="EVAL_INCONSISTENT", stage="evaluate", severity=sev,
            explanation=f"Score moved {base.score:.2f} -> {var.score:.2f} although parsing and classification "
                        "were unchanged. For the reference ATS this indicates a scorer bug."))
    return out

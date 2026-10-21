from pathlib import Path

import pytest

from phoenix.evaluation.ground_truth import score_against_truth
from phoenix.evaluation.reference_ats import JobSpec, ReferenceATS, classify, evaluate
from phoenix.generator.profile import SAMPLE_PROFILE
from phoenix.generator.render import render_single_column, render_two_column

JOB = JobSpec(
    title="Backend Engineer",
    required=["Python", "Go", "Kafka"],
    preferred=["Terraform", "Rust"],
)


@pytest.fixture
def single(tmp_path: Path) -> str:
    return render_single_column(SAMPLE_PROFILE, str(tmp_path / "single.pdf"))


@pytest.fixture
def two_col(tmp_path: Path) -> str:
    return render_two_column(SAMPLE_PROFILE, str(tmp_path / "two.pdf"))


def test_classify_handles_header_aliases() -> None:
    text = "Name\nPROFESSIONAL SUMMARY\nx\nTECHNICAL SKILLS\nPython\nWORK EXPERIENCE\ny\nEDUCATION\nz\nCOMPETITIONS & AWARDS\nw"
    r = classify(text)
    assert r.missing_sections == []
    assert "AWARDS" in r.sections


def test_keyword_matching_uses_word_boundaries() -> None:
    r = classify("SKILLS\nGoogle Cloud, CAD\nSUMMARY\nx\nEXPERIENCE\ny\nEDUCATION\nz")
    result = evaluate(r, ["Go", "C"])
    assert result.missing_keywords == ["Go", "C"]


def test_pipeline_exposes_each_stage(single: str) -> None:
    trace = ReferenceATS().run(single, JOB)
    assert trace.parse.word_count > 50
    assert trace.classify.classification.missing_sections == []
    assert trace.classify.fields.email == SAMPLE_PROFILE.email
    assert trace.evaluate.required_missing == []
    assert trace.evaluate.preferred_missing == ["Rust"]
    # required weight 2 each (3 -> 6), preferred weight 1 each (1 of 2) -> 7/8
    assert trace.evaluate.score == pytest.approx(7 / 8)


def test_pipeline_is_deterministic(single: str) -> None:
    a = ReferenceATS().run(single, JOB)
    b = ReferenceATS().run(single, JOB)
    assert a.parse.text_sha256 == b.parse.text_sha256
    assert a.evaluate.score == b.evaluate.score


def test_ground_truth_single_column_is_perfect(single: str) -> None:
    gt = score_against_truth(ReferenceATS().run(single, JOB), SAMPLE_PROFILE)
    assert gt.parse_recall == 1.0
    assert gt.classify_recall == 1.0
    assert gt.skills_recall == 1.0
    assert gt.failing_stage is None


def test_two_column_has_every_claim_parsed(two_col: str) -> None:
    """Content equivalence: layout must not drop claims at the parse stage."""
    gt = score_against_truth(ReferenceATS().run(two_col, JOB), SAMPLE_PROFILE)
    assert gt.parse_missing == []


def test_stage_attribution_separates_parse_from_classify(two_col: str, single: str) -> None:
    s = score_against_truth(ReferenceATS().run(single, JOB), SAMPLE_PROFILE)
    t = score_against_truth(ReferenceATS().run(two_col, JOB), SAMPLE_PROFILE)
    # whatever the two-column layout costs, it must never be worse than "not parsed at all"
    assert t.parse_recall == 1.0
    assert t.classify_recall <= s.classify_recall


def test_unknown_extractor_rejected() -> None:
    with pytest.raises(ValueError):
        ReferenceATS("nope")

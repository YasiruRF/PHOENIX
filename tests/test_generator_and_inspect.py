from pathlib import Path

from phoenix.generator.profile import SAMPLE_PROFILE
from phoenix.generator.render import render_single_column, render_two_column
from phoenix.pdfinspect.compare import inspect
from phoenix.pdfinspect.extractors import extract_with_pymupdf
from phoenix.evaluation.reference_ats import classify, evaluate


def test_single_column_renders_and_is_reliable(tmp_path: Path) -> None:
    path = render_single_column(SAMPLE_PROFILE, str(tmp_path / "single.pdf"))
    report = inspect(path)
    assert report.is_reliable
    assert not any(f.severity == "blocker" for f in report.findings)


def test_single_column_extracts_all_skills(tmp_path: Path) -> None:
    path = render_single_column(SAMPLE_PROFILE, str(tmp_path / "single.pdf"))
    text = extract_with_pymupdf(path).text
    for skill in SAMPLE_PROFILE.skills:
        assert skill in text


def test_two_column_still_contains_every_claim_verbatim(tmp_path: Path) -> None:
    """Content equivalence: two-column layout must not drop or alter any claim,
    even if reading order gets scrambled on extraction."""
    path = render_two_column(SAMPLE_PROFILE, str(tmp_path / "two_col.pdf"))
    text = extract_with_pymupdf(path).text
    for skill in SAMPLE_PROFILE.skills:
        assert skill in text
    for exp in SAMPLE_PROFILE.experience:
        assert exp.company in text


def test_classification_finds_all_sections(tmp_path: Path) -> None:
    path = render_single_column(SAMPLE_PROFILE, str(tmp_path / "single.pdf"))
    text = extract_with_pymupdf(path).text
    result = classify(text)
    assert result.missing_sections == []


def test_evaluation_is_truthful_about_missing_keywords(tmp_path: Path) -> None:
    path = render_single_column(SAMPLE_PROFILE, str(tmp_path / "single.pdf"))
    text = extract_with_pymupdf(path).text
    classification = classify(text)
    result = evaluate(classification, ["Python", "Rust", "Kubernetes"])
    assert "Python" in result.matched_keywords
    assert "Kubernetes" in result.matched_keywords
    assert "Rust" in result.missing_keywords
    assert 0 < result.score < 1

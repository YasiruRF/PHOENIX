import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from phoenix.analysis.failures import classify_failures, severity
from phoenix.evaluation.ground_truth import score_against_truth
from phoenix.evaluation.reference_ats import classify, extract_fields, normalise_text
from phoenix.experiments.runner import run_pair
from phoenix.generator.profile import SAMPLE_PROFILE as P
from phoenix.generator.render import dejavu_available, render
from phoenix.generator.variants import VariantSpec, standard_battery
from phoenix.store.db import ExperimentStore
from phoenix.store.models import Metrics

needs_dejavu = pytest.mark.skipif(not dejavu_available(), reason="DejaVu Sans not installed")


def metrics(**kw) -> Metrics:
    base = dict(pdf_sha256="a", text_sha256="t", words_sha256="w", word_count=100, parse_recall=1.0,
                classify_recall=1.0, skills_recall=1.0, contact_ok=True, score=1.0, required_missing=[],
                preferred_missing=[], missing_sections=[], bullet_count=5, parse_missing=[],
                interleaved_sections=[])
    base.update(kw)
    return Metrics(**base)


# ---- variants
def test_variant_must_change_exactly_one_field() -> None:
    base = VariantSpec()
    assert base.model_copy(update={"layout": "two_column"}).changed_field(base) == "layout"
    with pytest.raises(ValueError):
        base.model_copy(update={"layout": "two_column", "bullet_char": "*"}).changed_field(base)
    with pytest.raises(ValueError):
        base.changed_field(base)


def test_battery_is_single_variable() -> None:
    for _, base, var in standard_battery():
        var.changed_field(base)


def test_rendering_is_byte_deterministic(tmp_path: Path) -> None:
    a = render(P, str(tmp_path / "a.pdf")); b = render(P, str(tmp_path / "b.pdf"))
    assert Path(a).read_bytes() == Path(b).read_bytes()


# ---- failure classifier (pure logic)
def test_no_failure_when_identical() -> None:
    assert classify_failures(metrics(), metrics(), True) == []


def test_parse_omission_vs_corruption() -> None:
    omitted = classify_failures(metrics(), metrics(parse_recall=0.9, words_sha256="other", parse_missing=["x"]), True)
    assert [f.failure_class for f in omitted] == ["PARSE_OMISSION"]
    corrupt = classify_failures(metrics(), metrics(parse_recall=0.9, parse_missing=["x"]), True)
    assert [f.failure_class for f in corrupt] == ["PARSE_CORRUPTION"]


def test_classification_failure_not_double_counted_with_parse() -> None:
    f = classify_failures(metrics(), metrics(parse_recall=0.9, classify_recall=0.8, parse_missing=["x"]), True)
    assert [x.failure_class for x in f] == ["PARSE_CORRUPTION"]


def test_classify_mislabel_and_severity() -> None:
    f = classify_failures(metrics(), metrics(classify_recall=0.0, score=0.0), True)
    assert f[0].failure_class == "CLASSIFY_MISLABEL" and f[0].severity == "high"
    assert severity(0.05) == "low" and severity(0.1) == "medium" and severity(-0.3) == "high"


def test_eval_inconsistent_only_when_score_moves_without_upstream_loss() -> None:
    f = classify_failures(metrics(), metrics(score=0.5), True)
    assert [x.failure_class for x in f] == ["EVAL_INCONSISTENT"]


def test_nondeterministic_flagged() -> None:
    assert classify_failures(metrics(), metrics(), False)[0].failure_class == "NONDETERMINISTIC"


def test_reorder_flagged() -> None:
    f = classify_failures(metrics(), metrics(interleaved_sections=[("A", "B")]), True)
    assert [x.failure_class for x in f] == ["PARSE_REORDER"]


# ---- ground-truth reading order detector
def test_interleave_detector_fires_on_interleaved_text() -> None:
    e0, e1 = P.experience[0].bullets[0], P.experience[0].bullets[1]
    text = f"SUMMARY\n{P.summary}\nEXPERIENCE\n{e0}\n{P.education[0].degree}\n{e1}"
    cls = classify(text)
    trace = SimpleNamespace(parse=SimpleNamespace(text=text),
                            classify=SimpleNamespace(classification=cls, fields=extract_fields(text, cls)))
    assert ("EDUCATION", "EXPERIENCE") in score_against_truth(trace, P).interleaved


# ---- normalisation
def test_normalise_text() -> None:
    assert normalise_text("Conﬂuent a b Kafka‑based Montréal") == "Confluent a b Kafka-based Montréal"


# ---- runner on real documents
def test_two_column_experiment_end_to_end() -> None:
    r = run_pair("T-1", "formatting", VariantSpec(), VariantSpec(layout="two_column"), "pymupdf", False)
    assert r.record.reproducibility.consistent_result
    assert r.changed_field == "layout"
    assert r.variant.parse_recall == 1.0


@needs_dejavu
def test_ligature_failure_is_real_and_normalisation_fixes_it() -> None:
    base = VariantSpec(font="dejavu"); var = base.model_copy(update={"encoding": "ligatures"})
    bad = run_pair("T-2", "encoding", base, var, "pymupdf", False)
    good = run_pair("T-3", "encoding", base, var, "pymupdf", True)
    assert [f.failure_class for f in bad.failures] == ["PARSE_CORRUPTION"]
    assert bad.score_delta < 0 and "Confluent" in bad.variant.preferred_missing
    assert good.failures == [] and good.score_delta == 0


def test_unrecognised_headings_are_a_classification_failure() -> None:
    r = run_pair("T-4", "semantic", VariantSpec(), VariantSpec(heading_style="creative"), "pymupdf", False)
    assert r.variant.parse_recall == 1.0 and r.variant.classify_recall == 0.0
    assert r.failures[0].failure_class == "CLASSIFY_MISLABEL"


def test_store_roundtrip(tmp_path: Path) -> None:
    r = run_pair("T-5", "semantic", VariantSpec(), VariantSpec(heading_style="title"), "pymupdf", False, runs=2)
    s = ExperimentStore(tmp_path / "r.sqlite"); s.save(r)
    assert s.all()[0].record.experiment_id == "T-5"


# ---- frozen repro cases (regression suite)
REPRO = sorted((Path(__file__).resolve().parents[1] / "datasets" / "repro").glob("*.json"))


@pytest.mark.skipif(not REPRO, reason="no frozen repro cases")
@pytest.mark.parametrize("case_path", REPRO, ids=lambda p: p.stem)
def test_repro_case(case_path: Path) -> None:
    case = json.loads(case_path.read_text())
    if case["changed_field"] == "encoding" or case["changed_to"] == "dejavu":
        if not dejavu_available():
            pytest.skip("DejaVu Sans not installed")
    field, value = case["changed_field"], case["changed_to"]
    font = "dejavu" if field == "encoding" else "helvetica"
    base = VariantSpec(font=font)
    assert field != "section_order", "frozen cases never include list-valued fields"
    var = base.model_copy(update={field: value})
    r = run_pair(case["id"], case["family"], base, var, case["extractor"], case["normalise"])
    assert sorted(f.failure_class for f in r.failures) == case["expected_failure_classes"], \
        f"environment differs? recorded {case['environment']}"
    for k, v in case["expected"].items():
        assert getattr(r.variant, k) == v

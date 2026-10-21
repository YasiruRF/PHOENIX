import tempfile
from pathlib import Path

import pytest

from phoenix.cvml import load
from phoenix.cvml.render.model import build_document
from phoenix.cvml.tailor import tailor
from phoenix.evaluation.reference_ats import JobSpec
from phoenix.pdfinspect.compare import InspectionReport, StructuralFinding, inspect
from phoenix.scoring.representations import (
    REPRESENTATIONS, extract_texts, have_soffice, html_to_text, markdown_to_text, materialise,
)
from phoenix.scoring.scorecard import WEIGHTS, band, format_card, score_document

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "cvml" / "jordan_views.cvml"
JOB = JobSpec("j", required=["Python", "Go", "Kafka"], preferred=["Terraform", "AWS", "Rust"])


@pytest.fixture(scope="module")
def setup():
    profile, _ = load(EXAMPLE.read_text(encoding="utf-8"))
    return profile, build_document(tailor(profile, "backend"))


def clean_text(doc) -> str:
    """The document's own text, one unit per line, as a perfect parser would return it."""
    return "\n".join(doc.strings())


# ---- negative controls: the scorer must be able to see each failure class it claims to measure
def test_perfect_extraction_scores_full_marks(setup) -> None:
    profile, doc = setup
    card = score_document(doc, {"perfect": clean_text(doc)}, job=JOB, source=profile)
    assert card.components["fidelity"] == 1.0 and card.components["structure"] == 1.0 and card.components["fields"] == 1.0
    assert card.readability == 100.0 and card.band == "excellent"


def test_lost_content_lowers_fidelity(setup) -> None:
    _, doc = setup
    text = clean_text(doc).replace("Designed a Kafka-based ingestion pipeline processing 40M events/day.", "")
    p = score_document(doc, {"x": text}).per_extractor["x"]
    assert p.fidelity < 1.0 and any("Kafka-based" in u for u in p.units_lost)


def test_ligature_breaks_exact_matching_and_normalisation_fixes_it(setup) -> None:
    """The lab's headline finding, reproduced through the score card."""
    import copy
    _, doc = setup
    doc = copy.deepcopy(doc)
    doc.sections[0].paragraphs[0] = "Engineer finding flaky systems and fixing them."
    text = clean_text(doc).replace("finding flaky", "\ufb01nding \ufb02aky")  # what a parser may return for fi / fl
    bad = score_document(doc, {"x": text}, normalise=False)
    good = score_document(doc, {"x": text}, normalise=True)
    assert bad.components["fidelity"] < 1.0 and good.components["fidelity"] == 1.0


def test_normalisation_is_not_penalised_for_rewriting_dashes(setup) -> None:
    """Regression: folding an en dash to a hyphen is intended, not a loss."""
    _, doc = setup
    assert "–" in clean_text(doc)
    assert score_document(doc, {"x": clean_text(doc)}, normalise=True).components["fidelity"] == 1.0


def test_content_filed_under_the_wrong_section_lowers_structure(setup) -> None:
    _, doc = setup
    lines = clean_text(doc).splitlines()
    bullet = "Built REST and gRPC APIs in Python for an internal analytics platform."
    lines.remove(bullet)
    at = lines.index("Technical Skills") + 1
    lines.insert(at, bullet)  # the bullet now sits under Technical Skills
    p = score_document(doc, {"x": "\n".join(lines)}).per_extractor["x"]
    assert p.fidelity == 1.0 and p.structure < 1.0 and bullet in p.misfiled


def test_unrecognised_headings_zero_the_structure(setup) -> None:
    _, doc = setup
    text = clean_text(doc)
    for s in doc.sections:
        text = text.replace(s.heading, "My " + s.heading[::-1])
    card = score_document(doc, {"x": text})
    assert card.components["structure"] < 0.2


def test_lost_contact_details_lower_fields(setup) -> None:
    _, doc = setup
    text = clean_text(doc).replace("jordan.avery@example.com", "")
    assert score_document(doc, {"x": text}).components["fields"] < 1.0


# ---- aggregation rules
def test_worst_extractor_sets_the_component_and_agreement_needs_two(setup) -> None:
    _, doc = setup
    good, broken = clean_text(doc), clean_text(doc).replace("Python", "")
    card = score_document(doc, {"good": good, "broken": broken})
    assert card.components["fidelity"] == card.per_extractor["broken"].fidelity < card.per_extractor["good"].fidelity
    assert card.components["agreement"] is not None
    assert score_document(doc, {"only": good}).components["agreement"] is None


def test_weights_are_renormalised_over_applicable_components(setup) -> None:
    _, doc = setup
    one = score_document(doc, {"only": clean_text(doc)})
    assert set(one.weights_used) == {"fidelity", "structure", "fields"}
    assert sum(one.weights_used.values()) == pytest.approx(1.0, abs=1e-3)
    both = score_document(doc, {"a": clean_text(doc), "b": clean_text(doc)},
                          inspection=InspectionReport("p", {}, []))
    assert set(both.weights_used) == set(WEIGHTS) and both.components["cleanliness"] == 1.0
    assert both.weights_used["fidelity"] == pytest.approx(0.35)


def test_cleanliness_penalises_warnings_and_zeroes_on_blockers(setup) -> None:
    _, doc = setup
    t = {"a": clean_text(doc)}
    warn = InspectionReport("p", {}, [StructuralFinding("SYMBOL_FONT", "warning", "x")])
    block = InspectionReport("p", {}, [StructuralFinding("IMAGE_ONLY_PAGE", "blocker", "x")])
    assert score_document(doc, t, inspection=warn).components["cleanliness"] == 0.75
    assert score_document(doc, t, inspection=block).components["cleanliness"] == 0.0


def test_readability_never_looks_at_the_job(setup) -> None:
    profile, doc = setup
    t = {"a": clean_text(doc)}
    assert score_document(doc, t).readability == score_document(doc, t, job=JOB, source=profile).readability


def test_match_ordering_invariant_and_absent_keywords(setup) -> None:
    profile, doc = setup
    card = score_document(doc, {"a": clean_text(doc)}, job=JOB, source=profile)
    assert card.match <= card.match_ideal <= card.ceiling
    assert "Rust" in card.absent and "Python" not in card.absent


def test_parse_loss_separates_match_from_match_ideal(setup) -> None:
    profile, doc = setup
    text = clean_text(doc).replace("Kafka", "Kafk")  # a parsing loss of a required keyword
    card = score_document(doc, {"a": text}, job=JOB, source=profile)
    assert card.match < card.match_ideal  # parsing problem
    assert card.match_ideal <= card.ceiling


def test_bands_and_format(setup) -> None:
    assert [band(x) for x in (100, 90, 75, 10)] == ["excellent", "good", "fair", "poor"]
    _, doc = setup
    out = format_card(score_document(doc, {"a": clean_text(doc)}, job=JOB), "t")
    assert "READABILITY" in out and "MATCH" in out


# ---- representation extractors
def test_html_and_markdown_extractors_strip_markup() -> None:
    assert html_to_text("<html><head><style>x{}</style></head><body><h2>A</h2><p>b <b>c</b></p><ul><li>d</li></ul></body></html>"
                        ) == "A\nb c\nd"
    md = "# N\n\n## H\n\n**Cat:** a, b  \n- bullet with \\*star\\*\n"
    out = markdown_to_text(md)
    assert "Cat: a, b" in out and "• bullet with *star*" in out and "#" not in out


@pytest.mark.parametrize("rep", [r for r in REPRESENTATIONS if r != "docx>pdf"])
def test_every_representation_builds_and_scores_clean(rep: str, setup) -> None:
    profile, doc = setup
    with tempfile.TemporaryDirectory() as td:
        path, kind = materialise(doc, rep, Path(td))
        card = score_document(doc, extract_texts(path, kind), inspection=inspect(path) if kind == "pdf" else None)
    assert card.components["fidelity"] == 1.0 and card.components["fields"] == 1.0 and card.readability >= 99


@pytest.mark.skipif(not have_soffice(), reason="LibreOffice not installed")
def test_docx_exported_to_pdf_builds(setup) -> None:
    _, doc = setup
    with tempfile.TemporaryDirectory() as td:
        path, kind = materialise(doc, "docx>pdf", Path(td))
        assert kind == "pdf" and inspect(path).findings == []


def test_unknown_representation(setup) -> None:
    with pytest.raises(KeyError):
        materialise(setup[1], "rtf", Path("."))

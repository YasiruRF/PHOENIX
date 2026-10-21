import json
from pathlib import Path

import pytest

from phoenix.experiments.representations import (
    DOCS, ROOT, available_representations, embedding_effect, render_report, run_all,
)
from phoenix.scoring.representations import have_soffice

CASES = ROOT / "datasets" / "phase_e" / "cases.json"


def test_small_run_is_reproducible_and_reports() -> None:
    entries = run_all(runs=2, docs=DOCS[:1], reps=["pdf", "pdf+json", "docx", "txt"])
    assert len(entries) == 8 and all(e.reproducible for e in entries)
    assert all(e.card["readability"] >= 99 for e in entries)
    report = render_report(entries, 2)
    assert "Readability by representation" in report and "do not show" in report


def test_embedding_does_not_change_what_these_extractors_see() -> None:
    entries = run_all(runs=1, docs=DOCS[:1], reps=["pdf", "pdf+json"])
    assert embedding_effect(entries) == {"jordan-backend": {"pymupdf": False, "pypdf": False, "pdfminer": False}}


def test_normalisation_changes_nothing_for_clean_output() -> None:
    entries = run_all(runs=1, docs=DOCS[:1], reps=["pdf", "txt"])
    by = {(e.representation, e.normalise): e.card["readability"] for e in entries}
    assert by[("pdf", False)] == by[("pdf", True)] and by[("txt", False)] == by[("txt", True)]


# ---- frozen cases: the recorded results must replay exactly
@pytest.mark.skipif(not CASES.exists(), reason="no frozen Phase E cases")
def test_frozen_cases_replay() -> None:
    recorded = json.loads(CASES.read_text())
    wanted = {(c["doc_id"], c["representation"], c["normalise"]): c for c in recorded["cases"]}
    reps = [r for r in available_representations()]
    entries = run_all(runs=1, reps=reps)
    assert entries
    for e in entries:
        c = wanted.get((e.doc_id, e.representation, e.normalise))
        assert c is not None, (e.doc_id, e.representation)
        assert e.card["readability"] == c["readability"], (e.doc_id, e.representation, e.normalise)
        assert e.card["match"] == c["match"]
        for name, per in c["per_extractor"].items():
            got = e.card["per_extractor"][name]
            assert (got["fidelity"], got["structure"], got["fields"]) == (per["fidelity"], per["structure"], per["fields"])
    if not have_soffice():
        pytest.skip("docx>pdf cases were not replayed (LibreOffice not installed)")

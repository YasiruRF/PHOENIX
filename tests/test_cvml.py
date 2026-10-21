from pathlib import Path

import pytest

from phoenix.cvml import load
from phoenix.cvml.bridge import dropped_items, to_candidate_profile
from phoenix.cvml.cli import main as cli_main
from phoenix.cvml.ir import Status
from phoenix.evaluation.ground_truth import score_against_truth
from phoenix.evaluation.reference_ats import JobSpec, ReferenceATS
from phoenix.generator.profile import SAMPLE_PROFILE
from phoenix.generator.render import render

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "cvml" / "jordan_avery.cvml"

BASE = '''cvml 0.1;
person { name: "A"; email: "a@x.io"; }
skills "L" { items: ["Go"]; }
'''


def codes(src: str) -> list[str]:
    return sorted(d.code for d in load(src)[1])


def test_example_round_trips_to_lab_sample_profile() -> None:
    profile, diags = load(EXAMPLE.read_text(encoding="utf-8"))
    assert profile is not None and not [d for d in diags if d.severity == "error"]
    assert to_candidate_profile(profile) == SAMPLE_PROFILE


def test_cvml_end_to_end_through_the_lab(tmp_path: Path) -> None:
    profile, _ = load(EXAMPLE.read_text(encoding="utf-8"))
    cp = to_candidate_profile(profile)
    pdf = render(cp, str(tmp_path / "cv.pdf"))
    trace = ReferenceATS().run(pdf, JobSpec("t", ["Python", "Go"], ["Kafka"]))
    gt = score_against_truth(trace, cp)
    assert gt.failing_stage is None and trace.evaluate.score == 1.0


# ---- syntax
def test_syntax_error_has_line_and_column() -> None:
    profile, diags = load('person { name: "x" email: "y"; }')
    assert profile is None
    assert (diags[0].code, diags[0].line) == ("S001", 1) and diags[0].col > 1


def test_unterminated_string_is_a_syntax_error() -> None:
    assert load('person { name: "x; }')[0] is None


def test_comments_and_escapes() -> None:
    p, d = load('/* c */ person { name: "Q\\"uote"; // x\n email: "a@b.c"; }')
    assert p and p.person.name == 'Q"uote'


# ---- semantic rules
def test_clean_source_has_no_diagnostics() -> None:
    assert codes(BASE) == []


def test_person_required_and_unique() -> None:
    assert "E001" in codes('skills "L" { items: ["Go"]; }')
    assert "E002" in codes(BASE + 'person { name: "B"; email: "b@x.io"; }')


def test_required_fields_and_titles() -> None:
    assert "E060" in codes('person { name: "A"; }')
    assert "E061" in codes(BASE + 'experience { role: "r"; start: 2020; }')
    assert "E060" in codes(BASE + 'experience "Co" { start: 2020; }')


def test_unknown_field_catches_typos() -> None:
    assert "E070" in codes('person { name: "A"; email: "a@x.io"; emial: "typo"; }')


def test_wrong_type_and_duplicate_field() -> None:
    assert "E071" in codes(BASE + 'experience "Co" { role: "r"; start: "2020"; }')
    assert "E072" in codes('person { name: "A"; name: "B"; email: "a@x.io"; }')


def test_claims_only_where_allowed() -> None:
    assert "E080" in codes('person { name: "A"; email: "a@x.io"; claim "no"; }')


def test_dates() -> None:
    assert "E010" in codes(BASE + 'experience "Co" { role: "r"; start: 2022-05; end: 2021-01; }')
    assert "E011" in codes(BASE + 'experience "Co" { role: "r"; start: 2022-13; }')
    # a bare-year end covers the whole year, so 2020-06..2020 is not reversed
    assert "E010" not in codes(BASE + 'experience "Co" { role: "r"; start: 2020-06; end: 2020; }')


def test_overlap_is_a_warning_not_an_error() -> None:
    src = BASE + ('experience "A" { role: "r"; start: 2020-01; end: 2021-06; }'
                  'experience "B" { role: "r"; start: 2021-01; end: present; }')
    profile, diags = load(src)
    assert profile is not None and [d.code for d in diags] == ["W012"]


def test_verified_requires_evidence() -> None:
    src = BASE + 'experience "Co" { role: "r"; start: 2020; claim "Did a thing" verified; }'
    assert "E031" in codes(src)
    ok = BASE + 'experience "Co" { role: "r"; start: 2020; claim "Did a thing" verified evidence("https://x.io"); }'
    assert codes(ok) == []


def test_quantified_claim_without_evidence_warns() -> None:
    src = BASE + 'experience "Co" { role: "r"; start: 2020; claim "Cut cost 40%"; }'
    profile, diags = load(src)
    assert profile is not None and [d.code for d in diags] == ["W032"]


def test_duplicate_claims() -> None:
    src = BASE + 'experience "Co" { role: "r"; start: 2020; claim "Same"; claim "same  "; }'
    assert "E020" in codes(src)


def test_uses_must_reference_declared_skill() -> None:
    src = BASE + 'experience "Co" { role: "r"; start: 2020; claim "x" uses("Rust"); }'
    assert "E040" in codes(src)
    assert "E040" not in codes(BASE + 'experience "Co" { role: "r"; start: 2020; claim "x" uses("go"); }')


def test_unsupported_version() -> None:
    assert "E003" in codes('cvml 9.9;\nperson { name: "A"; email: "a@x.io"; }')


# ---- the core invariant
def test_status_is_never_promoted() -> None:
    src = BASE + ('experience "Co" { role: "r"; start: 2020;'
                  ' claim "a" ; claim "b" claimed evidence("https://x.io"); claim "c" verified evidence("https://y.io"); }')
    profile, _ = load(src)
    assert [c.status for c in profile.experience[0].claims] == [Status.CLAIMED, Status.CLAIMED, Status.VERIFIED]
    # evidence alone does not make a claim verified
    assert profile.experience[0].claims[1].evidence and profile.experience[0].claims[1].status is Status.CLAIMED


def test_unrepresented_items_are_reported_not_silently_dropped() -> None:
    src = BASE + 'project "P" { claim "built a thing"; }\naward "A" { }'
    profile, _ = load(src)
    assert dropped_items(profile) == ["project: P", "award: A"]


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    good = tmp_path / "good.cvml"; good.write_text(BASE)
    bad = tmp_path / "bad.cvml"; bad.write_text('person { name: "A"; }')
    assert cli_main(["check", str(good)]) == 0
    assert cli_main(["check", str(bad)]) == 1
    assert "E060" in capsys.readouterr().err


def test_coverage_detects_dropped_and_invented_text(tmp_path: Path) -> None:
    from phoenix.cvml.coverage import compare
    from phoenix.pdfinspect.extractors import extract_with_pymupdf

    profile, _ = load(EXAMPLE.read_text(encoding="utf-8"))
    pdf = render(to_candidate_profile(profile), str(tmp_path / "cv.pdf"))
    text = extract_with_pymupdf(pdf).text
    only_pdf, only_src = compare(profile, text)
    assert only_pdf <= {"summary", "skills", "experience", "education", "present", "to"}  # structure, not content
    months = {"jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"}
    # source-only: alternate date spellings and skill-group names the synthetic renderer doesn't print
    assert {t for t in only_src if not t[0].isdigit()} <= months | {"languages"}

    only_pdf, _ = compare(profile, text + "\nFluent in Rust and Haskell")  # text that is not in the source
    assert {"rust", "haskell"} <= only_pdf
    profile.experience[0].claims.pop()  # a dropped claim shows up as PDF-only text
    only_pdf, _ = compare(profile, text)
    assert "terraform-managed" in only_pdf

from pathlib import Path

import pytest

from phoenix.cvml import load
from phoenix.cvml.bridge import to_candidate_profile
from phoenix.cvml.cli import main as cli_main
from phoenix.cvml.ir import Status
from phoenix.cvml.tailor import applies, job_report, tailor, verify_tailoring
from phoenix.evaluation.ground_truth import score_against_truth
from phoenix.evaluation.reference_ats import JobSpec, ReferenceATS
from phoenix.generator.render import render

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "cvml" / "jordan_views.cvml"
HEAD = 'cvml 0.2;\nperson { name: "A"; email: "a@x.io"; summary: "base"; }\n'
VIEWS = 'view "a" { tags: ["a"]; headline: "H-A"; summary: "S-A"; }\nview "b" { tags: ["b"]; }\n'


def src() -> "object":
    profile, diags = load(EXAMPLE.read_text(encoding="utf-8"))
    assert profile is not None and not [d for d in diags if d.severity == "error"]
    return profile


def claims_of(p) -> list[str]:
    return [c.text for c in p.all_claims()]


# ---- selection
def test_applies_rule() -> None:
    assert applies([], ["x"]) and applies(["x", "y"], ["y"]) and not applies(["z"], ["x"])


def test_views_select_different_content_from_one_source() -> None:
    s = src()
    backend, platform = tailor(s, "backend").profile, tailor(s, "platform").profile
    assert [g.category for g in backend.skills] == ["Languages", "Data"]
    assert [g.category for g in platform.skills] == ["Infrastructure", "Data"]
    assert "Introduced Terraform-managed infrastructure across 3 AWS accounts." in claims_of(platform)
    assert "Introduced Terraform-managed infrastructure across 3 AWS accounts." not in claims_of(backend)
    shared = "Reduced on-call pages by standardising alerts across services."
    assert shared in claims_of(backend) and shared in claims_of(platform)  # tagged for both


def test_item_with_no_remaining_claims_is_dropped_and_logged() -> None:
    t = tailor(src(), "platform")
    assert "Lattice Works" not in [e.organisation for e in t.profile.experience]
    assert any(d.action == "omit" and "every claim is tagged for other views" in d.reason for d in t.decisions)


def test_headline_and_summary_come_verbatim_from_view() -> None:
    p = load(HEAD + VIEWS)[0]
    t = tailor(p, "a")
    assert (t.profile.person.headline, t.profile.person.summary) == ("H-A", "S-A")
    assert tailor(p, "b").profile.person.summary == "base"  # no override -> source text
    assert p.person.summary == "base"  # source is untouched


def test_every_omission_and_override_is_logged() -> None:
    t = tailor(src(), "backend")
    omitted = {d.item for d in t.decisions if d.action == "omit"}
    assert any("Terraform-managed" in i for i in omitted)
    assert {d.item for d in t.decisions if d.action == "override"} == {"person.headline", "person.summary"}


def test_unknown_view() -> None:
    with pytest.raises(KeyError, match="available"):
        tailor(src(), "nope")


def test_tailoring_is_deterministic() -> None:
    a, b = tailor(src(), "backend"), tailor(src(), "backend")
    assert a.profile == b.profile and a.decisions == b.decisions


# ---- the guarantee
@pytest.mark.parametrize("view", ["backend", "platform"])
def test_output_is_subset_of_source_with_same_status(view: str) -> None:
    s = src()
    t = tailor(s, view)
    assert set(claims_of(t.profile)) <= set(claims_of(s))
    verify_tailoring(s, t.profile)


def test_status_and_evidence_survive_tailoring() -> None:
    p = load(HEAD + VIEWS + 'experience "Co" { role: "r"; start: 2020; '
             'claim "x" verified evidence("https://e.io") tagged("a"); claim "y" tagged("a"); }')[0]
    c = {c.text: c for c in tailor(p, "a").profile.experience[0].claims}
    assert c["x"].status is Status.VERIFIED and c["x"].evidence == ["https://e.io"]
    assert c["y"].status is Status.CLAIMED


def test_verify_detects_tampering() -> None:
    s = src()
    t = tailor(s, "backend").profile
    t.experience[0].claims[0] = t.experience[0].claims[0].model_copy(update={"status": Status.VERIFIED})
    with pytest.raises(RuntimeError, match="altered or invented"):
        verify_tailoring(s, t)
    t = tailor(s, "backend").profile
    t.experience[0].claims[0] = t.experience[0].claims[0].model_copy(update={"text": "Led a team of 50."})
    with pytest.raises(RuntimeError, match="altered or invented"):
        verify_tailoring(s, t)
    t = tailor(s, "backend").profile
    t.experience[0] = t.experience[0].model_copy(update={"role": "CTO"})
    with pytest.raises(RuntimeError, match="not in the source"):
        verify_tailoring(s, t)


# ---- job report
def test_job_report_separates_covered_available_and_absent() -> None:
    s = src()
    t = tailor(s, "backend")
    job = JobSpec("x", required=["Python", "Kafka"], preferred=["AWS", "Terraform", "Rust"])
    rep = job_report(s, t, job)
    assert "Python" in rep.covered and "Kafka" in rep.covered
    assert "Rust" in rep.absent                       # nowhere in the history: must not be added
    assert "Terraform" in rep.covered                 # via the role's stack line, which the view shows
    assert any("AWS" in x.keywords for x in rep.available)  # true content omitted from this view
    assert "Rust" not in [k for x in rep.available for k in x.keywords]


# ---- end to end through the lab
def test_tailored_view_goes_through_the_lab(tmp_path: Path) -> None:
    t = tailor(src(), "backend")
    cp = to_candidate_profile(t.profile)
    pdf = render(cp, str(tmp_path / "backend.pdf"))
    gt = score_against_truth(ReferenceATS().run(pdf, JobSpec("j", ["Python", "Go"])), cp)
    assert gt.failing_stage is None


# ---- language rules added in 0.2
def codes(text: str) -> list[str]:
    return sorted(d.code for d in load(text)[1])


def test_version_0_1_sources_still_load() -> None:
    assert codes('cvml 0.1;\nperson { name: "A"; email: "a@x.io"; }') == []


def test_duplicate_claims_allowed_only_for_disjoint_audiences() -> None:
    two = lambda a, b: HEAD + VIEWS + ('experience "Co" { role: "r"; start: 2020; '
                                        f'claim "same" {a}; claim "same" {b}; }}')
    assert "E020" not in codes(two('tagged("a")', 'tagged("b")'))
    assert "E020" in codes(two('tagged("a")', 'tagged("a")'))
    assert "E020" in codes(two("", 'tagged("b")'))  # untagged appears in every view


def test_view_rules() -> None:
    assert "E090" in codes(HEAD + 'view "a" { tags: ["a"]; } view "a" { tags: ["b"]; }')
    assert "E092" in codes(HEAD + 'view "a" { tags: ["a"]; sections: ["bogus"]; }')
    assert "E060" in codes(HEAD + 'view "a" { headline: "x"; }')           # tags required
    assert "E061" in codes(HEAD + 'view { tags: ["a"]; }')                  # name required
    assert "E080" in codes(HEAD + 'view "a" { tags: ["a"]; claim "no"; }')


def test_tag_hygiene_warnings() -> None:
    dead = HEAD + VIEWS + 'experience "Co" { role: "r"; start: 2020; claim "x" tagged("zzz"); }'
    assert "W094" in codes(dead)      # tagged content no view can show
    assert "W093" in codes(HEAD + 'view "a" { tags: ["nothing"]; }')


def test_experience_kind_validation_and_overlap_scope() -> None:
    assert "E073" in codes(HEAD + 'experience "Co" { role: "r"; start: 2020; kind: "hobby"; }')
    both_work = HEAD + ('experience "A" { role: "r"; start: 2020; end: present; } '
                        'experience "B" { role: "r"; start: 2021; end: present; }')
    assert "W012" in codes(both_work)
    mixed = HEAD + ('experience "A" { role: "r"; start: 2020; end: present; } '
                    'experience "B" { role: "r"; start: 2021; end: present; kind: "leadership"; }')
    assert "W012" not in codes(mixed)


# ---- CLI
def test_cli_views_and_tailor(capsys: pytest.CaptureFixture) -> None:
    assert cli_main(["views", str(EXAMPLE)]) == 0
    assert "platform" in capsys.readouterr().out
    assert cli_main(["tailor", str(EXAMPLE), "--view", "backend", "--explain"]) == 0
    out = capsys.readouterr().out
    assert "omit" in out and "override" in out
    assert cli_main(["tailor", str(EXAMPLE), "--view", "nope"]) == 2


def test_cli_tailor_with_job(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    job = tmp_path / "job.json"
    job.write_text('{"title": "T", "required": ["Python", "Rust"], "preferred": ["AWS"]}')
    assert cli_main(["tailor", str(EXAMPLE), "--view", "backend", "--job", str(job)]) == 0
    out = capsys.readouterr().out
    assert "available but omitted" in out and "Rust" in out.split("not in your history")[1]


def test_overlap_not_flagged_for_entries_that_never_share_a_view() -> None:
    twice = HEAD + VIEWS + ('experience "Co" { role: "r"; start: 2020; end: present; tags: ["a"]; } '
                            'experience "Co" { role: "r"; start: 2020; end: present; tags: ["b"]; }')
    assert "W012" not in codes(twice)
    same = twice.replace('tags: ["b"]', 'tags: ["a"]')
    assert "W012" in codes(same)


def test_duplicate_claim_in_items_for_different_audiences_is_allowed() -> None:
    """The same project is shown with different titles to different audiences; its claims legitimately repeat."""
    base = HEAD + VIEWS
    ok = base + ('project "P1" { tags: ["a"]; claim "shared text"; } project "P2" { tags: ["b"]; claim "shared text"; }')
    assert "E020" not in codes(ok)
    clash = base + ('project "P1" { tags: ["a"]; claim "shared text"; } project "P2" { tags: ["a"]; claim "shared text"; }')
    assert "E020" in codes(clash)


def test_view_order_moves_named_items_first_and_keeps_the_rest_stable() -> None:
    items = ''.join(f'award "{n}" {{ claim "c{n}"; }}' for n in ("A1", "B2", "C3", "D4"))
    p = load(HEAD + 'view "v" { tags: ["x"]; order: ["C", "A"]; }' + items)[0]
    t = tailor(p, "v")
    assert [a.title for a in t.profile.awards] == ["C3", "A1", "B2", "D4"]
    assert any(d.action == "reorder" for d in t.decisions)
    verify_tailoring(p, t.profile)


def test_order_entry_matching_nothing_warns() -> None:
    assert "W095" in codes(HEAD + 'view "v" { tags: ["x"]; order: ["Nope"]; }')


def test_job_report_also_finds_omitted_skill_groups() -> None:
    s = src()
    rep = job_report(s, tailor(s, "backend"), JobSpec("x", required=["Kubernetes"]))
    assert any(x.item.startswith("skills 'Infrastructure'") and "Kubernetes" in x.keywords for x in rep.available)
    assert rep.absent == []


def test_verifier_accepts_distinct_items_that_share_every_non_claim_field() -> None:
    """Two projects with identical fields but different claims must not be mistaken for tampering."""
    src = HEAD + 'view "v" { tags: []; }\nproject "Same" { claim "first"; }\nproject "Same" { claim "second"; }'
    profile, diags = load(src)
    verify_tailoring(profile, tailor(profile, "v").profile)
    t = tailor(profile, "v").profile
    t.projects[0] = t.projects[0].model_copy(update={"claims": [t.projects[0].claims[0].model_copy(update={"text": "invented"})]})
    with pytest.raises(RuntimeError, match="altered or invented"):
        verify_tailoring(profile, t)

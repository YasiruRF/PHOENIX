import random
import re
from pathlib import Path

import pytest

from phoenix.cvml import load
from phoenix.cvml.cli import main as cli_main
from phoenix.cvml.compose import (
    LEXICON, SLOTS, ComposeError, compose, join_list, lookup_verb, to_cvml,
)
from phoenix.cvml.ir import Status
from phoenix.cvml.render.model import build_document
from phoenix.cvml.tailor import tailor, verify_tailoring

HEAD = 'cvml 0.3;\nperson { name: "A B"; email: "a@x.io"; }\nskills "L" { items: ["Go", "Kafka"]; }\n'


def exp(claims: str, end: str = "end: present;", extra: str = "") -> str:
    return HEAD + f'experience "Co" {{ role: "r"; start: 2020; {end} {extra} {claims} }}'


def codes(src: str) -> list[str]:
    return sorted(d.code for d in load(src)[1])


def texts(src: str) -> list[str]:
    profile, diags = load(src)
    assert profile is not None, [d.format() for d in diags if d.severity == "error"]
    return [c.text for c in profile.experience[0].claims]


# ---- composer
def test_golden_sentences() -> None:
    full = {"what": "an ingestion pipeline", "using": ["Kafka", "Go"], "for": "20 teams", "with": "a team of 4",
            "scale": "40M events/day", "result": "a 60% drop in p99 latency"}
    assert compose("build", full) == ("Built an ingestion pipeline using Kafka and Go for 20 teams with a team of 4, "
                                      "handling 40M events/day, resulting in a 60% drop in p99 latency.")
    assert compose("build", full, "present").startswith("Build an ingestion pipeline")
    assert compose("lead", {"what": "the migration"}) == "Led the migration."
    assert compose("led", {"what": "the migration"}) == "Led the migration."  # past form accepted as input


def test_missing_slots_drop_their_clause_and_nothing_is_invented() -> None:
    assert compose("fix", {"what": "flaky tests"}) == "Fixed flaky tests."
    assert compose("fix", {"what": "flaky tests", "using": [], "result": "  "}) == "Fixed flaky tests."


def test_tail_is_appended_verbatim_and_punctuation_is_not_doubled() -> None:
    assert compose("test", {"what": "workflows", "tail": "built from generated nodes."}) == \
        "Tested workflows built from generated nodes."
    assert compose("test", {"what": "workflows", "tail": "; see report"}) == "Tested workflows; see report."
    assert compose("test", {"what": "workflows."}) == "Tested workflows."


def test_tense_default_and_override() -> None:
    assert compose("build", {"what": "x", "tense": "present"}, "past") == "Build x."
    assert compose("build", {"what": "x", "tense": "past"}, "present") == "Built x."
    with pytest.raises(ComposeError) as e:
        compose("build", {"what": "x", "tense": "future"})
    assert e.value.code == "E105"


def test_join_list() -> None:
    assert [join_list(x) for x in ([], ["a"], ["a", "b"], ["a", "b", "c"], [" a ", ""])] == ["", "a", "a and b", "a, b and c", "a"]


def test_is_deterministic_and_never_emits_unsupplied_words() -> None:
    rng = random.Random(7)
    words = ["pipeline", "Kafka", "Go", "latency", "team", "services", "40M", "events/day", "core", "API"]
    connectors = {"using", "for", "with", "handling", "resulting", "in", "and"}
    for _ in range(200):
        slots = {"what": " ".join(rng.sample(words, 2))}
        if rng.random() < .6:
            slots["using"] = rng.sample(words, rng.randint(1, 3))
        for k in ("for", "with", "scale", "result"):
            if rng.random() < .5:
                slots[k] = " ".join(rng.sample(words, 2))
        verb = rng.choice(list(LEXICON))
        tense = rng.choice(["past", "present"])
        out = compose(verb, slots, tense)
        assert out == compose(verb, slots, tense)  # same input, same output
        supplied = {w for v in slots.values() for w in (v if isinstance(v, list) else [v]) for w in w.split()}
        v = lookup_verb(verb)
        allowed = supplied | connectors | {v.lemma.capitalize(), v.past.capitalize()}
        emitted = {w.strip(",.") for w in out.split()}
        assert emitted <= {a.strip(",.") for a in allowed}, (out, emitted - allowed)


def test_lexicon_is_consistent() -> None:
    for form, v in LEXICON.items():
        assert LEXICON[v.lemma] is v and form in (v.lemma, v.past)
    with pytest.raises(ComposeError) as e:
        lookup_verb("biuld")
    assert e.value.code == "E101" and "build" in e.value.message


def test_to_cvml_round_trips_through_the_parser() -> None:
    slots = {"what": 'a "quoted" thing', "using": ["Go", "C++"], "result": "50% less time"}
    line = to_cvml("build", slots)
    profile, diags = load(exp(line.replace("claim", "claim", 1)))
    assert profile is not None, diags
    assert profile.experience[0].claims[0].text == compose("build", slots, "present")


# ---- semantic: structured claims
def test_structured_claims_compose_with_the_roles_tense() -> None:
    claim = 'claim build(what: "a service");'
    assert texts(exp(claim, "end: present;")) == ["Build a service."]
    assert texts(exp(claim, "end: 2021;")) == ["Built a service."]
    assert texts(exp(claim, "")) == ["Built a service."]  # unknown end -> past
    assert texts(exp('claim build(what: "a service", tense: "present");', "end: 2021;")) == ["Build a service."]


def test_attributes_work_on_structured_claims_and_status_is_never_promoted() -> None:
    src = exp('claim build(what: "a service", using: ["Go"]) verified evidence("https://e.io") uses("Go") tagged("a");'
              'claim test(what: "it");')
    profile, _ = load(src)
    a, b = profile.experience[0].claims
    assert (a.status, a.evidence, a.uses, a.tags, a.verb) == (Status.VERIFIED, ["https://e.io"], ["Go"], ["a"], "build")
    assert a.slots["using"] == ["Go"] and b.status is Status.CLAIMED


def test_structured_claim_errors() -> None:
    assert "E101" in codes(exp('claim fly(what: "x");'))
    assert "E102" in codes(exp('claim build(using: ["Go"]);'))
    assert "E103" in codes(exp('claim build(what: "x", colour: "red");'))
    assert "E104" in codes(exp('claim build(what: ["x"]);')) and "E104" in codes(exp('claim build(what: "x", using: "Go");'))
    assert "E105" in codes(exp('claim build(what: "x", tense: "future");'))
    assert "E106" in codes(exp('claim build(what: "x", what: "y");'))


def test_errors_carry_positions() -> None:
    _, diags = load(exp('claim fly(what: "x");'))
    d = next(d for d in diags if d.code == "E101")
    assert d.line == 4 and d.col > 1


def test_existing_rules_apply_to_composed_text() -> None:
    assert "W032" in codes(exp('claim build(what: "x", scale: "40M events/day");'))       # numeric, no evidence
    assert "E031" in codes(exp('claim build(what: "x") verified;'))                       # verified needs evidence
    assert "E020" in codes(exp('claim build(what: "x"); claim "Build x.";'))              # duplicate text
    assert "E040" in codes(exp('claim build(what: "x") uses("Rust");'))                   # undeclared skill


def test_structured_claims_survive_tailoring_and_rendering() -> None:
    src = exp('claim build(what: "a service", using: ["Go"]) tagged("a");') + 'view "a" { tags: ["a"]; }'
    profile, diags = load(src)
    t = tailor(profile, "a")
    verify_tailoring(profile, t.profile)
    assert "Build a service using Go." in build_document(t).strings()


def test_older_versions_still_load() -> None:
    for v in ("0.1", "0.2", "0.3"):
        assert load(f'cvml {v};\nperson {{ name: "A"; email: "a@b.c"; }}')[0] is not None
    assert "E003" in codes('cvml 0.9;\nperson { name: "A"; email: "a@b.c"; }')


# ---- lints
def lint_codes(claims: str, **kw) -> list[str]:
    return [c for c in codes(exp(claims, **kw)) if c.startswith("W2")]


def test_w201_weak_openings() -> None:
    assert lint_codes('claim "Responsible for deployments.";') == ["W201"]
    assert lint_codes('claim "Worked on the API.";') == ["W201"]
    assert lint_codes('claim "Built the API.";', end="end: 2021;") == []


def test_w202_repeated_opening() -> None:
    assert lint_codes('claim "Built a."; claim "Built b.";', end="end: 2021;") == ["W202"]
    assert lint_codes('claim "Built a."; claim "Designed b.";', end="end: 2021;") == []


def test_w203_tense_mismatch_both_directions() -> None:
    assert lint_codes('claim "Built a service.";', end="end: present;") == ["W203"]
    assert lint_codes('claim "Build a service.";', end="end: 2021;") == ["W203"]
    assert lint_codes('claim "Build a service.";', end="end: present;") == []
    assert lint_codes('claim "Built a service.";', end="") == []                 # unknown end: no opinion
    assert lint_codes('claim "Spent a year doing it.";', end="end: 2021;") == []   # not in the lexicon: no opinion


def test_w204_long_claim() -> None:
    assert lint_codes('claim "' + " ".join(["word"] * 45) + '";') == ["W204"]


def test_w205_inconsistent_punctuation() -> None:
    assert lint_codes('claim "Built a."; claim "Designed b";', end="end: 2021;") == ["W205"]
    assert lint_codes('claim "Built a."; claim "Designed b.";', end="end: 2021;") == []


def test_w210_ownership_verbs_need_scope_or_evidence() -> None:
    assert lint_codes('claim lead(what: "the migration");') == ["W210"]
    assert lint_codes('claim lead(what: "the migration", with: "a team of 4");') == []
    assert lint_codes('claim lead(what: "the migration") evidence("https://e.io");') == []
    assert lint_codes('claim "Led the migration.";', end="end: 2021;") == ["W210"]
    assert "W210" not in lint_codes('claim "Led a team of 4.";', end="end: 2021;")  # a number counts as scope
    assert lint_codes('claim contribute(what: "to the API");') == []               # contribution verbs are not flagged


def test_lint_can_be_disabled_and_never_blocks_loading() -> None:
    src = exp('claim "Responsible for deployments.";')
    assert not [d for d in load(src, lint=False)[1] if d.code.startswith("W2")]
    profile, diags = load(src)
    assert profile is not None and all(d.severity == "warning" for d in diags if d.code.startswith("W2"))


# ---- CLI
def test_cli_compose_and_draft(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    f = tmp_path / "x.cvml"
    f.write_text(exp('claim build(what: "a service", using: ["Go"]); claim "Plain text claim.";'))
    assert cli_main(["compose", str(f)]) == 0
    out = capsys.readouterr().out
    assert "Build a service using Go." in out and "1 structured claim(s)" in out
    assert cli_main(["draft", "--verb", "reduce", "--what", "build times", "--result", "a 40% saving"]) == 0
    out = capsys.readouterr().out
    assert "Reduced build times, resulting in a 40% saving." in out and 'claim reduce(what: "build times"' in out
    assert cli_main(["draft", "--verb", "fly", "--what", "x"]) == 1
    assert cli_main(["draft", "--what", "x"]) == 2
    assert cli_main(["draft", "--list-verbs"]) == 0


def test_cli_draft_interactive(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    answers = iter(["reduce", "build times", "Bazel, CI", "", "", "", "a 40% saving", ""])
    monkeypatch.setattr("builtins.input", lambda _="": next(answers))
    assert cli_main(["draft", "-i"]) == 0
    assert "Reduced build times using Bazel and CI, resulting in a 40% saving." in capsys.readouterr().out

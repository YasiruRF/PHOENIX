from pathlib import Path

import pytest

from phoenix.cvml import load
from phoenix.cvml.cli import main as cli_main
from phoenix.cvml.optimise import (
    Config, Trial, better, optimise_presentation, suggest_content,
)
from phoenix.cvml.tailor import _keyword_in, tailor
from phoenix.evaluation.reference_ats import JobSpec

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "cvml" / "jordan_views.cvml"
JOB = JobSpec("j", required=["Python", "Go", "Kafka"], preferred=["Kubernetes", "AWS", "Rust"])


@pytest.fixture(scope="module")
def profile():
    return load(EXAMPLE.read_text(encoding="utf-8"))[0]


# ---- comparator
def test_comparator_prefers_feasible_then_readability_then_larger_font_then_fewer_changes() -> None:
    t = lambda cfg, r, ok=True: Trial(cfg, r, 1, ok)
    base = Config()
    assert better(t(base, 50), t(Config(style="compact"), 99, ok=False))                  # feasible beats infeasible
    assert better(t(Config(style="harvard"), 99.5), t(base, 99.0))                         # clearly higher readability
    assert better(t(base, 99.0), t(Config(font_delta=0.8), 99.01))                         # tie -> larger font
    assert better(t(base, 99.0), t(Config(headings="short"), 99.0))                        # tie -> fewer changes
    assert not better(t(base, 99.0), t(base, 99.0))


# ---- presentation search
def test_search_stops_when_nothing_improves_and_reports_why(profile) -> None:
    res = optimise_presentation(tailor(profile, "backend"), profile, JOB, target=100.0, budget=60)
    assert res.stop_reason.startswith("no variant improved") or "target" in res.stop_reason
    assert res.best_card.readability >= res.baseline_readability - 1e-9
    assert len(res.trials) <= 60


def test_search_respects_the_budget(profile) -> None:
    res = optimise_presentation(tailor(profile, "backend"), profile, JOB, target=100.0, budget=3, mode="grid")
    assert len(res.trials) == 3 and res.stop_reason == "budget exhausted"
    with pytest.raises(ValueError):
        optimise_presentation(tailor(profile, "backend"), profile, JOB, budget=0)


def test_search_never_leaves_the_readable_font_floor(profile) -> None:
    res = optimise_presentation(tailor(profile, "backend"), profile, JOB, target=100.0, budget=60, mode="grid")
    from phoenix.cvml.render.styles import STYLES
    assert all(STYLES[t.config.style].base_size - t.config.font_delta >= 8.2 - 1e-9 for t in res.trials)


def test_infeasible_configs_never_win(profile) -> None:
    res = optimise_presentation(tailor(profile, "backend"), profile, JOB, target=100.0, max_pages=1, mode="grid")
    feasible = [t for t in res.trials if t.feasible]
    best = next(t for t in res.trials if t.config == res.best)
    assert feasible and best.feasible and best.pages <= 1


def test_search_only_changes_presentation_never_content(profile) -> None:
    before = profile.model_dump_json()
    optimise_presentation(tailor(profile, "backend"), profile, JOB, target=100.0, budget=10)
    assert profile.model_dump_json() == before


# ---- content suggestions
def test_suggestions_come_only_from_hidden_true_content_and_never_edit_the_source(profile) -> None:
    before = profile.model_dump_json()
    job = JobSpec("p", required=["Kubernetes", "Terraform"], preferred=["AWS"])
    adds, reason, cov_before, cov_after = suggest_content(profile, "backend", job, Config(), target=0.95, max_pages=2)
    assert profile.model_dump_json() == before                       # source untouched
    assert adds and cov_after > cov_before
    history = " ".join(c.text for c in profile.all_claims()) + " " + " ".join(i for g in profile.skills for i in g.items)
    for a in adds:
        assert a.keywords and all(_keyword_in(k, history) for k in a.keywords)  # every keyword is in your own words
        assert a.pages <= 2


def test_suggestions_never_invent_a_keyword_that_is_not_in_the_history(profile) -> None:
    job = JobSpec("r", required=["Rust", "Haskell"])
    adds, reason, b, a = suggest_content(profile, "backend", job, Config())
    assert adds == [] and a == b and "no hidden content" in reason


def test_suggestions_stop_at_the_target_and_respect_the_page_budget(profile) -> None:
    job = JobSpec("p", required=["Kubernetes"], preferred=["Terraform", "AWS"])
    adds, reason, b, a = suggest_content(profile, "backend", job, Config(), target=0.5, max_pages=2)
    assert a >= 0.5 and reason.startswith("target")
    adds, reason, b, a = suggest_content(profile, "backend", job, Config(), target=1.0, max_pages=1, max_additions=1)
    assert len(adds) <= 1


# ---- CLI
def test_cli_optimise_and_score(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    job = tmp_path / "job.json"
    job.write_text('{"title": "T", "required": ["Kubernetes"], "preferred": ["Terraform"]}')
    assert cli_main(["optimise", str(EXAMPLE), "--view", "backend", "--job", str(job), "--out", str(tmp_path / "o"),
                     "--budget", "12"]) == 0
    out = capsys.readouterr().out
    assert "PRESENTATION SEARCH" in out and "CONTENT SELECTION" in out and "never edited" in out
    assert (tmp_path / "o" / "suggestions.json").exists()
    assert cli_main(["score", str(EXAMPLE), "--view", "backend", "--job", str(job), "--representations", "pdf,txt"]) == 0
    assert "READABILITY" in capsys.readouterr().out
    assert cli_main(["score", str(EXAMPLE), "--view", "nope"]) == 2
    assert cli_main(["score", str(EXAMPLE), "--view", "backend", "--representations", "rtf"]) == 2

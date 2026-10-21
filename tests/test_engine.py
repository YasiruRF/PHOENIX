import json
from pathlib import Path

import jsonschema
import pytest

from phoenix.cvml import load
from phoenix.cvml.cli import main as cli_main
from phoenix.cvml.render.engine import FORMATS, BuildOptions, BuildResult, Format, build_all, register_format
from phoenix.cvml.render.jsonresume import to_jsonresume
from phoenix.cvml.render.model import build_document
from phoenix.cvml.render.styles import HEADING_SETS, STYLES, get_style
from phoenix.cvml.tailor import tailor
from phoenix.evaluation.reference_ats import ReferenceATS, JobSpec
from phoenix.pdfinspect.compare import inspect

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "cvml" / "jordan_views.cvml"
STRESS = ROOT / "examples" / "cvml" / "stress_test.cvml"
SCHEMA = json.loads((ROOT / "tests" / "data" / "jsonresume-schema.json").read_text())


def tailored(path: Path = EXAMPLE, view: str = "backend"):
    profile, diags = load(path.read_text(encoding="utf-8"))
    assert profile is not None, [d.format() for d in diags]
    return tailor(profile, view)


def test_every_registered_format_builds(tmp_path: Path) -> None:
    results = build_all(tailored(), list(FORMATS), tmp_path, "cv", BuildOptions(source_text="x"))
    assert {r.format for r in results} == set(FORMATS) >= {"pdf", "docx", "html", "md", "txt", "json", "jsonresume"}
    assert all(Path(r.path).stat().st_size > 0 and r.ok for r in results)


def test_unknown_format_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(KeyError, match="available"):
        build_all(tailored(), ["rtf"], tmp_path, "cv")


def test_a_new_format_is_one_function_and_one_registration(tmp_path: Path) -> None:
    def build(t, doc, path, o):
        path.write_text("\n".join(doc.strings()), encoding="utf-8")
        return BuildResult("plain2", str(path))
    register_format(Format("plain2", ".p2", "test format", build))
    try:
        [r] = build_all(tailored(), ["plain2"], tmp_path, "cv")
        assert "Jordan Avery" in Path(r.path).read_text(encoding="utf-8")
    finally:
        FORMATS.pop("plain2")


# ---- JSON Resume: validated against the official schema
@pytest.mark.parametrize("path,view", [(EXAMPLE, "backend"), (EXAMPLE, "platform"), (STRESS, "main")])
def test_jsonresume_validates_against_the_official_schema(path: Path, view: str) -> None:
    jsonschema.Draft7Validator(SCHEMA).validate(to_jsonresume(tailored(path, view)))


def test_jsonresume_mapping_choices() -> None:
    jr = to_jsonresume(tailored(STRESS, "main"))
    assert jr["basics"]["location"] == {"address": "Zürich, Switzerland"}
    assert [p["network"] for p in jr["basics"]["profiles"]] == ["GitHub"]
    assert jr["basics"]["url"] == "https://example.org/zoe"
    assert [w["name"] for w in jr["work"]] == ["Northwind Systems & Co.", "Lattice Works"]
    assert jr["volunteer"][0]["organization"] == "Open Source Maintainers Guild"  # leadership kind -> volunteer
    assert "endDate" not in jr["work"][0]  # still current
    assert "status" not in json.dumps(jr) and "evidence" not in json.dumps(jr)


# ---- text formats
def test_html_escapes_content_and_has_no_scripts(tmp_path: Path) -> None:
    src = ('cvml 0.2;\nperson { name: "A <b>"; email: "a@x.io"; }\nview "v" { tags: ["x"]; }\n'
           'experience "R&D <script>alert(1)</script>" { role: "r"; start: 2020; claim "x < y & z > w"; }')
    profile, _ = load(src)
    from phoenix.cvml.render.text_formats import render_html
    render_html(build_document(tailor(profile, "v")), str(tmp_path / "o.html"))
    out = (tmp_path / "o.html").read_text(encoding="utf-8")
    assert "<script>" not in out and "&lt;script&gt;" in out and "x &lt; y &amp; z &gt; w" in out


def test_markdown_and_text_carry_the_same_words(tmp_path: Path) -> None:
    from phoenix.cvml.coverage import tokens
    results = {r.format: Path(r.path).read_text(encoding="utf-8")
               for r in build_all(tailored(STRESS, "main"), ["md", "txt", "html"], tmp_path, "cv")}
    want = tokens("\n".join(build_document(tailored(STRESS, "main")).strings()))
    for fmt, text in results.items():
        assert want <= tokens(text), (fmt, want - tokens(text))


# ---- styles and heading vocabularies
@pytest.mark.parametrize("style", sorted(STYLES))
def test_every_style_is_clean_single_column_text(style: str, tmp_path: Path) -> None:
    [r] = build_all(tailored(STRESS, "main"), ["pdf"], tmp_path, "cv", BuildOptions(style=style))
    assert inspect(r.path).findings == []


@pytest.mark.parametrize("headings", sorted(HEADING_SETS))
def test_every_heading_set_is_recognised_by_the_reference_ats(headings: str, tmp_path: Path) -> None:
    [r] = build_all(tailored(STRESS, "main"), ["pdf"], tmp_path, "cv", BuildOptions(headings=headings))
    sections = ReferenceATS().run(r.path, JobSpec("j", ["Go"])).classify.classification.sections
    assert set(sections) >= {"SUMMARY", "SKILLS", "EXPERIENCE", "PROJECTS", "AWARDS", "EDUCATION", "LEADERSHIP"}


def test_unknown_style_and_headings() -> None:
    with pytest.raises(KeyError):
        get_style("neon")
    with pytest.raises(KeyError):
        build_document(tailored(), "weird")


def test_stress_document_comes_out_clean_even_though_the_source_is_not(tmp_path: Path) -> None:
    """The source contains ligatures, a non-breaking hyphen and NBSP; no format may emit them."""
    paths = [r.path for r in build_all(tailored(STRESS, "main"), ["pdf", "html", "md", "txt"], tmp_path, "cv")]
    from phoenix.pdfinspect.extractors import extract_with_pymupdf
    for p in paths:
        text = extract_with_pymupdf(p).text if p.endswith(".pdf") else Path(p).read_text(encoding="utf-8")
        assert not any(ch in text for ch in "ﬁﬂ‑ "), p


# ---- CLI
def test_cli_build_with_new_formats_and_options(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    assert cli_main(["build", str(EXAMPLE), "--view", "backend", "--out", str(tmp_path), "--formats",
                     "pdf,html,md,txt,jsonresume", "--style", "harvard", "--headings", "short"]) == 0
    assert {p.suffix for p in tmp_path.iterdir()} == {".pdf", ".html", ".md", ".txt", ".json"}
    assert cli_main(["build", str(EXAMPLE), "--view", "backend", "--out", str(tmp_path), "--style", "neon"]) == 2


def test_cli_formats_lists_everything(capsys: pytest.CaptureFixture) -> None:
    assert cli_main(["formats"]) == 0
    out = capsys.readouterr().out
    assert all(name in out for name in (*FORMATS, *STYLES, *HEADING_SETS))

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pymupdf
import pytest
from docx import Document as WordDocument

from phoenix.cvml import load
from phoenix.cvml.coverage import tokens
from phoenix.cvml.cli import main as cli_main
from phoenix.cvml.render import build_document, fit_pdf, profile_json, render_docx, render_pdf, visible_json
from phoenix.cvml.render import pdf as pdf_mod
from phoenix.cvml.render.docx_out import read_docx_text
from phoenix.cvml.render.embed import MirrorError, embed_visible_json, mirror_gap, read_embedded
from phoenix.cvml.render.model import clean_text, fmt_range
from phoenix.cvml.tailor import tailor
from phoenix.evaluation.reference_ats import JobSpec, ReferenceATS
from phoenix.generator.render import dejavu_available
from phoenix.pdfinspect.compare import inspect
from phoenix.pdfinspect.extractors import EXTRACTORS, extract_with_pymupdf

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "cvml" / "jordan_views.cvml"
HEAD = 'cvml 0.2;\nperson { name: "A B"; email: "a@x.io"; summary: "base"; }\n'


def doc_for(view: str = "backend"):
    profile, _ = load(EXAMPLE.read_text(encoding="utf-8"))
    return tailor(profile, view)


# ---- document model
def test_sections_follow_the_views_order_and_leadership_is_separate() -> None:
    src = HEAD + ('view "v" { tags: ["x"]; sections: ["leadership", "summary", "experience"]; }'
                  'experience "Co" { role: "r"; start: 2020; end: present; claim "w"; }'
                  'experience "Club" { role: "Chair"; start: 2021; kind: "leadership"; claim "l"; }')
    profile, diags = load(src)
    d = build_document(tailor(profile, "v"))
    assert [s.key for s in d.sections] == ["leadership", "summary", "experience"]
    assert d.sections[0].entries[0].title == "Chair, Club" and d.sections[2].entries[0].title == "r, Co"


def test_current_flag_distinguishes_ongoing_from_undated() -> None:
    src = HEAD + ('project "Live" { end: present; claim "a"; } project "Undated" { claim "b"; }'
                  'project "Dated" { start: 2020-05; end: 2021; claim "c"; }'
                  'award "Won" { date: 2026; end: present; claim "d"; }'
                  'view "v" { tags: ["x"]; sections: ["projects", "awards"]; }')
    d = build_document(tailor(load(src)[0], "v"))
    dates = {e.title: e.dates for s in d.sections for e in s.entries}
    assert dates == {"Live": "Ongoing", "Undated": "", "Dated": "May 2020 – 2021", "Won": "2026 – Ongoing"}


def test_fmt_range() -> None:
    from phoenix.cvml.ir import PartialDate as D
    assert fmt_range(D(year=2022, month=3), None, True, "Present") == "Mar 2022 – Present"
    assert fmt_range(D(year=2022), D(year=2023, month=12), False, "Present") == "2022 – Dec 2023"
    assert fmt_range(None, None, False, "Present") == ""


def test_compatibility_characters_never_reach_the_document() -> None:
    assert clean_text("Conﬂuent Kafka‑based Montréal") == "Confluent Kafka-based Montréal"
    src = HEAD.replace("base", "Conﬂuent pipelines") + 'view "v" { tags: ["x"]; }'
    text = "\n".join(build_document(tailor(load(src)[0], "v")).strings())
    assert not any(ch in text for ch in "ﬁﬂ ‑")


# ---- PDF
def test_pdf_is_deterministic_and_clean(tmp_path: Path) -> None:
    d = build_document(doc_for())
    a, b = render_pdf(d, str(tmp_path / "a.pdf")), render_pdf(d, str(tmp_path / "b.pdf"))
    assert hashlib.sha256(Path(a).read_bytes()).digest() == hashlib.sha256(Path(b).read_bytes()).digest()
    report = inspect(a)
    assert report.findings == [] and report.is_reliable


def test_every_visible_string_is_extractable_by_every_parser(tmp_path: Path) -> None:
    d = build_document(doc_for("platform"))
    pdf = render_pdf(d, str(tmp_path / "p.pdf"))
    want = tokens("\n".join(d.strings()))
    for name, extract in EXTRACTORS.items():
        missing = want - tokens(extract(pdf).text)
        # line-break hyphenation can split a hyphenated word in some extractors; nothing else may go missing
        assert all("-" in m or m.isdigit() for m in missing) or not missing, (name, missing)


def test_reference_ats_finds_every_section(tmp_path: Path) -> None:
    src = HEAD + ('view "v" { tags: ["x"]; }'
                  'experience "Co" { role: "r"; start: 2020; end: present; claim "Built Go services."; }'
                  'experience "Club" { role: "Chair"; start: 2021; kind: "leadership"; claim "Ran events."; }'
                  'project "P" { claim "Made a tool."; } award "W" { date: 2026; claim "Won."; }'
                  'education "U" { degree: "BSc"; start: 2015; end: 2019; }'
                  'skills "L" { items: ["Go"]; }')
    d = build_document(tailor(load(src)[0], "v"))
    trace = ReferenceATS().run(render_pdf(d, str(tmp_path / "c.pdf")), JobSpec("j", ["Go"]))
    sections = trace.classify.classification.sections
    assert set(sections) >= {"SUMMARY", "EDUCATION", "SKILLS", "EXPERIENCE", "PROJECTS", "AWARDS", "LEADERSHIP"}
    assert "Ran events." in sections["LEADERSHIP"] and "Ran events." not in sections["PROJECTS"]


def test_pdf_metadata_is_honest_not_synthetic(tmp_path: Path) -> None:
    pdf = render_pdf(build_document(doc_for()), str(tmp_path / "m.pdf"))
    meta = pymupdf.open(pdf).metadata
    assert meta["author"] == "Jordan Avery" and "SYNTHETIC" not in (meta["subject"] or "").upper()


def test_fit_shrinks_to_page_budget_and_reports_when_it_cannot(tmp_path: Path) -> None:
    claims = "".join(f'claim "Bullet number {i} describing some work that was done at length." ;' for i in range(60))
    src = HEAD + 'view "v" { tags: ["x"]; }' + f'experience "Co" {{ role: "r"; start: 2020; {claims} }}'
    d = build_document(tailor(load(src)[0], "v"))
    free = fit_pdf(d, str(tmp_path / "f.pdf"), max_pages=10)
    assert free.fits and free.font_size == 9.2
    tight = fit_pdf(d, str(tmp_path / "t.pdf"), max_pages=1)
    assert not tight.fits and tight.font_size == 8.2 and tight.pages > 1  # stops at the readable floor


def test_unicode_font_fallback_and_refusal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    src = HEAD.replace('"A B"', '"Łukasz Żak"') + 'view "v" { tags: ["x"]; }'
    d = build_document(tailor(load(src)[0], "v"))
    if dejavu_available():
        pdf = render_pdf(d, str(tmp_path / "u.pdf"))
        assert "Łukasz".lower() in extract_with_pymupdf(pdf).text.lower()
    monkeypatch.setattr(pdf_mod, "dejavu_available", lambda: False)
    with pytest.raises(pdf_mod.UnsupportedCharacters):
        render_pdf(d, str(tmp_path / "x.pdf"))


# ---- DOCX
def test_docx_contains_every_string_with_real_styles(tmp_path: Path) -> None:
    t = doc_for()
    d = build_document(t)
    path = render_docx(d, str(tmp_path / "c.docx"))
    assert tokens("\n".join(d.strings())) <= tokens(read_docx_text(path))
    word = WordDocument(path)
    assert word.tables == []
    n_bullets = sum(p.style.name == "List Bullet" for p in word.paragraphs)
    assert n_bullets == sum(len(e.bullets) for s in d.sections for e in s.entries)
    assert any(p.style.name == "Heading 1" for p in word.paragraphs)
    assert word.core_properties.author == "Jordan Avery"


def test_docx_bullets_do_not_use_the_symbol_font(tmp_path: Path) -> None:
    path = render_docx(build_document(doc_for()), str(tmp_path / "c.docx"))
    numbering = WordDocument(path).part.numbering_part.element.xml
    assert "Symbol" not in numbering and "•" in numbering


@pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice not installed")
def test_docx_exports_to_a_clean_pdf(tmp_path: Path) -> None:
    path = render_docx(build_document(doc_for()), str(tmp_path / "c.docx"))
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(tmp_path), path],
                   check=True, capture_output=True, timeout=180)
    assert inspect(str(tmp_path / "c.pdf")).findings == []


# ---- JSON
def test_profile_json_keeps_status_evidence_and_provenance() -> None:
    src = HEAD + ('view "v" { tags: ["x"]; }'
                  'experience "Co" { role: "r"; start: 2020; claim "a" verified evidence("https://e.io"); claim "b"; }')
    t = tailor(load(src)[0], "v")
    j = profile_json(t, src)
    assert j["claims_total"] == 2 and j["claims_verified"] == 1
    assert j["source_sha256"] == hashlib.sha256(src.encode()).hexdigest()
    claims = j["profile"]["experience"][0]["claims"]
    assert [c["status"] for c in claims] == ["verified", "claimed"] and claims[0]["evidence"] == ["https://e.io"]
    json.dumps(j)  # serialisable


def test_visible_json_carries_no_status_or_evidence() -> None:
    src = HEAD + ('view "v" { tags: ["x"]; }'
                  'experience "Co" { role: "r"; start: 2020; claim "a" verified evidence("https://secret.example"); }')
    blob = json.dumps(visible_json(build_document(tailor(load(src)[0], "v"))))
    assert "secret.example" not in blob and "verified" not in blob and "status" not in blob


# ---- embedding
def test_embedding_mirrors_the_page_and_round_trips(tmp_path: Path) -> None:
    d = build_document(doc_for())
    pdf = render_pdf(d, str(tmp_path / "e.pdf"))
    embed_visible_json(d, pdf)
    assert read_embedded(pdf)["name"] == "Jordan Avery"
    assert inspect(pdf).findings == []  # an attachment does not disturb parsing


def test_embedding_refuses_content_that_is_not_visible(tmp_path: Path) -> None:
    d = build_document(doc_for())
    pdf = render_pdf(d, str(tmp_path / "e.pdf"))
    d.sections[0].paragraphs.append("Secret keyword stuffing Rust Haskell")  # in the JSON, not on the page
    with pytest.raises(MirrorError, match="not visible"):
        embed_visible_json(d, pdf)
    assert read_embedded(pdf) is None
    assert {"rust", "haskell"} <= mirror_gap(visible_json(d), extract_with_pymupdf(pdf).text)


# ---- CLI
def test_cli_build_writes_all_formats(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    assert cli_main(["build", str(EXAMPLE), "--view", "backend", "--out", str(tmp_path), "--embed-json",
                     "--max-pages", "1"]) == 0
    out = capsys.readouterr().out
    assert "structural check: clean" in out and "visible-content JSON attached" in out
    assert {p.suffix for p in tmp_path.iterdir()} == {".pdf", ".docx", ".json"}
    assert read_embedded(str(tmp_path / "jordan_views-backend.pdf")) is not None


def test_cli_build_errors(tmp_path: Path) -> None:
    assert cli_main(["build", str(EXAMPLE), "--view", "nope", "--out", str(tmp_path)]) == 2
    assert cli_main(["build", str(EXAMPLE), "--view", "backend", "--out", str(tmp_path), "--formats", "rtf"]) == 2

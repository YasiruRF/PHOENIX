import io
import itertools
import random
import re
import zipfile
from pathlib import Path

import pytest
from docx import Document as WordDocument
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from phoenix.cvml import load
from phoenix.cvml.cli import main as cli_main
from phoenix.cvml.ir import Status
from phoenix.cvml.render.engine import BuildOptions, build_all
from phoenix.cvml.render.model import clean_text
from phoenix.cvml.render.styles import HEADING_SETS, STYLES
from phoenix.cvml.tailor import tailor
from phoenix.generator.profile import SAMPLE_PROFILE
from phoenix.generator.render import render
from phoenix.generator.variants import VariantSpec
from phoenix.importer import ImportError_, import_document
from phoenix.importer.extract import sniff
from phoenix.importer.parse import extract_dates, parse_date_token

ROOT = Path(__file__).resolve().parents[1]
STRESS = (ROOT / "examples" / "cvml" / "stress_test.cvml").read_text(encoding="utf-8")
nz = lambda s: re.sub(r"\s+", " ", clean_text(s or "")).strip().lower()


def imported(data: bytes, name: str = "cv.pdf", rebuild: bool = False):
    r = import_document(data, name, rebuild=rebuild)
    assert r.ok, [d for d in r.diagnostics if d["severity"] == "error"]
    profile, _ = load(r.cvml)
    return r, profile


def pdf(rows: list[tuple]) -> bytes:
    """Tiny layout DSL: (x, y, font, size, text). Several rows may share a y (title + right-aligned date)."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(612, 792))
    for x, y, font, size, text in rows:
        c.setFont(font, size)
        c.drawString(x, 792 - y, text)
    c.save()
    return buf.getvalue()


H, B, I = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"


def template_cv() -> bytes:
    """Structure of a typical designed CV: bold title + right-aligned date, ITALIC stack line, hanging-indent bullets."""
    y = 50
    rows = [(48, y, H, 22, "ADA LOVELACE"), (48, y + 24, B, 11, "Systems Engineer | Compilers & Tooling"),
            (48, y + 40, H, 9, "London, UK | +44 20 7946 0958 | ada@example.org"),
            (48, y + 52, H, 9, "github.com/ada | ada.example.org")]
    y += 80

    def line(text, font=H, size=10, x=48, dy=13):
        nonlocal y
        rows.append((x, y, font, size, text))
        y += dy

    line("PROFESSIONAL SUMMARY", B, 10.6, dy=16)
    line("Engineer who builds compilers and developer tooling."); y += 6
    line("TECHNICAL SKILLS", B, 10.6, dy=16)
    line("Languages: Rust, C++, Python"); line("Tools: LLVM, ANTLR4, Git"); y += 6
    line("PROFESSIONAL EXPERIENCE", B, 10.6, dy=16)
    rows.append((470, y, B, 10, "Mar 2021 \u2013 Present")); line("Compiler Engineer, Analytical Engines Ltd", B)
    line("London, UK  \u00b7  Rust, LLVM, MLIR", H, 9.5)
    rows.append((52, y, H, 10, "\u2022 Designed an optimiser pass that cut compile times by 30% across the whole product line"))
    y += 13; rows.append((64, y, H, 10, "and removed a class of miscompilations.")); y += 15
    rows.append((52, y, H, 10, "\u2022 Mentored four junior engineers.")); y += 20
    line("PROJECTS", B, 10.6, dy=16)
    rows.append((500, y, B, 10, "Ongoing")); line("Difference Engine: A Tiny VM (team of 2)", B)
    line("Rust, WebAssembly, fuzzing", I, 9.5)
    rows.append((52, y, H, 10, "\u2022 Built a small virtual machine with a fuzz-tested instruction decoder.")); y += 20
    line("COMPETITIONS & AWARDS", B, 10.6, dy=16)
    rows.append((500, y, B, 10, "2025")); line("Hack Zurich: Best Infrastructure Project", B)
    line("Selected to represent the UK at the international final in Brest, France")
    rows.append((52, y, H, 10, "\u2022 Led a team of four to build a zero-downtime migration tool in 48 hours.")); y += 20
    line("EDUCATION", B, 10.6, dy=16)
    rows.append((430, y, B, 10, "2015 \u2013 Jun 2019")); line("B.Sc. Computer Science, University of London", B)
    return pdf(rows)


# ---- the template-like PDF: guards every regression found while building the importer
def test_template_cv_is_read_correctly() -> None:
    r, p = imported(template_cv())
    assert (p.person.name, p.person.email, p.person.phone, p.person.location) == (
        "Ada Lovelace", "ada@example.org", "+44 20 7946 0958", "London, UK")
    assert p.person.headline == "Systems Engineer | Compilers & Tooling" and p.person.links == ["github.com/ada", "ada.example.org"]
    assert [(g.category, g.items) for g in p.skills] == [("Languages", ["Rust", "C++", "Python"]), ("Tools", ["LLVM", "ANTLR4", "Git"])]
    [job] = p.experience
    assert (job.role, job.organisation, str(job.start), job.current, job.location, job.stack) == (
        "Compiler Engineer", "Analytical Engines Ltd", "2021-03", True, "London, UK", ["Rust", "LLVM", "MLIR"])
    assert job.claims[0].text.endswith("across the whole product line and removed a class of miscompilations.")  # wrapped bullet joined
    assert len(job.claims) == 2


def test_italic_stack_line_directly_under_a_title_is_not_a_group_label() -> None:
    _, p = imported(template_cv())
    [proj] = p.projects
    assert proj.name == "Difference Engine: A Tiny VM" and proj.team == "team of 2" and proj.current
    assert proj.stack == ["Rust", "WebAssembly", "fuzzing"] and proj.group is None


def test_award_title_ending_in_project_is_not_a_section_heading() -> None:
    _, p = imported(template_cv())
    [award] = p.awards
    assert award.title == "Hack Zurich: Best Infrastructure Project" and str(award.date) == "2025"
    assert award.detail == "Selected to represent the UK at the international final in Brest, France"
    assert [c.text for c in award.claims] == ["Led a team of four to build a zero-downtime migration tool in 48 hours."]
    assert len(p.projects) == 1


def test_education_split_and_dates() -> None:
    _, p = imported(template_cv())
    [edu] = p.education
    assert (edu.degree, edu.institution, str(edu.start), str(edu.end)) == (
        "B.Sc. Computer Science", "University of London", "2015", "2019-06")


def test_template_cv_loses_no_text() -> None:
    r, _ = imported(template_cv())
    assert r.coverage["ratio"] >= 0.99 and r.coverage["words_not_placed"] == []


# ---- layouts produced by this project's own renderer (not what the importer was tuned on)
@pytest.mark.parametrize("style,headings,fmt", list(itertools.product(sorted(STYLES), sorted(HEADING_SETS), ["pdf", "docx", "md"])))
def test_round_trip_of_rendered_cvs_is_exact(style: str, headings: str, fmt: str, tmp_path: Path) -> None:
    prof, _ = load(STRESS)
    t = tailor(prof, "main")
    [res] = build_all(t, [fmt], tmp_path, "cv", BuildOptions(style=style, headings=headings))
    _, got = imported(Path(res.path).read_bytes(), f"cv.{fmt}")
    want = t.profile

    def sets(p):
        return {"claims": {nz(c.text) for c in p.all_claims()}, "exp": {nz(e.organisation) for e in p.experience},
                "proj": {nz(x.name) for x in p.projects}, "awards": {nz(a.title) for a in p.awards},
                "edu": {nz(e.institution) for e in p.education}, "skills": {nz(g.category) for g in p.skills}}
    assert sets(got) == sets(want)
    assert {nz(e.role) for e in got.experience} == {nz(e.role) for e in want.experience}
    assert got.person.name == clean_text(want.person.name) and got.person.email == want.person.email


def test_plain_text_round_trip_only_loses_project_sub_headings(tmp_path: Path) -> None:
    """Known limit: in plain text nothing distinguishes a group label from a title. No text may be lost."""
    prof, _ = load(STRESS)
    t = tailor(prof, "main")
    [res] = build_all(t, ["txt"], tmp_path, "cv")
    r, got = imported(Path(res.path).read_bytes(), "cv.txt")
    assert {nz(c.text) for c in got.all_claims()} == {nz(c.text) for c in t.profile.all_claims()}
    assert r.coverage["ratio"] >= 0.97


# ---- hand-written layouts the importer was never tuned on
EMDASH = """JANE DOE
Software Engineer
jane.doe@example.com | (555) 123-4567 | San Francisco, CA | linkedin.com/in/janedoe

SUMMARY
Engineer with ten years of experience building data platforms.

EXPERIENCE
Acme Corp \u2014 Senior Engineer                         03/2019 \u2013 Present
San Francisco, CA
\u2022 Led the migration of a monolith to services, cutting deploy time by 70%.
\u2022 Built a streaming pipeline in Python and Kafka.

Globex Inc \u2014 Software Engineer                      06/2016 \u2013 02/2019
\u2022 Wrote internal tooling used by 40 engineers.

EDUCATION
B.S. Computer Science, Stanford University, 2012 \u2013 2016
MSc Informatics | TU Berlin | 2017 - 2018

SKILLS
Languages: Python, Go, SQL
Tools: Kafka, Docker, Terraform
"""


def test_em_dash_titles_numeric_dates_and_inline_education_dates() -> None:
    r, p = imported(EMDASH.encode(), "cv.txt")
    assert p.person.phone == "(555) 123-4567"                       # opening parenthesis kept
    acme, globex = p.experience
    assert (acme.role, acme.organisation, str(acme.start), acme.current, acme.location) == (
        "Senior Engineer", "Acme Corp", "2019-03", True, "San Francisco, CA")
    assert (globex.role, globex.organisation, str(globex.start), str(globex.end)) == (
        "Software Engineer", "Globex Inc", "2016-06", "2019-02")
    assert [(e.degree, e.institution) for e in p.education] == [
        ("B.S. Computer Science", "Stanford University"), ("MSc Informatics", "TU Berlin")]
    assert r.coverage["ratio"] >= 0.99


def test_pipe_separated_titles() -> None:
    txt = "John Smith\njohn@smith.dev\n\nWork Experience\nSoftware Engineer | Initech GmbH | Jan 2020 - Present\n- Maintained the billing service.\n"
    _, p = imported(txt.encode(), "cv.txt")
    e = p.experience[0]
    assert (e.role, e.organisation, str(e.start), e.current) == ("Software Engineer", "Initech GmbH", "2020-01", True)


def test_wrapped_bullet_in_plain_text_is_not_a_new_entry() -> None:
    """Regression: the continuation test once looked at the wrong line."""
    txt = ("Sam Lee\nsam@lee.io\n\nEXPERIENCE\nEngineer, Acme Corp\nJan 2020 - Present\n"
           "- Introduced cost dashboards saving about 12% a quarter.\n"
           "Platform Engineer, Lattice Works\nJun 2018 - Jan 2020\n- Built things.\n")
    _, p = imported(txt.encode(), "cv.txt")
    assert [e.organisation for e in p.experience] == ["Acme Corp", "Lattice Works"]
    assert [len(e.claims) for e in p.experience] == [1, 1]


def test_two_column_layout_is_read_column_by_column() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        path = render(SAMPLE_PROFILE, str(Path(td) / "two.pdf"), VariantSpec(layout="two_column"))
        r, p = imported(Path(path).read_bytes())
    assert [(e.role, e.organisation, len(e.claims)) for e in p.experience] == [
        ("Senior Backend Engineer", "Riverline Data", 3), ("Backend Engineer", "Lattice Works", 2)]
    assert p.skills[0].items == SAMPLE_PROFILE.skills and r.coverage["ratio"] >= 0.99


def test_project_list_written_as_name_colon_bullets_becomes_projects() -> None:
    rows = [(48, 50, H, 20, "PAT QUINN"), (48, 80, H, 9, "pat@quinn.dev"), (48, 110, B, 10.6, "PROJECTS"),
            (48, 130, B, 10, "Additional Projects"),
            (52, 145, H, 10, "\u2022 Avera: browser extension that estimates the footprint of products."),
            (52, 160, H, 10, "\u2022 Coucou: extended an open-source desktop companion with telemetry.")]
    _, p = imported(pdf(rows))
    assert [(x.name, x.group) for x in p.projects] == [("Avera", "Additional Projects"), ("Coucou", "Additional Projects")]


# ---- dates
@pytest.mark.parametrize("text,start,end,current", [
    ("Dec 2025 \u2013 Aug 2026", (2025, 12), (2026, 8), False), ("2015 - 2023", (2015, None), (2023, None), False),
    ("03/2019 \u2013 Present", (2019, 3), None, True), ("2019-03 to 2021-05", (2019, 3), (2021, 5), False),
    ("Sept 2020 \u2013 Ongoing", (2020, 9), None, True)])
def test_date_ranges(text, start, end, current) -> None:
    d, rest = extract_dates(text)
    assert (d.start, d.end, d.current) == (start, end, current) and rest == ""


def test_date_parsing_edge_cases() -> None:
    assert parse_date_token("March 2020") == (2020, 3) and parse_date_token("2020") == (2020, None)
    d, _ = extract_dates("2025 \u2013 2024")
    assert d.end is None                                                     # reversed range: end dropped, not trusted
    d, _ = extract_dates("2024 \u2013 Mar 2028 (expected)")
    assert d.note == "expected"


def test_undated_entries_are_allowed_with_a_warning() -> None:
    txt = "Sam Lee\nsam@lee.io\n\nEXPERIENCE\nEngineer, Acme Corp\n- Built things.\n"
    r, p = imported(txt.encode(), "cv.txt")
    assert p.experience[0].start is None and any(d["code"] == "W013" for d in r.diagnostics)


# ---- invariants
def test_import_never_verifies_and_never_invents_text() -> None:
    for data, name in ((template_cv(), "cv.pdf"), (EMDASH.encode(), "cv.txt")):
        r, p = imported(data, name)
        assert all(c.status is Status.CLAIMED for c in p.all_claims())
        from phoenix.cvml.coverage import compare
        from phoenix.importer.extract import extract
        _, only_cvml = compare(p, extract(data, name).raw_text)
        months = {"jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"}
        # only date spellings (the coverage helper expands dates to ISO and "Mon YYYY") may appear on the CVML side
        assert all(re.fullmatch(r"\d{4}(-\d{2})?", t) or t in months for t in only_cvml), only_cvml


def test_ambiguous_titles_are_flagged_for_review() -> None:
    txt = "Sam Lee\nsam@lee.io\n\nEXPERIENCE\nVolunteer Developer, Credit Module, MBSL Bank\n2024 - 2025\n- Built it.\n"
    r, _ = imported(txt.encode(), "cv.txt")
    assert any("role/organisation" in x for x in r.review) and "REVIEW:" in r.cvml


def test_unknown_sections_are_kept_as_comments_not_dropped() -> None:
    txt = "Sam Lee\nsam@lee.io\n\nSUMMARY\nHello.\n\nCERTIFICATIONS\nAWS Solutions Architect\nCKA\n"
    r, _ = imported(txt.encode(), "cv.txt")
    assert "NOT IMPORTED" in r.cvml and "AWS Solutions Architect" in r.cvml
    assert r.stats["not_imported_sections"] == ["CERTIFICATIONS"]


def test_no_headings_at_all_is_reported_and_text_is_kept() -> None:
    r, _ = imported(b"Just some words\nwith no structure at all\nanywhere.\n", "cv.txt")
    assert any("No section headings" in n["message"] for n in r.notes) and "no structure" in r.cvml


# ---- scan and before/after
def test_scan_flags_symbol_font_bullets_and_rebuild_is_clean() -> None:
    rows = [(48, 50, H, 20, "SAM LEE"), (48, 76, H, 9, "sam@lee.io | London, UK"), (48, 110, B, 10.6, "EXPERIENCE"),
            (48, 130, B, 10, "Engineer, Acme Corp"), (460, 130, B, 10, "Jan 2020 \u2013 Present")]
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(612, 792))
    for x, y, font, size, text in rows:
        c.setFont(font, size)
        c.drawString(x, 792 - y, text)
    c.setFont("Symbol", 10)
    c.drawString(52, 792 - 146, "\u00b7")                                       # a bullet drawn in the Symbol font
    c.setFont(H, 10)
    c.drawString(64, 792 - 146, "Built the compiler and shipped it to customers worldwide.")
    c.save()
    r = import_document(buf.getvalue(), "cv.pdf")
    assert any("Symbol" in i for i in r.scan["issues"])
    assert r.rebuilt["findings"] == [] and r.rebuilt["readability"] >= 99
    assert r.rebuilt["readability"] > r.scan["readability"]["score"]
    assert {"kind", "pages", "per_extractor", "agreement", "caveat"} <= set(r.scan)


def test_docx_with_word_bullets_and_tab_aligned_dates() -> None:
    doc = WordDocument()
    doc.add_paragraph("SAM LEE")
    doc.add_paragraph("sam@lee.io | London, UK")
    doc.add_heading("Experience", level=1)
    p = doc.add_paragraph()
    p.add_run("Engineer, Acme Corp").bold = True
    p.add_run("\tJan 2020 \u2013 Present").bold = True
    doc.add_paragraph("Built the compiler used by the whole team.", style="List Bullet")
    doc.add_paragraph("Reduced build times by half.", style="List Bullet")
    buf = io.BytesIO()
    doc.save(buf)
    r, p = imported(buf.getvalue(), "cv.docx")
    e = p.experience[0]
    assert (e.role, e.organisation, str(e.start), e.current, len(e.claims)) == ("Engineer", "Acme Corp", "2020-01", True, 2)
    assert r.kind == "docx"


# ---- untrusted input
def test_file_types_are_decided_by_content_not_name() -> None:
    assert sniff(b"%PDF-1.7 ...", "x.txt") == "pdf" and sniff(b"hello", "x.pdf") == "text"
    with pytest.raises(ImportError_, match="not a Word"):
        sniff(b"PK\x03\x04" + b"junk", "x.docx")
    with pytest.raises(ImportError_, match="unsupported file type"):
        sniff(b"\x00\x01\x02binary", "x.bin")


@pytest.mark.parametrize("label,make,message", [
    ("damaged pdf", lambda: b"%PDF-1.7\n" + b"garbage" * 500, "damaged"),
    ("empty", lambda: b"", "empty"),
    ("whitespace", lambda: b"  \n\n ", "empty"),
    ("huge text", lambda: b"A" * 500_000, "too large"),
    ("not a docx zip", lambda: (lambda b: (zipfile.ZipFile(b, "w").writestr("a.txt", "x"), b.getvalue())[1])(io.BytesIO()), "not a Word"),
])
def test_bad_files_are_refused_with_a_clear_message(label, make, message) -> None:
    with pytest.raises(ImportError_, match=message):
        import_document(make(), "x")


def test_zip_bomb_docx_is_refused() -> None:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", "<x/>")
        z.writestr("pad.bin", b"\0" * (45 * 1024 * 1024))
    with pytest.raises(ImportError_, match="unreasonable"):
        import_document(b.getvalue(), "bomb.docx")


def test_encrypted_scanned_and_oversized_pdfs_are_refused() -> None:
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(template_cv())))
    w.encrypt("pw")
    buf = io.BytesIO()
    w.write(buf)
    with pytest.raises(ImportError_, match="password"):
        import_document(buf.getvalue(), "x.pdf")
    from PIL import Image
    b = io.BytesIO()
    c = canvas.Canvas(b)
    c.drawImage(ImageReader(Image.new("RGB", (200, 200), "white")), 72, 500, 100, 100)
    c.save()
    with pytest.raises(ImportError_, match="scanned"):
        import_document(b.getvalue(), "x.pdf")
    b = io.BytesIO()
    c = canvas.Canvas(b)
    for i in range(13):
        c.drawString(72, 700, f"page {i}")
        c.showPage()
    c.save()
    with pytest.raises(ImportError_, match="13 pages"):
        import_document(b.getvalue(), "x.pdf")


def test_fuzzed_inputs_never_crash_and_always_yield_loadable_cvml() -> None:
    """Shuffled, truncated and garbage text: either a clean refusal or CVML that loads. Never another exception."""
    rng = random.Random(42)
    base = EMDASH.splitlines()
    for _ in range(150):
        lines = base[:]
        rng.shuffle(lines)
        text = "\n".join(lines[: rng.randint(1, len(lines))])
        if rng.random() < .3:
            text = "".join(rng.choice(text + '"\\{};:()|\u2022\u2013') for _ in range(rng.randint(5, 400)))
        if rng.random() < .2:
            text = text.replace("\n", "\n\n")
        try:
            r = import_document(text.encode("utf-8", "ignore"), "fuzz.txt", rebuild=False)
        except ImportError_:
            continue
        assert r.ok, (text[:200], [d for d in r.diagnostics if d["severity"] == "error"][:2])
        profile, _ = load(r.cvml)
        assert all(c.status is Status.CLAIMED for c in profile.all_claims())


def test_hostile_strings_are_escaped_into_valid_cvml() -> None:
    nasty = 'Sam "The Quote" Lee\nsam@lee.io\n\nEXPERIENCE\nDev, Acme "Inc" \\ Co\n2020 - 2021\n- Did {braces}; and "quotes"\\ and \x0b control chars\n'
    r, p = imported(nasty.encode(), "cv.txt")
    assert '"The Quote"' in p.person.name and "{braces}" in p.experience[0].claims[0].text


# ---- CLI
def test_cli_import_writes_a_loadable_file_and_refuses_to_overwrite(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    src = tmp_path / "ada.pdf"
    src.write_bytes(template_cv())
    out = tmp_path / "ada.cvml"
    assert cli_main(["import", str(src), "--out", str(out)]) == 0
    text = capsys.readouterr().out
    assert "wrote" in text and "before" in text.lower() and "after" in text.lower()
    assert load(out.read_text(encoding="utf-8"))[0] is not None
    assert cli_main(["import", str(src), "--out", str(out)]) == 1            # no silent overwrite
    assert cli_main(["import", str(src), "--out", str(out), "--force"]) == 0
    assert cli_main(["import", str(tmp_path / "missing.pdf")]) == 2
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"%PDF-1.7 garbage")
    assert cli_main(["import", str(bad)]) == 2

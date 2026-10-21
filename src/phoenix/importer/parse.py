"""Heuristic CV parser: Rows -> structured content (ImportedCV).

It is a best-effort reader, not an oracle. Rules of the road:
  * nothing is invented: every output string is text that was in the file (dates are normalised, ALL CAPS names are title-cased);
  * what cannot be placed is kept (as `other` sections or review notes), never dropped silently;
  * anything ambiguous is flagged for the author to confirm.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .extract import Extracted, Row

MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_YEAR = r"(?:19|20)\d{2}"
_DATE = rf"(?:(?:{_MON})\.?\s+{_YEAR}|(?:0?[1-9]|1[0-2])/{_YEAR}|{_YEAR}-(?:0[1-9]|1[0-2])(?!\d)|{_YEAR})"
_OPEN = r"(?:present|current|ongoing|now|today|in progress)"
RANGE_RE = re.compile(rf"(?P<s>{_DATE})\s*(?:–|—|-|\bto\b)\s*(?P<e>{_DATE}|{_OPEN})(?:\s*\((?P<n>[^)]*)\))?", re.I)
SINGLE_RE = re.compile(rf"^\s*(?P<s>{_DATE})\s*(?:\((?P<n>[^)]*)\))?\s*$", re.I)
OPEN_ONLY_RE = re.compile(rf"^\s*{_OPEN}\s*$", re.I)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"(?<![\w)])\+?\(?\d[\d\s().-]{7,}\d")
URL_RE = re.compile(r"^(?:https?://|www\.)?[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}(?:/\S*)?$", re.I)
TEAM_RE = re.compile(r"\s*\((team of \d+[^)]*)\)\s*$", re.I)

SECTIONS: dict[str, set[str]] = {
    "summary": {"summary", "professional summary", "profile", "professional profile", "about", "about me", "objective",
                "career objective", "personal statement", "executive summary"},
    "skills": {"skills", "technical skills", "core skills", "key skills", "core competencies", "competencies",
               "technologies", "tools", "skills and tools", "skills & tools"},
    "experience": {"experience", "professional experience", "work experience", "work history", "employment",
                   "employment history", "career history", "relevant experience", "industry experience", "internships"},
    "education": {"education", "academic background", "qualifications", "education and training", "academic qualifications"},
    "awards": {"awards", "honors", "honours", "achievements", "competitions", "competitions & awards",
               "awards & honors", "awards and achievements", "honors & awards", "awards & achievements"},
    "leadership": {"leadership", "leadership & community", "leadership and community", "community",
                   "community involvement", "extracurricular activities", "extracurriculars", "activities"},
    "volunteer": {"volunteering", "volunteer experience", "volunteer work"},
    "other": {"certifications", "certificates", "publications", "languages", "interests", "hobbies", "references",
              "courses", "training", "patents", "talks", "affiliations", "memberships"},
}
ROLE_WORDS = {"engineer", "developer", "intern", "manager", "secretary", "instructor", "analyst", "designer", "lead",
              "director", "assistant", "officer", "consultant", "architect", "scientist", "researcher", "technician",
              "administrator", "coordinator", "specialist", "president", "chair", "member", "volunteer", "student",
              "teacher", "tutor", "mentor", "founder", "co-founder", "head", "associate", "trainee", "programmer"}
ORG_WORDS = {"ltd", "pvt", "inc", "llc", "corp", "corporation", "company", "co.", "university", "college", "institute",
             "school", "bank", "labs", "lab", "group", "foundation", "society", "association", "club", "branch",
             "department", "technologies", "systems", "solutions", "studio", "ieee", "gmbh", "plc"}
INST_WORDS = {"university", "college", "institute", "school", "academy", "polytechnic"}
DEGREE_RE = re.compile(r"\b(bachelor|master|b\.?\s?sc|m\.?\s?sc|b\.?\s?eng|m\.?\s?eng|ph\.?\s?d|doctorate|diploma|degree|"
                       r"certificate|a/l|o/l|gce|hnd|associate|mba|bba|b\.?\s?a\b|m\.?\s?a\b|b\.?\s?s\b|m\.?\s?s\b)", re.I)


@dataclass
class Note:
    level: str            # info | review
    message: str


@dataclass
class Dates:
    start: tuple[int, int | None] | None = None
    end: tuple[int, int | None] | None = None
    current: bool = False
    note: str | None = None


@dataclass
class Entry:
    kind: str                         # experience | leadership | volunteer | project | education | award
    title: str
    heading: str = ""
    group: str = ""
    title_bold: bool = False
    dates: Dates = field(default_factory=Dates)
    meta: list[str] = field(default_factory=list)
    bullets: list[str] = field(default_factory=list)
    review: list[str] = field(default_factory=list)


@dataclass
class ImportedCV:
    name: str = ""
    headline: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    links: list[str] = field(default_factory=list)
    summary: str = ""
    skills: list[tuple[str, list[str]]] = field(default_factory=list)
    entries: list[Entry] = field(default_factory=list)
    other: list[tuple[str, list[str]]] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)


# ---------------------------------------------------------------- helpers
def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z&/ ]", "", s.lower())).strip()


def section_kind(row: Row, body_size: float) -> str | None:
    t = row.text
    if not t or len(t) > 48 or row.is_bullet or row.right:
        return None
    key = _norm(t)
    if not key:
        return None
    visual = row.bold or t.isupper() or row.size >= body_size + 0.5 or row.segs[0].x0 == 0.0
    if not visual:
        return None
    for kind, names in SECTIONS.items():
        if key in names:
            return kind
    words = key.split()
    # "<qualifier> Projects" is a heading only if it looks like one: plural, short, no colon or digits, and set apart
    # visually (a title such as "Hack Zurich: Best Infrastructure Project" must not be mistaken for a heading)
    if (words[-1] == "projects" and len(words) <= 4 and ":" not in t and not re.search(r"\d", t)
            and (t.isupper() or row.size >= body_size + 0.4)):
        return "projects"
    if key.startswith("competitions"):
        return "awards"
    return None


def parse_date_token(tok: str) -> tuple[int, int | None]:
    tok = tok.strip()
    year = int(re.search(r"(?:19|20)\d{2}", tok).group(0))
    m = re.search(rf"({_MON})", tok, re.I)
    if m:
        return year, MONTHS[m.group(1)[:3].lower()]
    n = re.fullmatch(r"(\d{1,2})/((?:19|20)\d{2})", tok)
    if n:
        return year, int(n.group(1))
    n = re.fullmatch(r"((?:19|20)\d{2})-(\d{2})", tok)
    return (year, int(n.group(2))) if n else (year, None)


def extract_dates(text: str) -> tuple[Dates | None, str]:
    """First date range in `text` (and the text without it)."""
    m = RANGE_RE.search(text)
    if not m:
        return None, text
    d = Dates(start=parse_date_token(m.group("s")), note=(m.group("n") or "").strip() or None)
    end = m.group("e")
    if re.fullmatch(_OPEN, end, re.I):
        d.current = True
    else:
        d.end = parse_date_token(end)
    if d.end and d.start and d.start > d.end:
        d.end = None
    return d, (text[:m.start()] + " " + text[m.end():]).strip(" |·-–—,;")


def date_only(text: str) -> Dates | None:
    t = text.strip()
    if OPEN_ONLY_RE.match(t):
        return Dates(current=True)
    m = SINGLE_RE.match(t)
    if m:
        return Dates(start=parse_date_token(m.group("s")), note=(m.group("n") or "").strip() or None)
    d, rest = extract_dates(t)
    return d if d and not rest.strip(" |·,;") else None


def join_wrapped(parts: list[str]) -> str:
    out = ""
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if not out:
            out = p
        elif out.endswith("-") and p[:1].islower() and not out.endswith(" -"):
            out += p            # "real-" + "time" -> "real-time"
        else:
            out += " " + p
    return re.sub(r"\s+", " ", out)


def split_items(text: str) -> list[str]:
    items = [x.strip(" .;") for x in re.split(r",(?![^(]*\))|;", text)]
    return [x for x in items if x]


def title_case_name(s: str) -> str:
    """"ZOE NAIVE-SMITH" -> "Zoe Naive-Smith", "O'BRIEN" -> "O'Brien": capitalise every alphabetic run."""
    return re.sub(r"[^\W\d_]+", lambda m: m.group(0).capitalize() if len(m.group(0)) > 1 or m.group(0).isupper() else m.group(0), s)


def _has(words: set[str], text: str) -> bool:
    return any(re.sub(r"[^\w.-]", "", w).lower() in words for w in text.split())


def split_role_org(title: str) -> tuple[str, str, bool]:
    """(role, organisation, ambiguous)."""
    for sep in (" at ", " @ ", " | ", " – ", " — ", " - "):
        if sep in title:
            a, b = (x.strip() for x in title.split(sep, 1))
            if _has(ROLE_WORDS, b) and not _has(ROLE_WORDS, a) and _has(ORG_WORDS, a):
                return b, a, False
            return a, b, False
    parts = [p.strip() for p in title.split(",")]
    if len(parts) == 1:
        return "", title, True
    first, rest = parts[0], ", ".join(parts[1:])
    if _has(ORG_WORDS, first) and _has(ROLE_WORDS, rest) and not _has(ROLE_WORDS, first):
        return rest, first, len(parts) > 2
    return first, rest, len(parts) > 2


def split_degree_inst(title: str) -> tuple[str, str]:
    parts = [p.strip() for p in re.split(r"\s*[|,\u2013\u2014]\s*|\s+-\s+", title) if p.strip()]
    if len(parts) >= 2:
        for i in range(1, len(parts)):
            left, right = ", ".join(parts[:i]), ", ".join(parts[i:])
            if DEGREE_RE.search(left) and _has(INST_WORDS, right):
                return left, right
            if DEGREE_RE.search(right) and _has(INST_WORDS, left):
                return right, left
    if len(parts) >= 2 and DEGREE_RE.search(parts[0]):       # "M.Sc. Computer Science, ETH Zurich"
        return ", ".join(parts[:-1]), parts[-1]
    return "", title


def parse_meta(parts_in: list[str]) -> tuple[str, list[str], list[str]]:
    """(location, stack, notes) from detail rows such as 'Sri Lanka  ·  Revit, ANSYS, Go'."""
    location, stack, notes = "", [], []
    for line in parts_in:
        segs = [s.strip() for s in re.split(r"\s*[·•|]\s*", line) if s.strip()]
        for i, seg in enumerate(segs):
            few = len(seg.split()) <= 4 and not re.search(r"\d", seg)
            if i == 0 and not location and few and (len(segs) > 1 or "," not in seg or len(seg.split(",")) <= 2):
                if len(segs) > 1 or "," not in seg:
                    location = seg
                    continue
                location = seg
                continue
            if "," in seg and len(seg) < 160 and not seg.endswith("."):
                stack += split_items(seg)
            elif len(segs) == 1 and len(seg.split()) <= 3 and "," not in seg:
                stack.append(seg)
            else:
                notes.append(seg)
    return location, stack, notes


# ---------------------------------------------------------------- the parser
def parse(ex: Extracted) -> ImportedCV:
    rows = [r for r in ex.rows if r.text]
    cv = ImportedCV()
    sizes = sorted(r.size for r in rows if r.size)
    body = sizes[len(sizes) // 2] if sizes else 10.0

    # split into header + sections
    header: list[Row] = []
    sections: list[tuple[str, str, list[Row]]] = []   # (kind, heading text, rows)
    for r in rows:
        k = section_kind(r, body)
        if k:
            sections.append((k, r.text, []))
        elif sections:
            sections[-1][2].append(r)
        else:
            header.append(r)
    if not sections:
        cv.notes.append(Note("review", "No section headings were recognised (Summary, Skills, Experience, Education...). "
                                       "The text is kept at the end of the file as comments; add the structure by hand."))
    _parse_header(cv, header)
    margin = min((r.x0 for r in rows if not r.is_bullet and not r.right and r.size >= body - 0.1), default=0.0)
    for kind, heading, srows in sections:
        if kind == "summary":
            cv.summary = join_wrapped([*([cv.summary] if cv.summary else []), *[r.text for r in srows]])
        elif kind == "skills":
            cv.skills += _parse_skills(srows)
        elif kind == "other":
            cv.other.append((heading, [r.text for r in srows]))
            cv.notes.append(Note("info", f"Section “{heading}” has no CVML equivalent; kept as a comment at the end."))
        else:
            cv.entries += _parse_entries(kind, heading, srows, ex.kind == "pdf", cv, margin)
    if not sections:
        cv.other.append(("Unrecognised text", [r.text for r in rows]))
    return cv


def _parse_header(cv: ImportedCV, header: list[Row]) -> None:
    if not header:
        cv.notes.append(Note("review", "No header (name and contact details) was found."))
        return
    first = header[0].text
    if EMAIL_RE.search(first) or PHONE_RE.search(first):
        cv.notes.append(Note("review", "The first line looks like contact details, so the name was not detected."))
    else:
        cv.name = first
        if first.isupper():
            cv.name = title_case_name(first)
            cv.notes.append(Note("info", f"Name was ALL CAPS in the file; written as “{cv.name}”."))
        header = header[1:]
    loose: list[str] = []
    for r in header:
        text = r.text
        has_contact = EMAIL_RE.search(text) or PHONE_RE.search(text) or any(
            URL_RE.match(s.strip()) for s in re.split(r"\s*[|·•]\s*", text))
        if not has_contact and not cv.headline and len(text) < 120:
            cv.headline = text
            continue
        for seg in re.split(r"\s*[|·•]\s*|\s{3,}", text):
            seg = seg.strip()
            if not seg:
                continue
            em, ph = EMAIL_RE.search(seg), PHONE_RE.search(seg)
            if em and not cv.email:
                cv.email = em.group(0)
            elif ph and not cv.phone:
                cv.phone = ph.group(0).strip()
            elif URL_RE.match(seg) and "@" not in seg:
                cv.links.append(seg)
            elif not re.search(r"\d", seg) and not cv.location and len(seg) < 60:
                cv.location = seg
            else:
                loose.append(seg)
    if loose:
        cv.notes.append(Note("review", f"Header text not placed: {', '.join(loose[:4])}"))
    if not cv.email:
        cv.notes.append(Note("review", "No email address was found; add one to the person block."))


def _parse_skills(rows: list[Row]) -> list[tuple[str, list[str]]]:
    texts = [r.bullet_text if r.is_bullet else r.text for r in rows]
    if texts and all(":" not in t and "," not in t and len(t.split()) <= 4 for t in texts):
        return [("Skills", [t.strip(" .;") for t in texts if t.strip(" .;")])]      # one skill per line
    cats: list[list[str]] = []   # [category, text]
    for r in rows:
        text = r.bullet_text if r.is_bullet else r.text
        m = re.match(r"^([A-Z][^:]{1,45}):\s*(.*)$", text)
        if m:
            cats.append([m.group(1).strip(), m.group(2)])
        elif cats:
            cats[-1][1] = join_wrapped([cats[-1][1], text])
        else:
            cats.append(["Skills", text])
    return [(c, split_items(t)) for c, t in cats if split_items(t)]


def _continuation(row: Row, prev: str, margin: float, positional: bool, prev_text: str = "") -> bool:
    if prev not in ("bullet", "cont") or row.is_bullet or row.right or row.gap_before:
        return False
    if positional and row.x0 > margin + 4:
        return True
    unfinished = not prev_text.rstrip().endswith((".", "!", "?", ";", ":"))
    if positional:   # no hanging indent: only a clearly unfinished sentence continues
        return not row.bold and not row.italic and row.text[:1].islower() and unfinished
    return not row.bold and not row.italic and (row.text[:1].islower() or unfinished)


def _parse_entries(kind: str, heading: str, rows: list[Row], positional: bool, cv: ImportedCV,
                   page_margin: float = 0.0) -> list[Entry]:
    mapped = {"experience": "experience", "leadership": "leadership", "volunteer": "volunteer", "projects": "project",
              "education": "education", "awards": "award"}[kind]
    margin = page_margin  # the page's left margin: bullets and their wrapped lines sit to the right of it
    entries: list[Entry] = []
    cur: Entry | None = None
    last = ""   # bullet | cont | title | meta
    para: list[str] = []

    def flush_para() -> None:
        if cur is not None and para:
            text = join_wrapped(para)
            # descriptive prose is a claim in work/project entries; elsewhere it is a detail/note kept with the entry
            if len(text) > 60 and not cur.bullets and mapped in ("experience", "leadership", "volunteer", "project"):
                cur.bullets.append(text)
            else:
                cur.meta.append(text)
        para.clear()

    def new(row: Row) -> Entry:
        left = row.left
        right = row.right
        d, left = extract_dates(left)
        if d is None and right:
            d = date_only(right) or extract_dates(right)[0]
        e = Entry(mapped, left.strip(" |·-–—,;") or row.text, heading, title_bold=row.bold)
        if d:
            e.dates = d
        return e

    pending_group = ""
    for r in rows:
        text = r.text
        # an italic line labels the projects that follow only BETWEEN entries: directly under a title it is a tech stack
        if (mapped == "project" and r.italic and not r.is_bullet and not r.right and len(text) < 60
                and "," not in text and last in ("", "bullet", "cont")):
            flush_para()
            pending_group, last = text, ""      # an italic line on its own labels the projects that follow
            cur = None
            continue
        if r.is_bullet:
            flush_para()
            if cur is None:
                cur = Entry(mapped, heading.title(), heading)
                entries.append(cur)
                cur.review.append("bullets appeared before any entry title")
            cur.bullets.append(r.bullet_text)
            last = "bullet"
        elif _continuation(r, last, margin, positional, cur.bullets[-1] if cur and cur.bullets else "") and cur is not None and cur.bullets:
            cur.bullets[-1] = join_wrapped([cur.bullets[-1], text])
            last = "cont"
        elif cur is not None and last == "title" and (do := date_only(text)) and not cur.bullets and cur.dates.start is None and not cur.dates.current:
            cur.dates = do
        elif cur is not None and last in ("title", "meta") and not cur.bullets and not (r.bold and (r.right or cur.meta or cur.dates.start or cur.dates.current)) and not (
                last == "title" and r.bold and r.right) and not (
                mapped == "project" and last == "title" and r.bold and not cur.title_bold and not cur.meta) and not (
                (cur.dates.start or cur.dates.current) and extract_dates(r.left)[0] is not None):
            # still in the title block: details such as location, stack or a descriptive line
            if len(text) > 80 or text.endswith("."):
                para.append(text)
            else:
                flush_para()
                cur.meta.append(text)
            last = "meta"
        elif cur is not None and last in ("meta",) and para and not r.bold:
            para.append(text)
        else:
            flush_para()
            group = ""
            if (mapped == "project" and cur is not None and last == "title" and not cur.bullets and not cur.meta
                    and cur.dates.start is None and not cur.dates.current):
                group = cur.group or cur.title          # a title with nothing under it was a sub-heading
                entries.pop()
                cur = None
            elif cur is not None:
                group = cur.group
            cur = new(r)
            cur.group = group or pending_group
            entries.append(cur)
            last = "title"
    flush_para()
    return _split_bullet_only(entries, mapped, heading)


def _split_bullet_only(entries: list[Entry], mapped: str, heading: str) -> list[Entry]:
    """A project list written as bullets ("Avera: browser extension that...") becomes one project per bullet."""
    out: list[Entry] = []
    for e in entries:
        untitled = e.title == heading.title() and "bullets appeared before any entry title" in e.review
        label_only = not e.meta and e.dates.start is None and not e.dates.current and e.dates.end is None
        if mapped == "project" and (untitled or label_only):
            parts = [re.match(r"^([^:]{2,40}):\s+(.+)$", b) for b in e.bullets]
            if len(e.bullets) >= 2 and all(parts):
                group = e.group if untitled else e.title      # a title with only "Name: text" bullets is a label
                for m in parts:
                    out.append(Entry("project", m.group(1).strip(), heading, group=group, bullets=[m.group(2).strip()]))
                continue
        out.append(e)
    return out

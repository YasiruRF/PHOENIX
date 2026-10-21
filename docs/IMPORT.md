# Importing an existing CV

The guided flow starts here: **Import → Fix → Tailor → Test → Build.** You upload the CV you already have; the tool turns it into
editable CVML, tells you what machines make of the original file, and shows a before/after score once it has been rebuilt.

```bash
cvml import my_cv.pdf --out me.cvml        # or use the Import step in the web UI
```
Typical output (on the author's real CVs; the first score is the original file, the second the rebuild):
```
found 22 claims, 3 experience, 9 projects, 6 awards, 2 education, 4 skill groups
text placed in the CVML: 100%
what machines make of your original file:
  - Font 'SymbolMT' maps glyphs outside standard Unicode text and often extracts as garbage or blank characters.
  - Different parsers return noticeably different text from this file (agreement 0.82); reading order may be scrambled.
readability: before (your file) 86.2  ->  after (rebuilt from CVML) 99.7
```

## What it accepts
PDF (text-based, up to 12 pages, no password), Word (`.docx`), plain text, Markdown. The type is decided from the file's content, not
its name. **Scanned PDFs are refused** (no text layer): this tool does not do OCR. The hosted default size limit is 5 MB
(`PHOENIX_MAX_UPLOAD_MB`).

## How it reads a file
1. **Rows, not flat text.** PDFs are read with positions, bold, italic and font size, so a title and its right-aligned date become one row,
   wrapped bullet lines are recognised by their indent, and two-column pages are read column by column. DOCX uses paragraph styles, tabs and
   bold; text/Markdown use blank lines, `#` headings and emphasis.
2. **Sections** are found by their headings (English wording: Summary, Skills, Experience, Education, Projects, Awards, Leadership…). Sections
   with no CVML equivalent (Certifications, Languages, Interests…) are kept as comments at the end, not dropped.
3. **Entries** are split using the cues above plus dates (`Dec 2025 – Aug 2026`, `03/2019 – Present`, `2019-03 to 2021-05`, `Ongoing`).
   Titles are split into role and organisation (or degree and institution) by separators and a few word lists.
4. **CVML is emitted** and immediately validated. Everything is a plain `claim … ;` with status `claimed`: **nothing is marked verified**.
   A single `view "main"` that shows everything is added so the rest of the tool works straight away.

It is a set of heuristics, not machine learning, and it never invents content: every string is text from the file (dates are normalised;
an ALL-CAPS name is written in title case, with a note).

## What you are told
| Output | Meaning |
|---|---|
| **Text placed** | share of the file's words found in the CVML (headings, month names and dates are not counted). A low number means text was dropped |
| **Review items** | `// REVIEW:` comments in the CVML and a list in the UI: guesses you should confirm (ambiguous "Role, Org, Org" titles, no dates found, text that could not be placed) |
| **Original-file scan** | structural findings (symbol fonts, image-only pages), how much different parsers disagree about the file, sections a simple parser did not recognise, contact fields not extracted |
| **Before / after** | the readability score ([SCORING.md](SCORING.md)) of your file versus the version rebuilt from the CVML, in the same page count |

**About the "before" number.** There is no ground truth for an arbitrary file, so it is scored against *what the importer understood the file
to say*. Content the importer missed is invisible to that number. Treat it as a comparison between parsers and layouts, not an absolute grade
for your CV. The "after" number has full ground truth, because the CVML is the source.

## How well does it work? (validation, honestly)
- **The author's two real CVs** (same template family, and the importer was tuned on them): compared field by field against a hand
  transcription, 243 of 245 checks matched; the two differences were punctuation in one notes field. One genuinely ambiguous title
  ("Volunteer Software Developer, Credit Rating Module, MBSL Bank") is flagged for review.
- **Layouts the importer was not tuned on**: the project's own renderer in 4 styles × 3 heading sets × 3 formats (PDF, DOCX, Markdown) gives
  an exact content match in all 36 combinations; plain text matches except project sub-headings; two-column PDFs, em-dash and pipe-separated
  titles, numeric dates and Word bullet styles are covered by tests.
- **Robustness**: 150 seeded fuzz inputs (shuffled, truncated, garbage) always yield either a clean refusal or CVML that loads; bad files,
  encrypted PDFs, scanned PDFs, 13-page PDFs and a zip bomb are refused with clear messages.
- Bugs this process found and fixed: a continuation rule that glued a new job to the previous bullet; italic tech-stack lines mistaken for
  project group labels; award titles ending in "Project" mistaken for section headings; hyphenated ALL-CAPS names mangled; and a verifier
  that falsely accused two items with identical fields.

**What that does not prove.** Two real CVs from one template, plus generated ones, is a small sample. Expect mistakes on layouts that depend on
tables, text boxes, icons, multi-column designs with unusual structure, or non-English headings. That is exactly why the text-placed figure, the
review markers and the editor exist: import is a fast, checked first draft, not a finished conversion.

## Known limits
- No OCR; no images, photos or icons; tables and text boxes are read as text and may be mis-ordered.
- Plain text cannot distinguish a project sub-heading from a project title.
- English section headings only. Unrecognised headings are kept as comments.
- Role/organisation and degree/institution splits are guesses when the title is ambiguous (flagged).
- Skills must be `Category: a, b, c` lines, plain comma lists, or one skill per line.
- Dates: month names, `MM/YYYY`, `YYYY-MM`, years, and `Present/Ongoing/Current`.

## Privacy and security
- The file is processed in memory; the structural scan of a PDF writes it to a temporary directory that is deleted immediately (a test
  asserts nothing is left behind). Nothing is stored or logged.
- A hosted instance receives your file. For full privacy run `cvml import` locally.
- Untrusted files are parsed (PyMuPDF, python-docx). Limits: file size, 12 pages, a decompression cap, no passwords, no execution of
  embedded content. Parsers can have vulnerabilities, so keep dependencies updated, run unprivileged (the image does), keep the API token on,
  and set **`PHOENIX_ENABLE_IMPORT=0`** on a public instance that does not need import.

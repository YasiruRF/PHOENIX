# Rendering: PDF, DOCX and JSON

`cvml build` compiles a tailored view into documents. All three formats are produced from one neutral model
(`render/model.py: Document`), so they cannot disagree about content.

```bash
cvml build private/me.cvml --view backend --out build --max-pages 2
cvml build private/me.cvml --view backend --formats pdf --embed-json
```
Output goes to `build/` by default (gitignored, because it contains your personal data). Files are named
`<source>-<view>.<ext>`.

| Flag | Meaning |
|---|---|
| `--formats pdf,docx,json` | which outputs (default: all three) |
| `--max-pages N` | shrink the PDF font in 0.2pt steps (from 9.2pt, never below 8.2pt) until it fits N pages; exits 1 and says so if it cannot |
| `--page letter\|a4` | PDF page size |
| `--embed-json` | attach the *visible content* as JSON to the PDF (see below) |

## What the document contains
Sections appear in the order of the view's `sections`, using headings parsers commonly recognise:
Professional Summary · Education · Technical Skills · Professional Experience · Leadership & Community · Projects ·
Competitions & Awards. `experience` entries with `kind: "leadership"` go to the Leadership section; project `group`s become
sub-headings; dates print as `Mar 2022 – Present` (`Ongoing` for projects and awards that are `end: present`).

## PDF
- One flowing column, real text, standard fonts (Helvetica), no tables, text boxes, images, headers or footers.
- Headings and bullets use ordinary characters (`•`); no symbol fonts.
- Text is normalised before drawing (NFKC; non-breaking hyphens/spaces become plain ones), because the lab showed ligature,
  decomposed-accent and non-breaking-hyphen characters defeat exact keyword matching ([RESULTS.md](RESULTS.md)).
- Characters outside Windows-1252 (for example `Ł`) switch the document to an embedded DejaVu Sans if installed; if it is
  not, rendering stops with a clear error rather than printing wrong glyphs.
- Output is byte-deterministic: the same input gives the same file hash.
- Metadata is honest: title, author (your name), subject "Curriculum vitae". It is **not** marked as synthetic — that marker
  is only for lab documents and is what stops the lab's external gate from ever sending a real CV anywhere.

Every build runs the lab's structural inspection (three independent extractors) and prints the result.

## DOCX
Uses Word's real **Heading 1/2** and **List Bullet** styles, so structure-aware readers see headings and bullets as such.
Word's default bullet uses the Symbol font, which PDF exports flag and extractors can return as garbage, so the bullet is
replaced with a plain `•` in Arial. No tables, text boxes, headers, footers or images. Document properties carry title, author and a
generic subject ("Curriculum vitae"); keywords and comments are left empty.

## JSON
- `*.json` (always a separate file): the full tailored profile with each claim's `status`, `evidence` and `tags`, plus
  `view`, `claims_total`, `claims_verified`, and the SHA-256 of the CVML source. For you and tools; never put inside a PDF.
- *Visible-content JSON* (only with `--embed-json`): exactly the strings the page shows, with no status or evidence.

## Embedded JSON: rules
`--embed-json` attaches the visible-content JSON as an ordinary PDF file attachment (it shows in any viewer's attachments
panel). It is **off by default** and **refused** unless every word in the JSON is also extractable from the PDF's own text
(`MirrorError` otherwise). So the attachment can only repeat what a human reader can already see; it cannot carry extra
keywords or claims. Whether any parser reads it is an open question for phase E; nothing here assumes it helps.

## Verified results (author's real CVs)
Both views of the author's merged source built to 2 pages (9.0pt and 9.2pt), passed structural inspection with **no
findings** (the original PDFs had a `SYMBOL_FONT` warning), and matched the original CVs word for word apart from
line-break hyphens and "In progress". The software view's DOCX, exported to PDF through LibreOffice, also inspected clean
(the robotics DOCX was not separately converted by hand; the automated test converts a synthetic example).
Building also exposed a reference-ATS gap, fixed in v0.3.1: it did not know the "Leadership & Community" heading and merged
that section into the one above it.

## Limits
- One visual style; no templates or themes yet. No photo, columns or icons, deliberately.
- PDF links are plain text, not clickable annotations.
- No automatic content trimming: if a view does not fit, you decide what to cut.
- DOCX is checked by reading it back and by converting to PDF with LibreOffice (when installed); no Word-specific testing.

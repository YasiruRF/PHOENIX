# Plan

> **Pilot complete (v0.1.0).** What it contains, what is verified and what is not: [PILOT.md](PILOT.md). The sections below are the history of how it was built.

## Status

| # | Milestone | Status |
| --- | --- | --- |
| 1 | PDF laboratory | **Done.** Inspector, 3 extractors, deterministic generator, synthetic dataset with hashes. |
| 2 | Reference ATS | **Done.** Instrumented parse → classify → evaluate with ground-truth stage attribution. |
| 3 | Differential testing | **Done.** `VariantSpec` (one variable at a time), runner, SQLite store; 72 experiments (12 variants × 3 extractors × normalisation on/off), 3 runs each. |
| 4 | Failure analysis | **Done.** Rule-based failure taxonomy with severity; generated `docs/RESULTS.md`; 24 frozen repro cases replayed by the test suite. |
| 5 | Authorised external testing | **Framework done; no external testing performed.** Authorisation gate, synthetic-only guard and submission cap are implemented and tested. No permission has been granted for any real system, so `authorisations/` is empty and no real-ATS adapter exists. |
| 6 | Research release | **Release package prepared, not published.** Framework, dataset, repro cases, `docs/RESULTS.md`, `docs/REPRODUCING.md`. A licence has not been chosen. |

### Milestone 2 notes
- Header aliases (e.g. "Professional Summary", "Technical Skills") and structured fields (contact, skills, date ranges).
- Word-boundary keyword matching; required keywords weigh 2, preferred 1.
- `evaluation/ground_truth.py`: parse recall vs classify recall on synthetic CVs.
- Known limits: the classifier is deliberately naive; experience entries are not parsed into title/company; date-range counts differ slightly between extractors (observed on real CVs).
- Fixed a Milestone 1 defect: the two-column generator omitted the summary, so it was not content-equivalent to the single-column one. Long lines are now wrapped.

| # | Milestone | Deliverables | Exit criteria |
| --- | --- | --- | --- |
| 1 | PDF laboratory | repo scaffold, PDF inspector, multi-extractor comparison, ReportLab synthetic CV generator | visible-vs-extracted diff report on generated PDFs; pytest green |
| 2 | Reference ATS | transparent, instrumented screening pipeline (parse → classify → score) | known ground truth; each stage independently observable |
| 3 | Differential testing | perturbation families, baseline/variant runner, SQLite store | automatic comparison of fields and scores, ≥3 runs each |
| 4 | Failure analysis | failure taxonomy, severity, report generator, regression suite | every confirmed failure has a repro case |
| 5 | Authorised external testing | per-target permission records, behaviour profiles | only permitted targets; findings not generalised |
| 6 | Research release | framework, synthetic datasets, repro cases, write-up | reproducible from clean checkout |

## Immediate next steps (Milestone 1)
1. Python project scaffold (`pyproject.toml`, `src/phoenix`, pytest, ruff).
2. Experiment/Document Pydantic models + SQLite store.
3. `pdfinspect`: PyMuPDF + pypdf extractors, normalised comparison.
4. `generator`: single-column baseline CV from a synthetic profile; two-column variant.
5. First experiment PHX-0001: baseline vs two-column across both extractors.

## Risks
- Non-determinism in real ATS → mitigate with repeat runs and recorded versions.
- Extraction vs evaluation conflation → enforced stage separation.
- Scope creep into live-system manipulation → authorisation gate.

### Milestone 3-4 notes
- Findings so far concern the **reference ATS only**: ligature / decomposed-accent / non-breaking-hyphen text breaks exact
  matching (fixed by NFKC), unrecognised headings zero the classification, and layout/order/bullet/font changes had no effect.
- The battery exposed a reference-parser bug (one-skill-per-line lists were fused); it was fixed and the battery re-run.
- The reading-order detector counts only claims that occur once in the text, to avoid false positives from short skills.
- Not yet covered: multi-profile / multi-job statistics, OCR'd documents, more layouts (tables, sidebars, text boxes).

---

# Phase 2: CVML and the unified engine

Goal: one structured, evidence-backed source of truth for a candidate's history, compiled into tailored CVs
and tested with the existing lab. No model dependency yet (Laya deferred; keep a pluggable screener interface).

```
cvml source (.cvml) → parser/validator → IR (typed profile + evidence)
                                      ├→ tailoring (job spec → selected facts)
                                      ├→ compiler → PDF / DOCX / JSON
                                      └→ ATS lab (extractors, reference ATS, experiments, failure taxonomy)
```

The IR extends `CandidateProfile`, so the generator, ground truth and battery keep working.

| Phase | Deliverable | Exit criteria |
| --- | --- | --- |
| A. Language **(done)** | ANTLR4 grammar, generated Python parser, Pydantic IR, line/column diagnostics. Constructs: person, education, experience, project, skill, award, evidence. Each claim is `claimed` or `verified`. | Both real CVs transcribed to CVML parse with no data loss, checked against the PDFs |
| B. Semantic analyser **(done)** | Required fields, date order/overlap, duplicates, evidence required for quantified claims, declared-skill references. `claimed` is never promoted to `verified`. | Invalid-source test suite, one clear diagnostic per rule |
| C. Tailoring **(done)** | Job spec → selection and ordering of existing facts only; every omission/reorder logged; never adds or strengthens a claim. | Robotics and software CVs regenerate from one source with the same facts, different emphasis |
| D. Compiler back ends **(done)** | PDF (safe layout found by the lab), DOCX, JSON. Any embedded machine-readable data must mirror the visible text; a check enforces this. | All outputs pass structural inspection with no warnings |
| E. Lab integration **(done)** | "Representation" becomes an experiment variable (plain PDF, PDF + embedded JSON, DOCX). Taxonomy and repro format extended; RESULTS regenerated. | ≥3 representations × 3 extractors × normalisation on/off, reproducible, frozen cases |
| F. Interface and release | CLI (`cvml check`, `cvml build --job`, `cvml lab`); UI only if the CLI proves useful; language docs and worked example. | Documented, reproducible from a clean checkout |

## Decisions
- ANTLR4 for the grammar (the author already knows it); Python ≥ 3.10.
- Personal CV data stays in a private file outside committed examples; public examples are synthetic.
- Laya or any other model is out of scope for now; a screener interface is the extension point.

## Risks
- Parsers may ignore everything except visible text, making Phase E's headline result a null. That is still a valid finding.
- Reference-ATS results are not evidence about real systems.
- Grammar sprawl: keep v0.1 small, extend only when a real CV needs a construct.

## Phase 2 progress

- **A and B done.** Grammar + generated parser, typed IR, 16 diagnostic codes, `cvml check|dump|coverage`, 22 CVML tests
  (full suite 82 passing). Reference: [docs/cvml.md](cvml.md).
- Exit criterion met: both real CVs transcribed (kept in gitignored `private/`) parse with 0 errors, and `cvml coverage`
  shows no content lost (remaining differences are headings, month names, `Ongoing`→`present`, line-break hyphens).
- Transcribing real data forced additions at the semantic layer only (grammar unchanged): optional `degree`, `stack`,
  `team`, award `end`/`detail`. This supports keeping syntax and semantics separate.
- Finding: W012 flagged all legitimate concurrent roles (3 of 3 CV roles overlap). It stays a warning; candidate for
  tuning (e.g. suppress for volunteer/leadership roles) once `kind` exists.
- Next: Phase C. The two CVs share the same education, leadership, many awards and one internship described with
  different claims per audience, so the "view" design should be driven by that diff.

### Phase C: done
- Language v0.2: `view` blocks, `tagged(...)` on claims, `tags`/`kind`/`group`/`order` fields. Covered by `tests/test_tailor.py` (selection, guarantees, rule diagnostics, CLI).
- `cvml tailor` with a decision log and a job-coverage report (covered / available but omitted / not in history).
- `verify_tailoring` runs on every call; tampering tests confirm it detects altered, invented or promoted claims.
- Exit criterion met on the author's real CVs: one merged source (39 claims, 2 views) reproduces both original CVs
  field for field, including item order (checked with a throwaway comparison script; the data is private and not committed).
- Findings from that merge, now fixed with tests: duplicate-claim rule ignored item-level tags (false errors for a project
  shown under two titles); overlap warning compared entries that can never share a view; the job report ignored omitted
  skill groups; no way to order items per view.
- Documentation set rewritten: README, GETTING_STARTED, cvml, TAILORING, architecture, DEPLOYMENT, DEVELOPMENT; a test now
  parses every ```cvml example in the docs and checks documented diagnostic codes match the implementation.
- Still open: phase D (rendering), E (representation experiments), F (CLI polish, optional UI/API). All claims in the
  author's data remain `claimed`; marking any `verified` needs evidence only the author has.

### Phase D: done
- `cvml build`: one `Document` model feeding a deterministic single-column PDF, a DOCX with real styles, a full JSON export and an
  optional mirror-checked PDF attachment. `--max-pages` auto-fits to a readable floor and reports if content cannot fit.
- `end: present` now stored as an explicit `current` flag (previously indistinguishable from "no end date").
- Exit criterion met: both of the author's views build to 2 pages, pass structural inspection with no findings (the originals
  had a symbol-font warning), and the software view's DOCX exported through LibreOffice inspects clean. See [RENDERING.md](RENDERING.md).
- Findings fixed along the way: Word's default bullet uses the Symbol font (replaced with plain `•`); the reference ATS lacked
  a "Leadership" heading and merged that section into Projects (v0.3.1; lab results otherwise unchanged).
- Open: visual templates, clickable links, phase E (does embedded JSON or DOCX vs PDF change extraction?), phase F.

### Phase E, format engine, scoring and optimiser: done
- **Format engine** (`render/engine.py`): registry of seven formats (pdf, docx, html, md, txt, json, jsonresume) and four single-column
  styles / three heading vocabularies; adding a format is one function plus one registration. JSON Resume output validates
  against the official schema (vendored in `tests/data/`).
- **Scoring** (`phoenix/scoring/`, [SCORING.md](SCORING.md)): readability 0-100 (fidelity, structure, fields, agreement,
  cleanliness; worst extractor decides) kept separate from job match (parsed / ideal / ceiling / absent). Negative-control tests
  inject each failure and require the score to see it.
- **Phase E** ([RESULTS_PHASE_E.md](RESULTS_PHASE_E.md)): 3 synthetic documents x 7 representations x normalisation off/on, 3 runs each =
  42 measurements, all reproducible; 42 frozen cases replayed by `tests/test_phase_e.py`. Findings, for the stand-in extractors only:
  plain PDF 99.4-99.7; DOCX and text formats 100; **DOCX exported to PDF by LibreOffice 94.9-99.4**, where pdfminer returned a bullet's text
  out of order and the extractors disagreed more; attaching the visible JSON left extracted text **byte-identical** for all three PDF
  extractors; normalisation changed nothing because the renderer never emits the characters it fixes.
- **Optimiser** ([OPTIMISER.md](OPTIMISER.md)): iterative presentation search (readability) plus greedy content-selection *suggestions* (match);
  never edits the source, never adds a keyword absent from the author's history, stops on target / convergence / budget.
- Bugs found by building and testing these, now fixed with tests: the scorer penalised normalisation's intended dash folding; grid
  search indexed the wrong dimension after a reorder; a stale `cvml check` note about unrendered projects.
- Open: phase F (CLI polish, optional UI/API); visual templates beyond the four presets; Word's own DOCX->PDF export is untested;
  no real ATS has been tested (needs written permission, see scope-and-ethics.md).

### Phase G and Phase F: done
- **G: deterministic writer** ([WRITING.md](WRITING.md)). CVML 0.3 adds `claim verb(slot: ...)`; ~80 curated verbs; fixed slot templates; tense from the
  role; never invents or upgrades (a property test checks every output word is a supplied word, the verb, or a fixed connector).
  Errors E101-E106; lints W201-W205 and W210 (ownership verbs need scope or evidence). `cvml compose`, `cvml draft [-i]`.
- **F: API + UI** ([API.md](API.md), [DEPLOYMENT.md](DEPLOYMENT.md)). Stateless FastAPI service and a framework-free single-page UI served by the same process: live
  diagnostics, PDF preview (server-rendered PNG pages), decisions, job report, score, optimise, build/download, sentence builder.
  Optional token auth, request-size, rate and concurrency limits, strict CSP. 20 API tests, 4 deploy-file tests, 2 headless-browser tests.
- **Deployment files:** `Dockerfile`, `.dockerignore`, `render.yaml`. Verified: the API and UI (tests and live browser), and the Docker-style
  clean install run. **Not verified:** the image build (no Docker daemon here) and a real Render deploy (Render docs unreachable from here).
- Found while building, now fixed with tests: `Depends` re-typed every request body; the example violated its own tense lint; the job field was hidden
  in a collapsed section; "Insert" could corrupt the source when the cursor was outside a block; the hidden attribute was overridden by CSS; Chrome's
  built-in PDF viewer violated the CSP (replaced with server-rendered images); dev extras lacked the HTTP client Starlette's test client needs.
- Open: real-ATS testing (needs written permission); Word's own DOCX export; a CI workflow; LibreOffice is absent from the hosted image.

### Phase H: import an existing CV, done
- `phoenix.importer` + `cvml import` + `POST /api/import` + a guided five-step UI (Import, Fix, Tailor, Test, Build): the flow from an uploaded CV to a tailored, tested one that the
  UI originally lacked (it started from CVML text only).
- Validation ([IMPORT.md](IMPORT.md)): 243/245 field checks against a hand transcription of the author's two real CVs; exact content round trip for 36 style/heading/format
  combinations; two-column, em-dash, pipe, numeric-date and Word-style layouts; 150 fuzz inputs; hostile files refused. Tuned on two CVs of one template family: treat as a
  checked first draft.
- Language change: `start` is optional for experience and education (real CVs have undated entries), with lint W013.
- Bugs found and fixed while building it: verifier collision on items with identical fields; italic stack lines read as group labels; "…Project" award titles read as headings;
  continuation rule tested the wrong line; hyphenated ALL-CAPS names; two-column text discarded; phone parentheses; reversed date ranges.
- Security: content-based type detection, size/page/decompression limits, no passwords, in-memory processing, `PHOENIX_ENABLE_IMPORT` switch for public instances.
- Open: OCR for scanned PDFs; non-English headings; tables and text boxes; plain-text sub-headings; learning from corrections.

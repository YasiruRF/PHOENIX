# Architecture

```
                       PHOENIX CORE (research orchestrator)
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
 ATS Intelligence        PDF Structural          Evaluation Lab
 (profiles, workflow,    Analysis (objects,      (baselines, differential
  I/O mapping)            text, fonts, meta)      tests, failure analysis)
        └───────────────────────┼───────────────────────┘
                                ▼
                    Adversarial Testing Engine
          (formatting / semantic / order / encoding variants)
                                ▼
                    Results & Reproduction
          (failure classification, test cases, reports)
                                ▼
                         PDF Research Toolkit
          (generator, structural validator, parser compat, regression suite)
```

The architecture separates *understanding a recruitment system* from *testing
document-processing weaknesses* and *measuring their consequences*.

## Components

### A. ATS Intelligence Engine
Maintains a versioned behaviour profile per system: documented behaviour, supported
formats, observable inputs/outputs, workflow map. Documented behaviour is always
distinguished from experimentally verified behaviour. Sources: public documentation,
authorised test environments, systems with explicit testing permission.

### B. PDF Structural Analysis Engine
Inspects text objects and reading order, fonts/encodings/ToUnicode maps, metadata,
positioning and multi-column layout, embedded images (OCR need), forms, annotations,
attachments. Compares visible content (rendered) with text recovered by independent
extractors. Output: a structural report of human-visible vs. machine-extracted discrepancies;
flags malformed/ambiguous structures that parsers disagree on.

### C. Evaluation Research Engine
Keeps three stages strictly separate, because extraction errors can masquerade as
evaluation errors:

| Stage | Question | Example failure |
| --- | --- | --- |
| Parsing | What was extracted? | A project description is omitted |
| Classification | How was it interpreted? | A demonstrated skill is mis-classified |
| Evaluation | How is suitability assessed? | Equivalent evidence scored inconsistently |

Records outcomes where the ATS (or an authorised harness) exposes them. Never infers a
proprietary algorithm from a low score alone.

### D. Adversarial Testing Engine
Generates controlled variants of synthetic CVs, one variable at a time against a preserved
baseline: formatting, semantic (wording), information-order, encoding, and
content-preservation perturbations. Records whether results change, by how much, and
whether the change reproduces. The goal is finding evaluation failures, not maximising a score.

### E. Controlled PDF Generator
- **Mode 1 – parser compatibility:** valid PDFs with varied layouts/fonts/reading orders; compare extractions across parsers.
- **Mode 2 – adversarial evaluation:** synthetic applications varying in presentation, identical in content.

Output: documents + expected extraction results + experiment metadata.
It does **not** embed executable payloads. Active content, if studied, lives in an isolated
document-security lab and never in submitted CVs.

## Module layout (planned)

```
src/phoenix/
  core/          orchestrator, experiment runner
  intel/         ATS profiles
  pdfinspect/    structural analysis, extractor wrappers
  generator/     synthetic CV + PDF generation
  adversarial/   perturbation families
  evaluation/    stage-separated comparison, reference ATS
  store/         SQLite models, artifact hashing
  api/           FastAPI
web/             Next.js dashboard
tests/
datasets/        synthetic only
experiments/     configs and recorded results
```

---

# Phase 2: CVML and the unified engine

The lab (above) answers *"how do parsers read a document?"*. CVML answers *"what should the document say, and for whom?"*.
They meet at one type, `CandidateProfile`.

```
                 your.cvml
                     │  antlr4 grammar (syntax only)
                     ▼
              parser.py ──► RawDocument (blocks, fields, claims with line/col)
                     │  semantic.py (meaning: required fields, dates, evidence, tags, views)
                     ▼
               ir.py  Profile ── claims carry claimed/verified + evidence + tags
                     │
          tailor.py  │  select + order for a view; verify_tailoring() gates the result
                     ▼
              Tailored profile ─┬─► bridge.py ─► CandidateProfile ─► lab (render, extract, score, compare)
                                └─► render/model.py Document ─► pdf.py | docx_out.py | json_out.py | embed.py
```

## Module map
| Module | Responsibility | Does not |
|---|---|---|
| `cvml/grammar/CVML.g4`, `_gen/` | Tokens and syntax. Generated code is committed. | check meaning |
| `cvml/parser.py` | Parse tree → raw blocks; syntax errors with line/col | validate fields |
| `cvml/semantic.py` | Field specs, types, dates, evidence, tag hygiene, duplicate scope | change content |
| `cvml/ir.py` | Typed model (Pydantic): `Profile`, `Claim`, `View`, … | |
| `cvml/tailor.py` | View selection, ordering, decision log, job report, `verify_tailoring` | add, reword or strengthen |
| `cvml/bridge.py` | `Profile` → lab `CandidateProfile`; reports what it cannot carry yet | |
| `cvml/coverage.py` | Word-level transcription check against a PDF | prove equivalence |
| `cvml/render/` | One neutral `Document`; format registry with PDF, DOCX, HTML, MD, TXT, JSON, JSON Resume; styles; mirror-checked embedding | draw anything a reader cannot see |
| `scoring/` | Build a representation, extract text like a parser, produce the readability/match score card | look at a job when computing readability |
| `cvml/optimise.py` | Iterative presentation search; content-selection suggestions | edit the source or add content |
| `cvml/cli.py` | `cvml` command | |

## Design decisions
1. **Syntax and semantics are separate.** Adding fields (`stack`, `team`, `kind`, `group`, `order`) while transcribing real
   CVs changed only `semantic.py`/`ir.py`; the grammar changed only for genuinely new constructs (`view`, `tagged`).
2. **Status is data, not inference.** `claimed`/`verified` is copied from source; nothing derives it.
3. **Verify instead of trust.** Tailoring checks its own output against the source on every call.
4. **Explain everything.** Each omission and override has a logged reason.
5. **Lossy bridge, loudly.** The lab model lacks projects/awards, so `dropped_items()` lists what is left out until phase D.
6. **Scope-aware duplicate detection.** Repeating a sentence is only an error if both copies can appear in one view.

## Boundaries (unchanged)
Nothing in Phase 2 contacts an external system. The only path to one is `phoenix.external`, which requires a written
authorisation record and synthetic-only documents ([scope-and-ethics.md](scope-and-ethics.md)).

## Scoring and the optimiser

```
 Tailored view ─► Document ─► materialise(rep) ─► file ─► extract_texts (3 PDF extractors | docx | html | md | txt)
                                                              │
                              inspect (PDF) ─────────────────►│
                                                              ▼
                                         score_document ─► ScoreCard: readability + match / ideal / ceiling
                                                              ▲
                optimise: try Config(style, headings, font) ──┘   (and, separately, suggest hidden true content)
```
Readability is computed from the document alone; match needs a job and is bounded by the full source history
([SCORING.md](SCORING.md)). The optimiser's search space is presentation only; content changes are suggestions
([OPTIMISER.md](OPTIMISER.md)).

## Writer, API and UI

```
 browser UI (static, same origin) ──► FastAPI app.py ──► services.py (pure functions) ──► cvml / scoring / optimise / render
        ▲                                │  middleware: token, size, rate limit, CSP + security headers
        └── JSON / ZIP / PNG pages ◄─────┘  heavy calls: concurrency semaphore; per-request temp dirs, always removed
```
- `compose.py` + `lint.py` sit inside the language layer: a structured claim becomes ordinary claim text during semantic analysis, so
  tailoring, rendering and scoring need no knowledge of it. Its slots are kept on the claim for traceability.
- The API holds no state and no document content outlives a request. The UI is a thin client; every capability exists in the CLI too.

## Import

```
 upload (PDF | DOCX | txt | md) ─► extract.py: type by content, limits ─► Rows (position, bold, italic, size, right-aligned parts, columns)
        ─► parse.py: sections, entries, dates, role/org ─► ImportedCV ─► emit.py ─► CVML text (claimed only, REVIEW comments)
                                                                               │
              load() validates ◄──────────────────────────────────────────────┘
              scan: inspect + 3 extractors + reference ATS on the ORIGINAL; rebuilt: tailor("main") -> PDF -> score card
```
`importer/__init__.py` orchestrates and reports; nothing in the language layer knows about import. See [IMPORT.md](IMPORT.md).

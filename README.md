# PHOENIX

**Build CVs from one evidence-backed source, tailor them per audience, and test how automated parsers actually read them.**

PHOENIX is one guided flow, **Import → Fix → Tailor → Test → Build**, in a web UI and on the command line: upload the CV you already
have, get editable CVML plus a before/after readability score, tailor it per audience, test it, and download the result.

Under the hood it has two halves that share one codebase:

| Half | What it is | Who it's for |
|---|---|---|
| **CVML** | A small language for describing your history as *claims with evidence*, plus a validator and a tailoring engine that selects what each audience sees. | Candidates who want one accurate source of truth and several tailored CVs. |
| **The lab** | A research framework: a transparent reference ATS, a deterministic synthetic-CV generator, and a differential experiment runner that records where parsing, classification and scoring go wrong. | Anyone studying document-parsing reliability. |

CVML output is checked by the lab, so a CV can be built and then tested for what a parser actually extracts.

> **What PHOENIX is not.** It does not trick, defeat or manipulate hiring systems, hide text, stuff keywords, or invent
> claims. Tailoring can only *select and order* what you wrote; every claim keeps its `claimed`/`verified` status.
> All lab findings are about the project's own reference ATS, not any commercial product.
> See [docs/scope-and-ethics.md](docs/scope-and-ethics.md) — these boundaries are binding.

## Status

**Pilot complete (v0.1.0).** A guided web app and CLI, built and tested end to end. What is verified and what is not (notably the Docker image build, a real Render deploy, and any real ATS): [docs/PILOT.md](docs/PILOT.md).

| Area | State |
|---|---|
| Lab (milestones 1–4) | Done: 72 experiments, failure taxonomy, 24 frozen repro cases. See [docs/RESULTS.md](docs/RESULTS.md). |
| External-system testing (milestone 5) | Permission gate built; **nothing external has been tested** and `authorisations/` is empty. |
| CVML language + validator (phases A–B) | Done. |
| Tailoring (phase C) | Done: views, audience tags, ordering, job-coverage report. |
| Output (phase D + format engine) | Done: `cvml build` to PDF, DOCX, HTML, Markdown, text, JSON and JSON Resume; four styles; optional mirror-checked embedding. |
| Lab ↔ CVML experiments (phase E) | Done: 42 measurements across 7 representations, reproducible, 42 frozen cases. See [docs/RESULTS_PHASE_E.md](docs/RESULTS_PHASE_E.md). |
| Scoring and optimiser | Done: readability + match score card; iterative presentation search and content suggestions. |
| Import an existing CV (phase H) | Done: PDF, DOCX, text and Markdown → editable CVML with review markers, a text-placed check, a scan of the original, and a before/after score. Heuristic; validated on two real CVs plus generated layouts, see [docs/IMPORT.md](docs/IMPORT.md). |
| Deterministic writer (phase G) | Done: slot-based claims (`claim build(what: ..., result: ...)`), verb lexicon, writing lints, `cvml draft`. |
| HTTP API + web UI (phase F) | Done: stateless FastAPI service with a framework-free single-page UI, token auth, rate and size limits. |
| Hosting | `Dockerfile` and a Render `render.yaml` are provided. The image build and a real Render deploy have **not** been run from this repository's environment; see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). |

Details and exit criteria: [docs/plan.md](docs/plan.md).

## Quickstart

```bash
pip install -e ".[dev]"
python -m pytest -q                                   # 320+ tests

# Import an existing CV: CVML + scan + before/after score
cvml import my_cv.pdf --out me.cvml

# CVML: validate, list audiences, tailor
cvml check  examples/cvml/jordan_views.cvml
cvml views  examples/cvml/jordan_views.cvml
cvml tailor examples/cvml/jordan_views.cvml --view platform --explain
cvml build  examples/cvml/jordan_views.cvml --view platform --formats pdf,docx,html,jsonresume --style harvard   # -> build/
cvml formats                                                                   # every format, style, heading set
cvml score  examples/cvml/jordan_views.cvml --view backend --representations all
cvml optimise examples/cvml/jordan_views.cvml --view backend --job examples/jobs/software_engineer.json
cvml draft --verb build --what "an ingestion pipeline" --using "Kafka,Go" --result "a 60% drop in latency"

# Web UI + API (needs `pip install ".[api]"`)
uvicorn phoenix.api.app:app --port 8000        # then open http://localhost:8000/

# Lab: how does a parser read a PDF?
python -m phoenix.check_cv path/to/cv.pdf --keywords "Python,Go"
python -m phoenix.run_ats  path/to/cv.pdf --job examples/jobs/software_engineer.json --all-extractors
```

New here? Start with [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md).

## How the pieces fit

```
 your.cvml ──► parse + validate ──► Profile (claims, evidence, views)
                                       │
                          tailor(view) │  select + order only; verified against the source
                                       ▼
                               Tailored profile ──► Document ──► PDF / DOCX / JSON   (cvml build)
                                       │
                                       ▼
        lab: render → extract (3 parsers) → classify → score → compare → failure report
```

## Documentation

| Doc | Read it to… |
|---|---|
| [docs/PILOT.md](docs/PILOT.md) | what the pilot contains, what is and is not verified, what to do before sharing it |
| [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md) | go from an existing CV (or a blank file) to a tailored, tested CV |
| [docs/IMPORT.md](docs/IMPORT.md) | how import works, how well, and its limits |
| [docs/WRITING.md](docs/WRITING.md) | the deterministic writer: slots, verbs, lints |
| [docs/API.md](docs/API.md) | the HTTP API, limits, security properties |
| [docs/cvml.md](docs/cvml.md) | look up the language: blocks, fields, diagnostics, CLI |
| [docs/TAILORING.md](docs/TAILORING.md) | understand exactly what tailoring does and guarantees |
| [docs/RENDERING.md](docs/RENDERING.md) | formats, styles, the format engine, and what each output guarantees |
| [docs/SCORING.md](docs/SCORING.md) | understand the readability and match scores |
| [docs/OPTIMISER.md](docs/OPTIMISER.md) | the iterative tester: what it searches, what it will never do |
| [docs/RESULTS_PHASE_E.md](docs/RESULTS_PHASE_E.md) | generated results: does representation change how a CV is read? |
| [docs/architecture.md](docs/architecture.md) | see components and data flow |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | tech stack, running locally, hosting on Render, privacy, what was and was not verified |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | set up, test, extend, regenerate the parser |
| [docs/methodology.md](docs/methodology.md), [docs/data-model.md](docs/data-model.md) | lab method and records |
| [docs/RESULTS.md](docs/RESULTS.md), [docs/REPRODUCING.md](docs/REPRODUCING.md) | lab results and how to reproduce them |
| [docs/plan.md](docs/plan.md) | milestones, phases, status |
| [docs/scope-and-ethics.md](docs/scope-and-ethics.md), [authorisations/README.md](authorisations/README.md) | boundaries and the permission gate |
| [docs/adr/](docs/adr/) | architecture decision records |

## Tech stack

Python (tested on 3.13; declared ≥3.10) · ANTLR4 4.13.2 for the grammar (Java only when regenerating the parser) ·
Pydantic · PyMuPDF, pypdf, pdfminer.six · ReportLab (PDF) · python-docx (DOCX) · SQLite · pytest (+ jsonschema in tests). LibreOffice is optional (DOCX→PDF experiments).
FastAPI + uvicorn serve the API and a vanilla HTML/CSS/JS UI (no framework, no build step); there is no database. Details: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Privacy

Your real CV data belongs in `private/` (gitignored) or outside the repo; generated files go to `build/` (also gitignored). Committed examples are synthetic.
The CLI works entirely locally and sends nothing anywhere. The hosted app (if you run one) stores nothing and does not log document content.

## Licence

None chosen yet; until one is added, all rights are reserved by the author.

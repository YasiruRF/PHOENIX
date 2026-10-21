# PHOENIX

**Build CVs from one evidence-backed source, tailor them per audience, and test how automated parsers actually read them.**

PHOENIX has two halves that share one codebase:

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

| Area | State |
|---|---|
| Lab (milestones 1–4) | Done: 72 experiments, failure taxonomy, 24 frozen repro cases. See [docs/RESULTS.md](docs/RESULTS.md). |
| External-system testing (milestone 5) | Permission gate built; **nothing external has been tested** and `authorisations/` is empty. |
| CVML language + validator (phases A–B) | Done. |
| Tailoring (phase C) | Done: views, audience tags, ordering, job-coverage report. |
| PDF/DOCX/JSON output (phase D) | Done: `cvml build`, deterministic PDF, DOCX with real styles, JSON, optional mirror-checked embedding. |
| Lab ↔ CVML experiments (phase E), UI/API (phase F) | Not started. |
| Frontend | **None yet.** Everything is a CLI/Python library today. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). |

Details and exit criteria: [docs/plan.md](docs/plan.md).

## Quickstart

```bash
pip install -e ".[dev]"
python -m pytest -q                                   # 100+ tests

# CVML: validate, list audiences, tailor
cvml check  examples/cvml/jordan_views.cvml
cvml views  examples/cvml/jordan_views.cvml
cvml tailor examples/cvml/jordan_views.cvml --view platform --explain
cvml build  examples/cvml/jordan_views.cvml --view platform --max-pages 1     # -> build/*.pdf .docx .json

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
| [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md) | write your first CVML file and tailor it |
| [docs/cvml.md](docs/cvml.md) | look up the language: blocks, fields, diagnostics, CLI |
| [docs/TAILORING.md](docs/TAILORING.md) | understand exactly what tailoring does and guarantees |
| [docs/RENDERING.md](docs/RENDERING.md) | see how PDF, DOCX and JSON are produced and what they guarantee |
| [docs/architecture.md](docs/architecture.md) | see components and data flow |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | tech stack, frontend status, how hosting would work |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | set up, test, extend, regenerate the parser |
| [docs/methodology.md](docs/methodology.md), [docs/data-model.md](docs/data-model.md) | lab method and records |
| [docs/RESULTS.md](docs/RESULTS.md), [docs/REPRODUCING.md](docs/REPRODUCING.md) | lab results and how to reproduce them |
| [docs/plan.md](docs/plan.md) | milestones, phases, status |
| [docs/scope-and-ethics.md](docs/scope-and-ethics.md), [authorisations/README.md](authorisations/README.md) | boundaries and the permission gate |
| [docs/adr/](docs/adr/) | architecture decision records |

## Tech stack

Python (tested on 3.13; declared ≥3.10) · ANTLR4 4.13.2 for the grammar (Java only when regenerating the parser) ·
Pydantic · PyMuPDF, pypdf, pdfminer.six · ReportLab (PDF) · python-docx (DOCX) · SQLite · pytest.
No web server, no database server, no frontend yet. Details: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Privacy

Your real CV data belongs in `private/` (gitignored) or outside the repo; generated files go to `build/` (also gitignored). Committed examples are synthetic.
The CLI works entirely locally and sends nothing anywhere.

## Licence

None chosen yet; until one is added, all rights are reserved by the author.
